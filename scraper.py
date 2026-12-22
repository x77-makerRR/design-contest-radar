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
    """遞迴自動找出包含比賽資料的 list（不管包在幾層 dict 裡）"""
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
    api_url = "https://api.bhuntr.com/tw/cms/bhuntr/contest"
    params = {
        "language": "tw",
        "limit": 24,
        "page": 1,
        "sort": "mixed",
        "timeline": "notEnded",
        "location": "taiwan",
        "category": "107,108,109,110",
    }
    try:
        resp = requests.get(api_url, headers=HEADERS, params=params, timeout=20)
        resp.raise_for_status()
        payload = resp.json()
        rows = find_contest_rows(payload)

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
            if not title or not url:
                continue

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
