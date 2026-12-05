"""HostinoX daily publisher: RSS -> Persian summary (LLM) -> Telegram channel."""
import html, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

FEEDS = [  # منابع خبر؛ قابل تغییر
    "https://www.theverge.com/rss/index.xml",
    "https://techcrunch.com/feed/",
    "https://feeds.arstechnica.com/arstechnica/index",
    "https://blog.cloudflare.com/rss/",
]
NEWS_COUNT = 4
STATE_FILE = "state.json"
TEHRAN = timezone(timedelta(hours=3, minutes=30))
UA = {"User-Agent": "Mozilla/5.0 (HostinoXBot)"}


def env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"متغیر {name} تنظیم نشده است")
    return value


def http(url, data=None, headers=None, limit=3_000_000):
    body = json.dumps(data).encode() if data is not None else None
    h = {**UA, **(headers or {})}
    if body:
        h["Content-Type"] = "application/json"
    with urllib.request.urlopen(urllib.request.Request(url, body, h), timeout=90) as r:
        return r.read(limit).decode("utf-8", "replace")


def local(tag):
    return tag.rsplit("}", 1)[-1]


def parse_date(text):
    try:
        d = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def parse_feed(xml):
    items = []
    for node in ET.fromstring(xml.strip()).iter():
        if local(node.tag) not in ("item", "entry"):
            continue
        it = {"title": "", "link": "", "date": None, "text": "", "image": "", "video": ""}
        raw = ""
        for c in node:
            name, value = local(c.tag), (c.text or "").strip()
            url, kind = c.get("url", ""), c.get("type", "") or c.get("medium", "")
            if name == "title":
                it["title"] = value
            elif name == "link" and c.get("rel", "alternate") == "alternate":
                it["link"] = c.get("href") or value
            elif name in ("pubDate", "published") or (name == "updated" and not it["date"]):
                it["date"] = parse_date(value)
            elif name in ("description", "summary", "content", "encoded") and not url:
                raw += " " + "".join(c.itertext())
            if url.startswith("http"):
                if "video" in kind and ".mp4" in url:
                    it["video"] = url
                elif "image" in kind or name == "thumbnail" or re.search(r"\.(jpe?g|png)", url):
                    it["image"] = it["image"] or url
        if not it["image"]:
            m = re.search(r'<img[^>]+src=["\'](https?://[^"\']+)', raw)
            it["image"] = html.unescape(m.group(1)) if m else ""
        it["text"] = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())[:1500]
        if it["title"] and it["link"].startswith("https://"):
            items.append(it)
    return items


def og(page, prop):
    for tag in re.findall(r"<meta[^>]+>", page):
        if re.search(rf'property=["\']og:{prop}["\']', tag):
            m = re.search(r'content=["\'](https?://[^"\']+)', tag)
            if m:
                return html.unescape(m.group(1))
    return ""


de
