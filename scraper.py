import hashlib
import json
import re
from datetime import datetime, timezone
import feedparser
import requests

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
}

RSS_SOURCES = [
    ("Designboom", "國際賽事", "https://www.designboom.com/design/feed/"),
    ("Yanko Design", "國際賽事", "https://www.yankodesign.com/feed/"),
]

KEYWORDS = [
    "設計", "競賽", "比賽", "徵件", "公共藝術", "裝置", "視覺", "文創",
    "product", "industrial", "3d", "packaging", "installation", "design",
    "award", "competition", "challenge", "call", "exhibition", "contest",
]


def normalize_title(title: str) -> str:
    return re.sub(r"[\s\W_]+", "", (title or "").lower())


def parse_deadline(raw) -> str:
    if not raw:
        return ""
    if isinstance(raw, (int, float)):
        ts = raw / 1000 if raw > 1e12 else raw
        return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%d")
    m = re.search(r"(202\d)[/-](\d{1,2})[/-](\d{1,2})", str(raw))
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""


def find_contest_rows(obj):
    if isinstance(obj, list) and obj and isinstance(obj[0], dict):
        keys = set(obj[0].keys())
        if keys & {"title", "name", "contestName", "alias", "slug", "id"}:
            return obj
    if isinstance(obj, dict):
        for v in obj.values():
            found = find_contest_rows(v)
            if found:
                return found
    return []


def fetch_bhuntr() -> list[dict]:
    items = []
    seen_urls = set()
    api_url = "https://api.bhuntr.com/tw/cms/bhuntr/contest"
    limit = 30
    max_pages = 5
    last_payload = None

    try:
        for page in range(1, max_pages + 1):
            params = {
                "language": "tw",
                "limit": limit,
                "page": page,
                "sort": "mixed",
                "timeline": "notEnded",
                "location": "taiwan",
                "category": "107,108,109,110",
            }
            resp = requests.get(api_url, headers=HEADERS, params=params, timeout=20)
            resp.raise_for_status()
            payload = resp.json()
            last_payload = payload
            rows = find_contest_rows(payload)

            if not rows:
                break

            added_in_page = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                title = str(
                    row.get("title") or row.get("name") or row.get("contestName") or ""
                ).strip()
                slug = str(
                    row.get("alias") or row.get("slug") or row.get("id") or ""
                ).strip()
                url = str(
                    row.get("url")
                    or row.get("link")
                    or (f"https://bhuntr.com/tw/competitions/{slug}" if slug else "")
                ).strip()
                if not title or not url or url in seen_urls:
                    continue

                seen_urls.add(url)
                added_in_page += 1

                raw_deadline = (
                    row.get("deadline")
                    or row.get("deadlineAt")
                    or row.get("endTime")
                    or row.get("endDate")
                    or row.get("submissionEndTime")
                    or ""
                )
                deadline = parse_deadline(raw_deadline)
                prize = str(
                    row.get("prize") or row.get("topPrize") or row.get("prizeSummary") or "依簡章公告"
                )
                uid = hashlib.md5(url.encode("utf-8")).hexdigest()[:10]
                items.append({
                    "id": f"bh-{uid}",
                    "name": title[:100],
                    "platform": "獎金獵人",
                    "region": "TW",
                    "url": url,
                    "deadline": deadline,
                    "prize": prize,
                    "feeType": "unknown",
                    "feeNote": "依簡章",
                    "eligibility": "open",
                    "tags": ["獎金獵人"],
                    "notes": "",
                })

            print(f"[獎金獵人 API] page={page}, rows={len(rows)}, added={added_in_page}")

            if len(rows) < limit or added_in_page == 0:
                break

        print(f"[獎金獵人 API] 合計 {len(items)} 筆")
        if not items and last_payload is not None:
            print("[DEBUG sample]", str(last_payload)[:500])
    except Exception as e:
        print(f"[SKIP] 獎金獵人 API 失敗: {e}")
    return items


def fetch_all_rss() -> list[dict]:
    items = []
    for name, platform, url in RSS_SOURCES:
        try:
            resp = requests.get(
                url, headers={"User-Agent": HEADERS["User-Agent"]}, timeout=20
            )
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
                    "region": "INTL",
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

    seen_urls = set()
    seen_keys = set()
    clean_items = []
    for item in all_items:
        url = (item.get("url") or "").strip()
        key = f"{normalize_title(item['name'])}_{item['deadline']}"
        if url and url in seen_urls:
            continue
        if not url and (not key.strip("_") or key in seen_keys):
            continue
        if url:
            seen_urls.add(url)
        seen_keys.add(key)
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
