import anthropic
import json
import os
from dotenv import load_dotenv
from storage import get_unanalyzed, mark_analyzed, load_storage, save_storage
from article_scraper import scrape_all_articles

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

def analyze_update(old_article, new_article):
    old_content = old_article.get("full_content", old_article.get("title", ""))
    new_content = new_article.get("full_content", new_article.get("title", ""))

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=600,
        messages=[{
            "role": "user",
            "content": f"""A news article about US30 (Dow Jones) has been updated.

PREVIOUS VERSION:
Title: {old_article.get('title', '')}
Analysis: {old_article.get('direction', '')} [{old_article.get('impact', '')}]
Reason: {old_article.get('reason', '')}
Content: {old_content[:500]}

UPDATED VERSION:
Title: {new_article.get('title', '')}
Content: {new_content[:500]}

Analyze what changed and its impact on US30.

Reply ONLY with this JSON:
{{
  "direction": "BULLISH" | "BEARISH" | "NEUTRAL",
  "impact": "HIGH" | "MEDIUM" | "LOW",
  "reason": "max 15 words",
  "key_insight": "max 20 words",
  "changed": true | false,
  "change_summary": "what specifically changed and why it matters, max 20 words"
}}"""
        }]
    )

    import json
    text = message.content[0].text.strip()
    if "```" in text:
        text = text.split("```")[1].replace("json", "").strip()
    return json.loads(text)

def filter_relevant(articles):
    if not articles:
        return []

    titles = "\n".join([
        f"{i+1}. [{a['source']}] {a['title']}"
        for i, a in enumerate(articles)
    ])

    message = client.messages.create(
        model="claude-haiku-4-5-20251001",
        max_tokens=500,
        messages=[{
            "role": "user",
            "content": f"""You are a US30 (Dow Jones) trading analyst.

Which of these headlines could directly impact the US30 index?

{titles}

Rules:
- Include: Fed/rates, US economy data, Dow 30 companies earnings, geopolitical events affecting US markets, Trump economic/trade policy, oil prices
- Exclude: Foreign company earnings unrelated to US markets, celebrity news, crypto, minor regional news

Return ONLY a JSON array of relevant numbers. Example: [1, 3, 5]
No explanation."""
        }]
    )

    try:
        indices = json.loads(message.content[0].text.strip())
        relevant = [articles[i-1] for i in indices if 0 < i <= len(articles)]
        print(f"  Relevant: {len(relevant)}/{len(articles)} articles")
        return relevant
    except:
        print("  Filter error — returning all")
        return articles


def analyze_with_full_content(articles):
    if not articles:
        return [], ""

    articles_text = "\n\n".join([
        f"Article {i+1}: [{a['source']}]\nTitle: {a['title']}\nContent: {a.get('full_content', a['title'])[:800]}"
        for i, a in enumerate(articles)
    ])

    message = client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=3000,
        messages=[{
            "role": "user",
            "content": f"""You are a professional US30 (Dow Jones) trader analyst.

Analyze these articles and provide:
1. Individual analysis for each article
2. An overall market summary

Articles:
{articles_text}

Return ONLY this JSON format:
{{
  "articles": [
    {{
      "index": 1,
      "direction": "BULLISH" | "BEARISH" | "NEUTRAL",
      "impact": "HIGH" | "MEDIUM" | "LOW",
      "reason": "One sentence max 20 words",
      "key_insight": "One specific actionable insight for US30 trader"
    }}
  ],
  "market_summary": {{
    "overall_direction": "BULLISH" | "BEARISH" | "MIXED",
    "confidence": "HIGH" | "MEDIUM" | "LOW",
    "summary": "2-3 sentences overall market picture for US30 today",
    "key_levels": "Any specific price levels or events to watch",
    "risk_factors": "Main risks to watch"
  }}
}}"""
        }]
    )

    try:
        text = message.content[0].text.strip()
        if "```" in text:
            text = text.split("```")[1].replace("json", "").strip()
        data = json.loads(text)
        return data.get("articles", []), data.get("market_summary", {})
    except Exception as e:
        print(f"  Analysis parse error: {e}")
        return [], {}


def save_market_summary(summary):
    storage = load_storage()
    storage["market_summary"] = summary
    save_storage(storage)


def run_analysis():
    print("Loading unanalyzed articles...")
    articles = get_unanalyzed()
    print(f"  Found: {len(articles)} unanalyzed")

    if not articles:
        print("  Nothing to analyze")
        return []

    # Step 1 — Filter بـ Haiku (رخيص)
    print("\nStep 1 — Filtering relevant articles...")
    relevant = filter_relevant(articles)

    # Mark non-relevant
    relevant_links = {a["link"] for a in relevant}
    for a in articles:
        if a["link"] not in relevant_links:
            mark_analyzed(a["link"], relevant=False)

    if not relevant:
        print("  No relevant articles")
        return []

    # Step 2 — Scrape full content
    print(f"\nStep 2 — Scraping full content for {len(relevant)} articles...")
    relevant_with_content = scrape_all_articles(relevant)

    # Step 3 — Analyze بـ Sonnet (ذكي)
    print("\nStep 3 — Deep analysis with full content...")
    results, market_summary = analyze_with_full_content(relevant_with_content)

    # Save market summary
    if market_summary:
        save_market_summary(market_summary)
        print(f"\n  Market Summary: {market_summary.get('overall_direction')} ({market_summary.get('confidence')})")
        print(f"  {market_summary.get('summary', '')[:100]}")

    # Save individual results
    alerts = []
    for r in results:
        idx = r["index"] - 1
        if 0 <= idx < len(relevant_with_content):
            article = relevant_with_content[idx]
            mark_analyzed(
                article["link"],
                relevant=True,
                impact=r["impact"],
                direction=r["direction"],
                reason=r["reason"]
            )

            # Save key_insight to storage
            from storage import load_storage, save_storage
            storage = load_storage()
            if article["link"] in storage["articles"]:
                storage["articles"][article["link"]]["key_insight"] = r.get("key_insight", "")
            save_storage(storage)

            if r["impact"] in ["HIGH", "MEDIUM"]:
                alerts.append({**article, **r})

    print(f"\n  Alerts: {len(alerts)}")
    return alerts


if __name__ == "__main__":
    alerts = run_analysis()
    print("\n=== ALERTS ===")
    for a in alerts:
        print(f"[{a['direction']}][{a['impact']}] {a['title'][:60]}")
        print(f"  Reason: {a['reason']}")
        print(f"  Insight: {a.get('key_insight', '')}")
        print()