import schedule
import time
import random
import os
from dotenv import load_dotenv
from logger import logger
from datetime import datetime, timezone
import threading

load_dotenv()

from scraper import get_investing_news, get_cnbc_news, get_trump_posts
from storage import load_storage, save_storage
from article_scraper import scrape_article
from bot import send_message
import anthropic

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

MAX_RETRIES = 3
RETRY_DELAY = 5


def is_new(article):
    try:
        storage = load_storage()
        return article["link"] not in storage["articles"]
    except Exception as e:
        logger.error(f"Storage check error: {e}")
        return False


def save_article(article):
    try:
        storage = load_storage()
        storage["articles"][article["link"]] = {
            **article,
            "analyzed": False,
            "relevant": None,
            "impact": None,
            "direction": None,
            "reason": None,
            "key_insight": None
        }
        save_storage(storage)
    except Exception as e:
        logger.error(f"Save article error: {e}")


def filter_single(article):
    for attempt in range(MAX_RETRIES):
        try:
            message = client.messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=10,
                messages=[{
                    "role": "user",
                    "content": f"""Is this headline relevant to US30 (Dow Jones) trading?
Headline: {article['title']}
Reply with only: YES or NO"""
                }]
            )
            result = message.content[0].text.strip().upper()
            return "YES" in result
        except Exception as e:
            logger.warning(f"Filter attempt {attempt+1} failed: {e}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAY)
    logger.error(f"Filter failed after {MAX_RETRIES} attempts: {article['title'][:50]}")
    return False


def analyze_single(article):
    for attempt in range(MAX_RETRIES):
        try:
            content = article.get("full_content", article["title"])
            message = client.messages.create(
                model="claude-sonnet-4-6",
                max_tokens=500,
                messages=[{
                    "role": "user",
                    "content": f"""Analyze this news for US30 (Dow Jones) impact.

Title: {article['title']}
Content: {content[:1000]}

Reply ONLY with this JSON:
{{
  "direction": "BULLISH" | "BEARISH" | "NEUTRAL",
  "impact": "HIGH" | "MEDIUM" | "LOW",
  "reason": "max 15 words",
  "key_insight": "one actionable insight for US30 trader max 20 words"
}}"""
                }]
            )
            import json
            text = message.content[0].text.strip()
            if "```" in text:
                text = text.split("```")[1].replace("json", "").strip()
            return json.loads(text)
        except Exception as e:
            logger.warning(f"Analysis attempt {attempt+1} failed: {e}")
            if attempt < MAX_RETRIES - 1:
                time.sleep(RETRY_DELAY)
    logger.error(f"Analysis failed after {MAX_RETRIES} attempts: {article['title'][:50]}")
    return None


def emit_update():
    try:
        from app import socketio, app
        from storage import get_all_stored

        articles = get_all_stored()
        storage = load_storage()
        market_summary = storage.get("market_summary", {})

        all_news = []
        analyzed = []
        bullish = bearish = high_impact = 0

        for a in articles:
            all_news.append(a)
            if a.get('analyzed') and a.get('relevant'):
                analyzed.append(a)
                if a.get('direction') == 'BULLISH': bullish += 1
                if a.get('direction') == 'BEARISH': bearish += 1
                if a.get('impact') == 'HIGH': high_impact += 1

        with app.app_context():
            socketio.emit('news_update', {
                "total": len(all_news),
                "analyzed_count": len(analyzed),
                "bullish": bullish,
                "bearish": bearish,
                "high_impact": high_impact,
                "market_summary": market_summary,
                "news": sorted(all_news, key=lambda x: x.get('published_ts', ''), reverse=True),
                "analyzed": sorted(analyzed, key=lambda x: {"HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(x.get('impact', ''), 0), reverse=True)
            })
    except Exception as e:
        logger.error(f"Emit update error: {e}")


def run_investing():
    try:
        logger.info("[Investing.com] Fetching...")
        articles = get_investing_news()
        new_count = sum(1 for a in articles if is_new(a))
        logger.info(f"  Found: {len(articles)} | New: {new_count}")
        for article in articles:
            process_article(article)
            time.sleep(random.uniform(1, 3))
    except Exception as e:
        logger.error(f"Investing.com run error: {e}")


def run_cnbc():
    try:
        logger.info("[CNBC] Fetching...")
        articles = get_cnbc_news()
        new_count = sum(1 for a in articles if is_new(a))
        logger.info(f"  Found: {len(articles)} | New: {new_count}")
        for article in articles:
            process_article(article)
            time.sleep(random.uniform(1, 3))
    except Exception as e:
        logger.error(f"CNBC run error: {e}")


def run_trump():
    try:
        logger.info("[Trump] Fetching...")
        articles = get_trump_posts()
        new_count = sum(1 for a in articles if is_new(a))
        logger.info(f"  Found: {len(articles)} | New: {new_count}")
        for article in articles:
            process_article(article)
    except Exception as e:
        logger.error(f"Trump run error: {e}")
        time.sleep(60) 


def run_all():
    t1 = threading.Thread(target=run_investing)
    t2 = threading.Thread(target=run_cnbc)
    t3 = threading.Thread(target=run_trump)
    t1.start()
    t2.start()
    t3.start()
    t1.join()
    t2.join()
    t3.join()

def is_new_or_updated(article):
    try:
        storage = load_storage()
        link = article["link"]

        if link not in storage["articles"]:
            return True, "new"

        stored = storage["articles"][link]

        if stored.get("analyzed") and stored.get("relevant"):
            stored_ts = stored.get("published_ts", "")
            current_ts = article.get("published_ts", "")
            if stored_ts and current_ts and stored_ts != current_ts:
                return True, "updated"

        return False, "exists"

    except Exception as e:
        logger.error(f"Storage check error: {e}")
        return False, "error"


def process_article(article):
    is_new, reason = is_new_or_updated(article)

    if not is_new:
        return

    if reason == "updated":
        logger.info(f"Updated: {article['title'][:60]}")
        process_updated_article(article)
    else:
        logger.info(f"New: {article['title'][:60]}")
        process_new_article(article)


def process_new_article(article):
    save_article(article)

    relevant = filter_single(article)

    if not relevant:
        logger.info(f"Skip: not relevant — {article['title'][:50]}")
        try:
            storage = load_storage()
            storage["articles"][article["link"]]["analyzed"] = True
            storage["articles"][article["link"]]["relevant"] = False
            save_storage(storage)
            emit_update()
        except Exception as e:
            logger.error(f"Skip save error: {e}")
        return

    logger.info(f"Relevant! Scraping: {article['title'][:50]}")

    try:
        article_with_content = scrape_article(article)
    except Exception as e:
        logger.error(f"Scrape error: {e}")
        article_with_content = article

    result = analyze_single(article_with_content)
    if not result:
        return

    logger.info(f"[{result['direction']}][{result['impact']}] {result['reason']}")

    try:
        storage = load_storage()
        storage["articles"][article["link"]].update({
            "analyzed": True,
            "relevant": True,
            "full_content": article_with_content.get("full_content", ""),
            "direction": result["direction"],
            "impact": result["impact"],
            "reason": result["reason"],
            "key_insight": result["key_insight"]
        })
        save_storage(storage)
        emit_update()
    except Exception as e:
        logger.error(f"Result save error: {e}")
        return

    if result["impact"] in ["HIGH", "MEDIUM"]:
        try:
            emoji = "🟢" if result["direction"] == "BULLISH" else "🔴" if result["direction"] == "BEARISH" else "⚪"
            msg = f"{emoji} <b>{result['direction']}</b> [{result['impact']}]\n\n<b>{article['title']}</b>\n\n{result['reason']}\n\n<i>{result['key_insight']}</i>\n\n<a href='{article['link']}'>Read more</a>"
            send_message(msg)
            logger.info(f"Telegram alert sent")
        except Exception as e:
            logger.error(f"Telegram error: {e}")


def process_updated_article(article):
    try:
        # جيب التحليل القديم
        storage = load_storage()
        old_article = storage["articles"][article["link"]]
        logger.info(f"Re-analyzing update: {article['title'][:50]}")

        # جيب المحتوى الجديد
        try:
            article_with_content = scrape_article(article)
        except Exception as e:
            logger.error(f"Scrape error on update: {e}")
            article_with_content = article

        # حلل التغيير
        from analyzer import analyze_update
        result = analyze_update(old_article, article_with_content)

        if not result:
            return

        logger.info(f"Update analysis: changed={result.get('changed')} [{result['direction']}][{result['impact']}]")

        # حدث الـ storage
        storage["articles"][article["link"]].update({
            "published_ts": article.get("published_ts", ""),
            "direction": result["direction"],
            "impact": result["impact"],
            "reason": result["reason"],
            "key_insight": result["key_insight"],
            "full_content": article_with_content.get("full_content", ""),
            "last_updated": datetime.now(timezone.utc).isoformat(),
            "change_summary": result.get("change_summary", "")
        })
        save_storage(storage)
        emit_update()

        # بعت alert لو في تغيير مهم
        if result.get("changed") and result["impact"] in ["HIGH", "MEDIUM"]:
            try:
                emoji = "🟢" if result["direction"] == "BULLISH" else "🔴" if result["direction"] == "BEARISH" else "⚪"
                msg = (
                    f"⚡ <b>UPDATE</b> {emoji} {result['direction']} [{result['impact']}]\n\n"
                    f"<b>{article['title']}</b>\n\n"
                    f"<b>What changed:</b> {result.get('change_summary', '')}\n\n"
                    f"<i>{result['key_insight']}</i>\n\n"
                    f"<a href='{article['link']}'>Read more</a>"
                )
                send_message(msg)
                logger.info(f"Update alert sent")
            except Exception as e:
                logger.error(f"Telegram update error: {e}")

    except Exception as e:
        logger.error(f"Process update error: {e}")

if __name__ == "__main__":
    logger.info("=== US30 News Bot Started ===")

    run_all()

    schedule.every(15).minutes.do(run_investing)
    schedule.every(5).minutes.do(run_cnbc)
    schedule.every(5).minutes.do(run_trump)

    logger.info("Scheduler running...")
    while True:
        try:
            schedule.run_pending()
        except Exception as e:
            logger.error(f"Scheduler error: {e}")
        time.sleep(30)