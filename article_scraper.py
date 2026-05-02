from curl_cffi import requests
from bs4 import BeautifulSoup
import concurrent.futures


def scrape_investing_article(url):
    try:
        r = requests.get(url, impersonate="chrome120", headers={
            "Referer": "https://www.google.com/search?q=investing+news",
            "Accept": "text/html,application/xhtml+xml",
        }, timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")

        divs = [(len(d.get_text(strip=True)), d) for d in soup.find_all("div") if len(d.get_text(strip=True)) > 200]
        divs.sort(key=lambda x: x[0], reverse=True)

        if len(divs) < 2:
            return None

        _, div = divs[1]
        for tag in div.find_all(["script", "style", "nav", "aside"]):
            tag.decompose()

        paragraphs = [p.get_text(strip=True) for p in div.find_all("p") if len(p.get_text(strip=True)) > 30]
        if not paragraphs:
            return None

        return " ".join(paragraphs[:10])

    except Exception as e:
        print(f"  Investing error: {e}")
        return None


def scrape_cnbc_article(url):
    try:
        r = requests.get(url, impersonate="chrome120", timeout=15)
        soup = BeautifulSoup(r.text, "html.parser")

        article = soup.find("div", class_=lambda c: c and "ArticleBody" in str(c))
        if not article:
            return None

        paragraphs = [p.get_text(strip=True) for p in article.find_all("p") if len(p.get_text(strip=True)) > 30]
        if not paragraphs:
            return None

        return " ".join(paragraphs[:10])

    except Exception as e:
        print(f"  CNBC error: {e}")
        return None


def scrape_article(article):
    source = article.get("source", "")
    url = article.get("link", "")
    title = article.get("title", "")

    if source == "Trump/TruthSocial":
        return {**article, "full_content": title}

    if source == "Investing.com":
        content = scrape_investing_article(url)
    elif source == "CNBC":
        content = scrape_cnbc_article(url)
    else:
        content = None

    status = "✓" if content else "✗"
    print(f"  {status} [{source}] {title[:50]}")

    return {**article, "full_content": content or title}


def scrape_all_articles(articles, max_workers=5):
    print(f"Scraping {len(articles)} articles...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        results = list(executor.map(scrape_article, articles))
    successful = sum(1 for r in results if r.get("full_content") and r["full_content"] != r.get("title"))
    print(f"  Successful: {successful}/{len(articles)}")
    return results


if __name__ == "__main__":
    test_articles = [
        {
            "source": "Investing.com",
            "title": "U.S. economic growth accelerates in first quarter",
            "link": "https://www.investing.com/news/economic-indicators/us-economy-grows-by-20-in-first-quarter-4649333"
        },
        {
            "source": "CNBC",
            "title": "Treasury I Bond rate through October 2026",
            "link": "https://www.cnbc.com/2026/04/30/treasury-i-bond-rate-through-october-2026.html"
        },
        {
            "source": "Trump/TruthSocial",
            "title": "Jerome Powell wants to stay at the Fed because he cannot get a job elsewhere",
            "link": "https://truthsocial.com/@realDonaldTrump"
        }
    ]

    results = scrape_all_articles(test_articles)
    print()
    for r in results:
        print(f"[{r['source']}] {r['title'][:50]}")
        print(f"Content: {len(r.get('full_content', ''))} chars")
        print(r.get("full_content", "")[:200])
        print()