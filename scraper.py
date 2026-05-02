from curl_cffi import requests
from bs4 import BeautifulSoup
from datetime import datetime, timezone
import os
from dotenv import load_dotenv
from datetime import datetime, timezone, timedelta

load_dotenv()


def get_investing_news():
    from datetime import datetime, timezone, timedelta

    url = "https://www.investing.com/news/latest-news"
    r = requests.get(url, impersonate="chrome120")
    soup = BeautifulSoup(r.text, "html.parser")

    news = []
    seen = set()
    fetched_at = datetime.now(timezone.utc).isoformat()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)

    for article in soup.find_all("article"):
        link_el = article.find("a", href=lambda h: h and "/news/" in h)
        if not link_el:
            continue

        title = link_el.get_text(strip=True)
        href = link_el.get("href", "")
        if not href.startswith("http"):
            href = "https://www.investing.com" + href

        time_el = article.find("time")
        published_label = time_el.get_text(strip=True) if time_el else ""
        published_ts = time_el.get("datetime", "") if time_el else ""

        # فلتر 24 ساعة
        if published_ts:
            try:
                dt = datetime.fromisoformat(published_ts).replace(tzinfo=timezone.utc)
                if dt < cutoff:
                    continue
            except:
                pass

        parts = href.split("/news/")
        category = parts[1].split("/")[0] if len(parts) > 1 else "general"

        if not published_label or href in seen or len(title) < 10:
            continue

        seen.add(href)
        news.append({
            "source": "Investing.com",
            "title": title,
            "link": href,
            "published_label": published_label,
            "published_ts": published_ts,
            "category": category,
            "fetched_at": fetched_at
        })

    return news


def get_cnbc_news():
    import concurrent.futures
    from datetime import datetime, timezone, timedelta

    urls = [
        "https://www.cnbc.com/markets/",
        "https://www.cnbc.com/world-markets/",
        "https://www.cnbc.com/white-house/",
        "https://www.cnbc.com/policy/"
    ]

    today = datetime.now().strftime("/%Y/%m/%d/")
    fetched_at = datetime.now(timezone.utc).isoformat()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    news = []
    seen = set()
    article_links = []

    # الخطوة 1 — جيب كل اللينكات
    for url in urls:
        r = requests.get(url, impersonate="chrome120")
        soup = BeautifulSoup(r.text, "html.parser")
        section = url.split(".com/")[1].replace("/", "")

        for l in soup.find_all("a", href=lambda h: h and today in str(h)):
            title = l.get_text(strip=True)
            href = l.get("href", "")
            if not title or len(title) < 15 or href in seen:
                continue
            seen.add(href)
            article_links.append((href, title, section))

    # الخطوة 2 — جيب الـ timestamp من كل مقال بالتوازي
    def fetch_timestamp(args):
        href, title, section = args
        try:
            r = requests.get(href, impersonate="chrome120", timeout=10)
            soup = BeautifulSoup(r.text, "html.parser")
            meta = soup.find("meta", property="article:published_time")
            published_ts = meta.get("content", "") if meta else ""
            return href, title, section, published_ts
        except:
            return href, title, section, ""

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(fetch_timestamp, article_links))

    # الخطوة 3 — فلتر وبناء الـ news list
    for href, title, section, published_ts in results:
        if published_ts:
            try:
                dt = datetime.fromisoformat(published_ts.replace("+0000", "+00:00"))
                if dt < cutoff:
                    continue
                published_label = published_ts
            except:
                published_label = "today"
        else:
            published_label = "today"

        slug = href.split("/")[-1].replace(".html", "")
        category = section
        if any(k in slug for k in ["earnings", "profit", "results"]):
            category = "earnings"
        elif any(k in slug for k in ["trump", "fed", "inflation", "gdp", "economy"]):
            category = "economy"
        elif any(k in slug for k in ["oil", "gold", "commodity"]):
            category = "commodities"

        news.append({
            "source": "CNBC",
            "title": title,
            "link": href,
            "published_label": published_label,
            "published_ts": published_ts if published_ts else fetched_at,
            "category": category,
            "fetched_at": fetched_at
        })

    return news


_trump_api = None

def get_trump_api():
    global _trump_api
    if _trump_api is None:
        from truthbrush.api import Api
        _trump_api = Api(
            username=os.getenv("TRUTHSOCIAL_USERNAME"),
            password=os.getenv("TRUTHSOCIAL_PASSWORD")
        )
    return _trump_api

def get_trump_posts():
    fetched_at = datetime.now(timezone.utc).isoformat()
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    news = []

    try:
        api = get_trump_api()
        for s in api.pull_statuses("realDonaldTrump"):
            created_at = s.get("created_at", "")
            if not created_at:
                continue
            dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            if dt < cutoff:
                break
            content = BeautifulSoup(s.get("content", ""), "html.parser").get_text(strip=True)
            if not content or len(content) < 20 or content.startswith("http"):
                continue
            news.append({
                "source": "Trump/TruthSocial",
                "title": content[:150],
                "link": s.get("url", ""),
                "published_label": created_at,
                "published_ts": created_at,
                "category": "politics",
                "fetched_at": fetched_at
            })
    except Exception as e:
        print(f"  Trump Error: {e}")
        global _trump_api
        _trump_api = None  # reset لو فيه error

    return news


def get_all_news():
    all_news = []

    print("Fetching Investing.com...")
    inv = get_investing_news()
    print(f"  Found: {len(inv)} articles")
    all_news.extend(inv)

    print("Fetching CNBC...")
    cnbc = get_cnbc_news()
    print(f"  Found: {len(cnbc)} articles")
    all_news.extend(cnbc)

    print("Fetching Trump/TruthSocial...")
    trump = get_trump_posts()
    print(f"  Found: {len(trump)} posts")
    all_news.extend(trump)

    return all_news


if __name__ == "__main__":
    news = get_all_news()
    print(f"\nTotal: {len(news)} articles\n")
    for item in news:
        print(f"[{item['source']}][{item['category']}] {item['title'][:70]}")
        print(f"  published: {item['published_label']} | ts: {item['published_ts'][:19]}")
        print()