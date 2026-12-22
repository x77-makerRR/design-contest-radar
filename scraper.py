import hashlib
import json
import re
from datetime import datetime, timezone
import feedparser

RSS_SOURCES = [
    # 國際設計競賽與徵件
    ("Dezeen Awards", "國際賽事", "https://www.dezeen.com/awards/feed/"),
    ("Designboom", "國際賽事", "https://www.designboom.com/design/feed/"),
    ("Yanko Design", "國際賽事", "https://www.yankodesign.com/feed/"),
]

KEYWORDS = [
    "設計", "競賽", "比賽", "徵件", "公共藝術", "裝置", "視覺", "文創",
    "product", "industrial", "3d", "packaging", "installation", "design award", "competition"
]

def normalize_title(title: str) -> str:
    return re.sub(r"[\s\W_]+", "", (title or "").lower())

def fetch_all_rss() -> list[dict]:
    items = []
    for name, platform, url in RSS_SOURCES:
        try:
            feed = feedparser.parse(url)
            for entry in getattr(feed, "entries", [])[:20]:
                title = (getattr(entry, "title", "") or "").strip()
                link = (getattr(entry, "link", "") or "").strip()
                summary = (getattr(entry, "summary", "") or "").strip()
                if not title or not link:
                    continue
                if not any(k.lower() in f"{title} {summary}".lower() for k in KEYWORDS):
                    continue
                uid = hashlib.md5(link.encode("utf-8")).hexdigest()[:10]
                items.append({
                    "id": f"rss-{uid}",
                    "name": title,
                    "platform": platform,
                    "region": "INTL" if platform == "國際賽事" else "TW",
                    "url": link,
                    "deadline": "",
                    "prize": "依簡章公告",
                    "feeType": "unknown",
                    "feeNote": "依簡章",
                    "eligibility": "open",
                    "tags": [name],
                    "notes": re.sub(r"<[^>]+>", "", summary)[:150],
                })
        except Exception as e:
            print(f"[SKIP] {name} 失敗: {e}")
    return items

def main():
    all_items = fetch_all_rss()
    seen = set()
    clean_items = []
    for item in all_items:
        key = f"{normalize_title(item['name'])}_{item['deadline']}"
        if not key.strip("_") or key in seen:
            continue
        seen.add(key)
        clean_items.append(item)

    clean_items.sort(key=lambda x: (x["deadline"] == "", x["deadline"] or "9999-12-31"))
    output = {
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "count": len(clean_items),
        "items": clean_items,
    }
    with open("competitions.json", "w", encoding="utf-8") as f:
        json.dump(output, f, ensure_ascii=False, indent=2)
    print(f"完成！共輸出 {len(clean_items)} 筆比賽。")

if __name__ == "__main__":
    main()
