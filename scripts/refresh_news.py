# -*- coding: utf-8 -*-
"""
每日新闻聚合抓取脚本（仅使用 Python 标准库）。

功能：
- 拉取四个板块的 RSS / Atom 源；
- 解析标题、链接、来源、发布时间、摘要；
- 去重、按发布时间倒序，每个板块保留最新 10 条；
- 输出 data/news.json，供 index.html 读取；
- 单个源失败时跳过并记录，不影响其他板块；整体失败时回退到上一次数据。

在本地运行：
    python scripts/refresh_news.py
"""

import email.utils
import html
import json
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ---------------------------------------------------------------------------
# 新闻源配置：新增 / 调整板块或源时，只需要修改这里。
# ---------------------------------------------------------------------------
CATEGORIES = [
    {
        "key": "newmedia",
        "title": "新媒体运营",
        "sources": [
            {"name": "人人都是产品经理", "url": "https://www.woshipm.com/feed"},
            {"name": "运营派", "url": "https://www.yunyingpai.com/feed"},
        ],
    },
    {
        "key": "internet",
        "title": "互联网行业",
        "sources": [
            {"name": "虎嗅", "url": "https://www.huxiu.com/rss/0.xml"},
            {"name": "钛媒体", "url": "http://www.tmtpost.com/feed"},
            {"name": "爱范儿", "url": "https://www.ifanr.com/feed"},
            {"name": "少数派", "url": "https://sspai.com/feed"},
            {"name": "开源中国", "url": "https://www.oschina.net/news/rss"},
            {"name": "InfoQ 中文", "url": "https://www.infoq.cn/feed"},
        ],
    },
    {
        "key": "beauty",
        "title": "美妆护肤",
        "sources": [
            {"name": "Glossy", "url": "https://www.glossy.co/feed/"},
            {"name": "WWD", "url": "https://wwd.com/feed/"},
            {"name": "Beauty Industry Report", "url": "https://www.beautyindustryreport.com/feed/"},
        ],
    },
    {
        "key": "ai",
        "title": "AI 行业",
        "sources": [
            {"name": "雷锋网", "url": "https://www.leiphone.com/feed"},
            {"name": "TechCrunch AI", "url": "https://techcrunch.com/category/artificial-intelligence/feed/"},
            {"name": "The Verge AI", "url": "https://www.theverge.com/rss/ai-artificial-intelligence/index.xml"},
            {"name": "arXiv cs.AI", "url": "https://export.arxiv.org/rss/cs.AI"},
        ],
    },
]

MAX_PER_CATEGORY = 10
REQUEST_TIMEOUT = 15
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
)
CST = timezone(timedelta(hours=8))
ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_FILE = ROOT_DIR / "data" / "news.json"


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def localname(tag: str) -> str:
    return tag.split("}")[-1].lower()


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def decode_bytes(raw: bytes, content_type: str) -> str:
    enc = None
    m = re.search(r"charset=([^\s;]+)", content_type or "", re.I)
    if m:
        enc = m.group(1).strip('"')
    if not enc:
        m = re.search(rb'encoding="([^"]+)"', raw[:300])
        if m:
            enc = m.group(1).decode("ascii", "ignore")
    for candidate in [enc, "utf-8", "gb18030"]:
        if not candidate:
            continue
        try:
            return raw.decode(candidate)
        except (LookupError, UnicodeDecodeError):
            continue
    return raw.decode("utf-8", errors="replace")


def parse_date(value: str):
    if not value:
        return None
    value = value.strip()
    dt = None
    try:
        dt = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError):
        dt = None
    if dt is None:
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            dt = None
    if dt is not None and dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def fmt_display(dt: datetime) -> str:
    return dt.astimezone(CST).strftime("%Y-%m-%d %H:%M")


def fetch_feed(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
        raw = resp.read()
        content_type = resp.headers.get("Content-Type", "")
    return decode_bytes(raw, content_type)


def child_text(element, names):
    for child in element:
        if localname(child.tag) in names:
            if child.text:
                return child.text
            # Atom link 标签：链接在 href 属性里
            href = child.attrib.get("href")
            if href:
                return href
    return ""


def extract_items(root) -> list:
    """从 RSS <item> 或 Atom <entry> 中提取条目。"""
    items = []
    for element in root.iter():
        if localname(element.tag) in ("item", "entry"):
            title = clean_text(child_text(element, ("title",)))
            link = clean_text(child_text(element, ("link", "guid")))
            summary = clean_text(
                child_text(element, ("description", "summary", "content", "encoded"))
            )
            date_raw = child_text(element, ("pubdate", "published", "updated", "date"))
            dt = parse_date(date_raw)
            if title and link:
                items.append(
                    {
                        "title": title,
                        "link": link,
                        "summary": summary[:120],
                        "date_iso": dt.isoformat() if dt else "",
                        "date": fmt_display(dt) if dt else "",
                        "_dt": dt,
                    }
                )
    return items


def parse_feed(url: str, source_name: str) -> list:
    text = fetch_feed(url)
    root = ET.fromstring(text)
    items = extract_items(root)
    for item in items:
        item["source"] = source_name
    return items


def load_previous() -> dict:
    if DATA_FILE.exists():
        try:
            return json.loads(DATA_FILE.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def main() -> int:
    previous = load_previous()
    previous_items = {
        cat["key"]: cat.get("items", [])
        for cat in previous.get("categories", [])
    }

    now = datetime.now(CST)
    categories_out = []
    errors = []
    total = 0

    for category in CATEGORIES:
        collected = []
        seen = set()
        for source in category["sources"]:
            try:
                items = parse_feed(source["url"], source["name"])
                for item in items:
                    key = item["link"].split("?")[0] or item["title"].lower()
                    if key in seen:
                        continue
                    seen.add(key)
                    collected.append(item)
            except Exception as exc:  # 单源失败不影响整体
                errors.append(f"{category['key']} / {source['name']}: {exc}")

        # 按发布时间倒序，无日期的排在最后
        collected.sort(
            key=lambda x: x.get("_dt") or datetime.min.replace(tzinfo=timezone.utc),
            reverse=True,
        )
        items = [{k: v for k, v in it.items() if k != "_dt"} for it in collected[:MAX_PER_CATEGORY]]

        # 本次抓取为空时，回退到上一次数据
        if not items and previous_items.get(category["key"]):
            items = previous_items[category["key"]]
            errors.append(f"{category['key']}: 本次抓取为空，已沿用上一次数据")

        total += len(items)
        categories_out.append(
            {
                "key": category["key"],
                "title": category["title"],
                "items": items,
            }
        )

    payload = {
        "generated_at": now.isoformat(),
        "generated_at_cst": fmt_display(now),
        "categories": categories_out,
    }

    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    DATA_FILE.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"[refresh] 生成 {DATA_FILE.relative_to(ROOT_DIR)}，共 {total} 条新闻")
    for cat in categories_out:
        print(f"  - {cat['title']}: {len(cat['items'])} 条")
    if errors:
        print("[refresh] 警告：")
        for err in errors:
            print(f"  * {err}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
