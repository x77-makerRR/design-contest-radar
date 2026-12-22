import hashlib
import json
import re
from datetime import datetime, timezone
import feedparser
import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

RSS_SOURCES = [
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

def fetch_bhuntr() -> list[dict]:
    """改打獎金獵人公開 JSON API（避開 SPA 空殼頁面）"""
    items = []
    api_url = "https://bhuntr.com/api/v2/competitions"
    params = {
        "page": 1,
        "limit": 40,
        "sort": "newest",
        "locale": "tw",
    }
    try:
        resp = requests.get(api_url, headers={**HEADERS, "Accept": "application/json"}, params=params, timeout=20)
        if resp.status_code == 200 and "application/json" in resp.headers.get("Content-Type", ""):
            data = resp.json()
            rows = data.get("data") or data.get("items") or data.get("list") or []
            for row in rows:
                title = (row.get("title") or row.get("name") or "").strip()
                slug = row.get("slug") or row.get("id") or ""
                if not title or not slug:
                    continue
                url = f"https://bhuntr.com/tw/competitions/{slug}"
                raw_deadline = str(row.get("deadline") or row.get("endDate") or row.get("end_at") or "")
                m = re.search(r"(202\d)[/-](\d{1,2})[/-](\d{1,2})", raw_deadline)
                deadline = f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""
                uid = hashlib.md5(url.encode("utf-8")).hexdigest()[:10]
                items.append({
                    "id": f"bh-{uid}",
                    "name": title[:100],
                    "platform": "獎金獵人",
                    "region": "TW",
                    "url": url,
                    "deadline": deadline,
                    "prize": str(row.get("prize") or "依簡章公告"),
                    "feeType": "unknown",
                    "feeNote": "依簡章",
                    "eligibility": "open",
                    "tags": ["獎金獵人"],
                    "notes": "",
                })
            print(f"[獎金獵人 API] status={resp.status_code}, items={len(items)}")
        else:
            print(f"[獎金獵人 API] 非預期回應 status={resp.status_code}, type={resp.headers.get('Content-Type')}")
    except Exception as e:
        print(f"[SKIP] 獎金獵人 API 失敗: {e}")

    # 如果 API 欄位改版抓到 0 筆，自動退回解析 sitemap.xml
    if not items:
        try:
            sm = requests.get("https://bhuntr.com/sitemap.xml", headers=HEADERS, timeout=20)
            if sm.status_code == 200:
                urls = re.findall(r"<loc>(https://bhuntr\.com/tw/competitions/[^<]+)</loc>", sm.text)
                for url in urls[:30]:
                    slug = url.rstrip("/").split("/")[-1]
                    uid = hashlib.md5(url.encode("utf-8")).hexdigest()[:10]
                    items.append({
                        "id": f"bh-{uid}",
                        "name": f"獎金獵人徵件：{slug}",
                        "platform": "獎金獵人",
                        "region": "TW",
                        "url": url,
                        "deadline": "",
                        "prize": "依簡章公告",
                        "feeType": "unknown",
                        "feeNote": "依簡章",
                        "eligibility": "open",
                        "tags": ["獎金獵人"],
                        "notes": "來自 sitemap（點開連結查看標題與簡章）",
                    })
                print(f"[獎金獵人 Sitemap] items={len(items)}")
        except Exception as e:
            print(f"[SKIP] 獎金獵人 Sitemap 失敗: {e}")

    return items[:40]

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
    all_items = []
    all_items.extend(fetch_bhuntr())
    all_items.extend(fetch_all_rss())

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
