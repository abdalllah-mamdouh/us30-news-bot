import json
import os
from datetime import datetime, timezone, timedelta

STORAGE_FILE = "news_storage.json"

def load_storage():
    if not os.path.exists(STORAGE_FILE):
        return {"articles": {}, "last_cleaned": ""}
    with open(STORAGE_FILE, "r") as f:
        return json.load(f)

def save_storage(data):
    with open(STORAGE_FILE, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def clean_old_articles(storage):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    before = len(storage["articles"])
    storage["articles"] = {
        k: v for k, v in storage["articles"].items()
        if datetime.fromisoformat(v["fetched_at"].replace("Z", "+00:00")) > cutoff
    }
    after = len(storage["articles"])
    if before != after:
        print(f"  Cleaned: {before - after} old articles")
    storage["last_cleaned"] = datetime.now(timezone.utc).isoformat()
    return storage

def get_new_articles(articles):
    storage = load_storage()
    storage = clean_old_articles(storage)

    new_articles = []
    for article in articles:
        key = article["link"]
        if key not in storage["articles"]:
            storage["articles"][key] = {
                **article,
                "analyzed": False,
                "relevant": None,
                "impact": None,
                "direction": None,
                "reason": None
            }
            new_articles.append(article)

    save_storage(storage)
    print(f"  New: {len(new_articles)} | Already seen: {len(articles) - len(new_articles)}")
    return new_articles

def mark_analyzed(link, relevant, impact=None, direction=None, reason=None):
    storage = load_storage()
    if link in storage["articles"]:
        storage["articles"][link].update({
            "analyzed": True,
            "relevant": relevant,
            "impact": impact,
            "direction": direction,
            "reason": reason
        })
    save_storage(storage)

def get_unanalyzed():
    storage = load_storage()
    return [
        v for v in storage["articles"].values()
        if not v.get("analyzed")
    ]

def get_all_stored():
    storage = load_storage()
    return list(storage["articles"].values())