import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}

def fetch_all_rss() -> list[dict]:
    items = []
    for name, platform, url in RSS_SOURCES:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=20)
            resp.raise_for_status()
            feed = feedparser.parse(resp.text)
            entries = getattr(feed, "entries", [])[:20]
            print(f"[{name}] status={resp.status_code}, entries={len(entries)}")
            for entry in entries:
                title = (getattr(entry, "title", "") or "").strip()
                link = (getattr(entry, "link", "") or "").strip()
                summary = (getattr(entry, "summary", "") or "").strip()
                if not title or not link:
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
