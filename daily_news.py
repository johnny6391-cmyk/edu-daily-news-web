#!/usr/bin/env python3
"""
每日教育跨界動態早報（圖文大圖版：LINE Flex Message 輪播 ＋ 網頁版 JSON 自動同步）
"""

import email.utils
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

TZ_TAIPEI = timezone(timedelta(hours=8))

DEFAULT_TOPICS = [
    {
        "name": "社群網路 × 教育",
        "cover": "cover_social.png",
        "query": "(社群媒體 OR 社群平台 OR 兒少上網 OR 媒體素養 OR Threads OR TikTok) (教育 OR 校園 OR 青少年)",
    },
    {
        "name": "出版社 × 教科書",
        "cover": "cover_publisher.png",
        "query": "(出版社 OR 教科書 OR 數位教材 OR 翰林 OR 康軒 OR 南一 OR 奇鼎) (教育 OR 課綱 OR AI)",
    },
    {
        "name": "補習班 × 升學課綱",
        "cover": "cover_cram.png",
        "query": "(補習班 OR 補教 OR 108課綱 OR 雙語教育 OR 台語 OR 閩南語) (教育 OR AI OR 政策)",
    },
    {
        "name": "電子業 × 產學育才",
        "cover": "cover_tech.png",
        "query": "(電子業 OR 半導體 OR 科技業 OR 產學合作 OR AI教育) (教育 OR 人才培育)",
    },
]


def load_topics() -> list[dict]:
    """從 topics.json 讀取管理者設定的標籤與關鍵字；若格式異常則回退預設清單。"""
    config_path = Path("topics.json")
    if not config_path.exists():
        return DEFAULT_TOPICS
    try:
        raw = json.loads(config_path.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return DEFAULT_TOPICS
        loaded = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            if item.get("enabled", True) is False:
                continue
            name = str(item.get("name") or "").strip()
            query = str(item.get("query") or "").strip()
            if not name or not query:
                continue
            loaded.append(
                {
                    "name": name,
                    "cover": str(item.get("cover") or "cover_tech.png").strip(),
                    "query": query,
                }
            )
        return loaded if loaded else DEFAULT_TOPICS
    except Exception as exc:
        print(f"[WARN] 讀取 topics.json 失敗，改用預設標籤: {exc}", file=sys.stderr)
        return DEFAULT_TOPICS


GOOGLE_NEWS_RSS = (
    "https://news.google.com/rss/search?q={query}&hl=zh-TW&gl=TW&ceid=TW:zh-Hant"
)
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"


def fetch_og_image(article_url: str, fallback_url: str) -> str:
    """嘗試抓取新聞原始頁面的 og:image 大圖；失敗時回傳預設主題封面圖。"""
    try:
        req = urllib.request.Request(article_url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=6) as resp:
            final_url = resp.geturl()
            content_type = resp.headers.get("Content-Type", "")
            if "text/html" not in content_type:
                return fallback_url
            raw_html = resp.read(160_000).decode("utf-8", errors="ignore")

        patterns = [
            r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)["\']',
            r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image["\']',
            r'<meta[^>]+name=["\']twitter:image["\'][^>]+content=["\']([^"\']+)["\']',
        ]
        for pat in patterns:
            m = re.search(pat, raw_html, flags=re.IGNORECASE)
            if m:
                img_url = html.unescape(m.group(1)).strip()
                if img_url.startswith("//"):
                    img_url = "https:" + img_url
                elif img_url.startswith("/"):
                    img_url = urllib.parse.urljoin(final_url, img_url)
                if img_url.startswith("https://") and "googleusercontent.com" not in img_url:
                    return img_url
    except Exception:
        pass
    return fallback_url


def fetch_topic_news(topic: dict, web_base_url: str, max_items: int = 3) -> list[dict]:
    url = GOOGLE_NEWS_RSS.format(query=urllib.parse.quote(topic["query"]))
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    xml_bytes = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                xml_bytes = resp.read()
            break
        except urllib.error.HTTPError as exc:
            if exc.code == 429 and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            raise

    root = ET.fromstring(xml_bytes)
    cutoff = datetime.now(TZ_TAIPEI) - timedelta(days=7)
    items, seen = [], set()

    fallback_cover = (
        f"{web_base_url}/assets/{topic['cover']}"
        if web_base_url.startswith("https://")
        else ""
    )

    for item in root.findall("./channel/item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub_raw = (item.findtext("pubDate") or "").strip()
        if not title or not link:
            continue

        norm = re.sub(r"\s*-\s*[^-]+$", "", title).strip()
        if norm in seen:
            continue
        seen.add(norm)

        pub_dt = None
        if pub_raw:
            try:
                pub_dt = email.utils.parsedate_to_datetime(pub_raw).astimezone(TZ_TAIPEI)
            except Exception:
                pass
        if pub_dt and pub_dt < cutoff:
            continue

        items.append(
            {
                "topic": topic["name"],
                "title": title,
                "pub_date": pub_dt.strftime("%m/%d %H:%M") if pub_dt else "近期",
                "sort_ts": pub_dt.timestamp() if pub_dt else 0,
                "link": link,
                "cover": topic["cover"],
                "fallback_cover": fallback_cover,
            }
        )

    items.sort(key=lambda x: x["sort_ts"], reverse=True)
    selected = items[:max_items]

    for art in selected:
        art["image_url"] = fetch_og_image(art["link"], art["fallback_cover"])

    return selected


def collect_all_news(web_base_url: str) -> list[dict]:
    topics = load_topics()
    per_topic = 1 if len(topics) >= 6 else 2
    all_articles = []
    for idx, t in enumerate(topics):
        if idx > 0:
            time.sleep(1.5)
        try:
            all_articles.extend(fetch_topic_news(t, web_base_url, max_items=per_topic))
        except Exception as exc:
            print(f"[WARN] 抓取 {t['name']} 失敗: {exc}", file=sys.stderr)
    return all_articles


def summarize_structured(articles: list[dict], today_str: str, api_key: str) -> dict:
    model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    input_items = [
        {
            "id": i,
            "topic": a["topic"],
            "title": a["title"],
            "pub_date": a["pub_date"],
            "link": a["link"],
        }
        for i, a in enumerate(articles)
    ]

    prompt = f"""你是台灣教育產業早報主編。請根據今天（{today_str}）的新聞列表，為每一則產生簡潔有力的繁體中文重點摘要與教育環境連結。
請嚴格回傳純 JSON（不要加 ```json 標記），格式如下：
{{
  "today_insight": "1~2句總結今日跨產業對教育環境的整體觀察",
  "articles": [
    {{
      "id": 0,
      "short_title": "22字以內的精簡標題",
      "summary": "40~65字說明新聞核心內容",
      "edu_impact": "25~45字說明與教育現場、教材、教學或人才培育的連結"
    }}
  ]
}}

新聞列表：
{json.dumps(input_items, ensure_ascii=False)}"""

    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.3,
            "maxOutputTokens": 2048,
            "responseMimeType": "application/json",
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }

    req_url = f"{endpoint}?{urllib.parse.urlencode({'key': api_key})}"
    req = urllib.request.Request(
        req_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    parts = data["candidates"][0]["content"]["parts"]
    raw_text = "".join(p.get("text", "") for p in parts).strip()
    raw_text = re.sub(r"^```json\s*|\s*```$", "", raw_text, flags=re.DOTALL).strip()
    parsed = json.loads(raw_text)

    by_id = {int(item["id"]): item for item in parsed.get("articles", []) if "id" in item}
    enriched = []
    for i, art in enumerate(articles):
        ai = by_id.get(i, {})
        enriched.append(
            {
                "topic": art["topic"],
                "title": ai.get("short_title") or art["title"],
                "raw_title": art["title"],
                "pub_date": art["pub_date"],
                "link": art["link"],
                "image_url": art["image_url"],
                "cover": art["cover"],
                "summary": ai.get("summary") or art["title"],
                "edu_impact": ai.get("edu_impact") or "持續關注產業動態對教學與人才培育的影響。",
            }
        )

    return {
        "date": today_str,
        "today_insight": parsed.get("today_insight")
        or "跨產業與 AI 技術持續推動教育現場與人才培育轉型。",
        "articles": enriched,
    }


def build_fallback_structured(articles: list[dict], today_str: str) -> dict:
    return {
        "date": today_str,
        "today_insight": "今日精選社群、出版、補教與科技業與教育相關的最新頭條。",
        "articles": [
            {
                "topic": a["topic"],
                "title": a["title"],
                "raw_title": a["title"],
                "pub_date": a["pub_date"],
                "link": a["link"],
                "image_url": a["image_url"],
                "cover": a["cover"],
                "summary": a["title"],
                "edu_impact": "點擊閱讀原文了解最新教育產業動態。",
            }
            for a in articles
        ],
    }


def save_web_data(report: dict, date_key: str) -> None:
    data_dir = Path("docs/data")
    data_dir.mkdir(parents=True, exist_ok=True)

    day_file = data_dir / f"{date_key}.json"
    day_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    index_file = data_dir / "index.json"
    existing = []
    if index_file.exists():
        try:
            existing = json.loads(index_file.read_text(encoding="utf-8"))
        except Exception:
            existing = []

    merged = [date_key] + [d for d in existing if d != date_key]
    merged = merged[:30]  # 保留最近 30 天歷史早報
    index_file.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")


def build_line_flex_carousel(report: dict, web_base_url: str) -> dict:
    bubbles = []

    # 1. 首張封面總覽卡片（含網頁版按鈕）
    cover_url = (
        f"{web_base_url}/assets/cover_tech.png"
        if web_base_url.startswith("https://")
        else None
    )
    intro_bubble = {
        "type": "bubble",
        "size": "mega",
        "body": {
            "type": "box",
            "layout": "vertical",
            "spacing": "md",
            "contents": [
                {
                    "type": "text",
                    "text": f"📰 教育跨界早報 {report['date']}",
                    "weight": "bold",
                    "size": "lg",
                    "color": "#0D7A5F",
                    "wrap": True,
                },
                {
                    "type": "text",
                    "text": f"💡 今日觀察：\n{report['today_insight']}",
                    "size": "sm",
                    "color": "#333333",
                    "wrap": True,
                },
                {
                    "type": "text",
                    "text": "👉 向左滑動查看各領域圖文卡片",
                    "size": "xs",
                    "color": "#888888",
                    "wrap": True,
                },
            ],
        },
    }
    if cover_url:
        intro_bubble["hero"] = {
            "type": "image",
            "url": cover_url,
            "size": "full",
            "aspectRatio": "16:9",
            "aspectMode": "cover",
        }
    if web_base_url.startswith("https://"):
        intro_bubble["footer"] = {
            "type": "box",
            "layout": "vertical",
            "contents": [
                {
                    "type": "button",
                    "style": "primary",
                    "color": "#0D7A5F",
                    "action": {
                        "type": "uri",
                        "label": "開啟圖文對照網頁版",
                        "uri": web_base_url,
                    },
                }
            ],
        }
    bubbles.append(intro_bubble)

    # 2. 各則新聞大圖輪播卡片（LINE 輪播上限 12 張，扣掉封面最多放 11 則）
    for art in report["articles"][:11]:
        bubble = {
            "type": "bubble",
            "size": "mega",
            "body": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {
                        "type": "text",
                        "text": f"{art['topic']} ・ {art['pub_date']}",
                        "size": "xs",
                        "weight": "bold",
                        "color": "#B86E14",
                        "wrap": True,
                    },
                    {
                        "type": "text",
                        "text": art["title"][:60],
                        "weight": "bold",
                        "size": "md",
                        "color": "#181A19",
                        "wrap": True,
                        "maxLines": 3,
                    },
                    {
                        "type": "text",
                        "text": art["summary"][:120],
                        "size": "sm",
                        "color": "#4E5450",
                        "wrap": True,
                        "maxLines": 4,
                    },
                    {
                        "type": "text",
                        "text": f"🎓 {art['edu_impact'][:90]}",
                        "size": "xs",
                        "color": "#0D7A5F",
                        "wrap": True,
                        "maxLines": 3,
                    },
                ],
            },
            "footer": {
                "type": "box",
                "layout": "vertical",
                "spacing": "sm",
                "contents": [
                    {
                        "type": "button",
                        "style": "primary",
                        "color": "#0D7A5F",
                        "height": "sm",
                        "action": {
                            "type": "uri",
                            "label": "閱讀原文",
                            "uri": art["link"],
                        },
                    }
                ],
            },
        }
        img_url = art.get("image_url") or ""
        if img_url.startswith("https://"):
            bubble["hero"] = {
                "type": "image",
                "url": img_url,
                "size": "full",
                "aspectRatio": "16:9",
                "aspectMode": "cover",
            }
        bubbles.append(bubble)

    return {
        "type": "flex",
        "altText": f"📰 {report['date']} 每日教育跨界動態早報（圖文卡片）",
        "contents": {
            "type": "carousel",
            "contents": bubbles,
        },
    }


def push_to_line(flex_msg: dict, channel_token: str, user_id: str) -> None:
    req = urllib.request.Request(
        "https://api.line.me/v2/bot/message/push",
        data=json.dumps({"to": user_id, "messages": [flex_msg]}).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {channel_token}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"LINE API 錯誤 {resp.status}")
    except urllib.error.HTTPError as exc:
        raise RuntimeError(
            f"LINE API 錯誤 {exc.code}: {exc.read().decode('utf-8', 'replace')}"
        ) from exc


def main() -> int:
    now_tw = datetime.now(TZ_TAIPEI)
    today_str = now_tw.strftime("%Y/%m/%d (%a)")
    date_key = now_tw.strftime("%Y-%m-%d")

    web_base_url = os.getenv("WEB_BASE_URL", "").strip().rstrip("/")
    articles = collect_all_news(web_base_url)

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    if gemini_key and articles:
        try:
            report = summarize_structured(articles, today_str, gemini_key)
        except Exception as exc:
            print(f"[WARN] Gemini 摘要失敗，改用備援清單: {exc}", file=sys.stderr)
            report = build_fallback_structured(articles, today_str)
    else:
        report = build_fallback_structured(articles, today_str)

    save_web_data(report, date_key)
    flex_msg = build_line_flex_carousel(report, web_base_url)

    if os.getenv("DRY_RUN", "").lower() in ("1", "true", "yes"):
        print(f"=== DRY RUN: 已寫入 docs/data/{date_key}.json ({len(report['articles'])} 則) ===")
        print(f"=== LINE Flex Carousel 卡片數: {len(flex_msg['contents']['contents'])} 張 ===")
        return 0

    line_token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "").strip()
    line_user_id = os.getenv("LINE_USER_ID", "").strip()
    if not line_token or not line_user_id:
        print("[ERROR] 缺少 LINE_CHANNEL_ACCESS_TOKEN 或 LINE_USER_ID", file=sys.stderr)
        return 1

    push_to_line(flex_msg, line_token, line_user_id)
    print(f"[OK] 已更新網頁版並推播 {today_str} 圖文早報至 LINE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
