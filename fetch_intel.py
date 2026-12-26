#!/usr/bin/env python3
"""Automated MLB Rivals Official & JP/KR Intel Fetcher for CLE War Room.

Fetches public official Com2uS notices (ZH-Hant / KO / JA), Google News RSS
across ZH-TW / KR / JP / EN, and Reddit r/MLB_Rivals feed. Classifies update
notices, coupon/event alerts, and CLE Meta_Brain v2.1 impact items, then
updates cle_state.json and rebuilds the GitHub Pages site (docs/index.html).
"""

from __future__ import annotations

import datetime as dt
import email.utils
import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent
STATE_PATH = BASE_DIR / "cle_state.json"

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

UPDATE_KEYWORDS = [
    "更新維護", "版本更新", "更新通知", "伺服器patch", "維護通知", "開發者筆記",
    "v4.", "v5.", "업데이트", "점검", "개발자 노트", "アップデート", "メンテナンス",
    "update notice", "maintenance", "dev note", "patch"
]

EVENT_KEYWORDS = [
    "優惠券", "簽到", "免費", "界限突破", "活動", "挖角", "特別製作所", "回饋",
    "쿠폰", "이벤트", "출석", "무료", "クーポン", "イベント", "coupon", "free", "event"
]

CLE_META_KEYWORDS = [
    "cle", "guardians", "克里夫蘭", "守護者", "純模擬", "排名戰",
    "球威", "變化", "潛力", "技能", "長中繼", "moment", "hof", "sig", "signature",
    "holderman", "fingers", "kluber", "clase", "gaddis", "blyleven", "ruth", "judge", "kwan",
    "시뮬", "스킬", "잠재력", "모먼트", "명예의 전당", "에펨코리아", "fmkorea",
    "スキル", "潜在", "モーメント", "シミュレーション"
]

RSS_SOURCES = [
    {
        "region": "TW官方",
        "lang": "zh-TW",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('site:community.withhive.com/MLB9IRIVALS/zh-hant')
        + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
    },
    {
        "region": "TW社群",
        "lang": "zh-TW",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('"MLB 9局職棒勁旅對決" 更新 OR 活動 OR 優惠券 OR 技能')
        + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
    },
    {
        "region": "KR韓網",
        "lang": "ko",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('"MLB 라이벌" OR "MLB 9이닝스 라이벌" 업데이트 OR 스킬 OR 모먼트 OR 시뮬')
        + "&hl=ko&gl=KR&ceid=KR:ko",
    },
    {
        "region": "KR官方",
        "lang": "ko",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('site:community.withhive.com/MLB9IRIVALS/ko')
        + "&hl=ko&gl=KR&ceid=KR:ko",
    },
    {
        "region": "JP日網",
        "lang": "ja",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('"MLB 9イニングス ライバルズ" OR "MLBライバルズ" アップデート OR スキル OR イベント')
        + "&hl=ja&gl=JP&ceid=JP:ja",
    },
    {
        "region": "JP官方",
        "lang": "ja",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('site:community.withhive.com/MLB9IRIVALS/ja')
        + "&hl=ja&gl=JP&ceid=JP:ja",
    },
    {
        "region": "EN全球",
        "lang": "en",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('"MLB Rivals" Com2uS update OR maintenance OR HOF OR Moment OR skill')
        + "&hl=en-US&gl=US&ceid=US:en",
    },
    {
        "region": "JP技能基準",
        "lang": "ja",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('site:gamewith.jp/mlb9inrivals スキル OR HOF OR モーメント')
        + "&hl=ja&gl=JP&ceid=JP:ja",
    },
    {
        "region": "TW巴哈基準",
        "lang": "zh-TW",
        "url": "https://news.google.com/rss/search?q="
        + urllib.parse.quote('site:forum.gamer.com.tw "MLB 勁旅對決" 技能 OR HOF OR 計算機')
        + "&hl=zh-TW&gl=TW&ceid=TW:zh-Hant",
    },
]

HIVE_BOARD_PAGES = [
    ("TW官方公告", "https://community.withhive.com/MLB9IRIVALS/zh-hant/board/2"),
    ("TW版本更新", "https://community.withhive.com/MLB9IRIVALS/zh-hant/board/9"),
    ("KR版本更新", "https://community.withhive.com/MLB9IRIVALS/ko/board/9"),
    ("JP版本更新", "https://community.withhive.com/MLB9IRIVALS/ja/board/9"),
]

REDDIT_RSS = "https://www.reddit.com/r/MLB_Rivals/new/.rss"


def http_get(url: str, timeout: int = 18) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-TW,zh;q=0.9,ko;q=0.8,ja;q=0.7,en;q=0.6",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
        return raw.decode(charset, errors="replace")


def clean_text(text: str) -> str:
    text = re.sub(r"<[^>]+>", " ", text or "")
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def parse_pub_date(raw: str | None) -> str:
    if not raw:
        return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    raw = raw.strip()
    m = re.search(r"(\d{4}-\d{2}-\d{2})", raw)
    if m:
        return m.group(1)
    try:
        parsed = email.utils.parsedate_to_datetime(raw)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d")
    except Exception:
        return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


def classify_item(title: str, summary: str = "") -> tuple[list[str], str, str | None]:
    blob = f"{title} {summary}".lower()
    tags: list[str] = []
    version_match = re.search(r"v\d+\.\d+\.\d+", blob, re.IGNORECASE)
    version = version_match.group(0).lower() if version_match else None

    is_update = any(k.lower() in blob for k in UPDATE_KEYWORDS)
    is_event = any(k.lower() in blob for k in EVENT_KEYWORDS)
    is_meta = any(k.lower() in blob for k in CLE_META_KEYWORDS)

    if is_update:
        tags.append("官方更新/維護")
    if is_event:
        tags.append("活動/優惠券")
    if is_meta:
        tags.append("CLE/Meta相關")
    if not tags:
        tags.append("一般情報")

    if is_update and version:
        impact = f"偵測到版本 {version} 更新資訊，建議維護後檢查技能／潛力／新卡是否影響 CLE 規則。"
    elif is_update:
        impact = "官方維護或改版通知，請留意更新日期與停機時段。"
    elif is_event and is_meta:
        impact = "含免費資源／特殊卡活動，請比對 CLE 常駐收割與防呆紅線。"
    elif is_event:
        impact = "活動或優惠券資訊，建議檢查是否可免費領取。"
    elif is_meta:
        impact = "涉及純模擬技能、潛力或核心球員討論，值得追蹤韓日實測風向。"
    else:
        impact = "一般社群／官方動態。"

    return tags, impact, version


def fetch_rss(source: dict[str, str], limit: int = 8) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        xml_text = http_get(source["url"])
        root = ET.fromstring(xml_text)
        for node in root.findall(".//item")[:limit]:
            title = clean_text(node.findtext("title") or "")
            link = (node.findtext("link") or "").strip()
            pub = parse_pub_date(node.findtext("pubDate"))
            desc = clean_text(node.findtext("description") or "")[:180]
            if not title or not link:
                continue
            tags, impact, version = classify_item(title, desc)
            items.append(
                {
                    "date": pub,
                    "region": source["region"],
                    "title": title,
                    "url": link,
                    "tags": tags,
                    "version": version,
                    "impact": impact,
                }
            )
    except Exception as exc:
        print(f"[warn] RSS {source['region']} failed: {exc}", file=sys.stderr)
    return items


def fetch_reddit(limit: int = 8) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        xml_text = http_get(REDDIT_RSS)
        root = ET.fromstring(xml_text)
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall("atom:entry", ns)[:limit]:
            title = clean_text(entry.findtext("atom:title", "", ns))
            link_el = entry.find("atom:link", ns)
            link = link_el.attrib.get("href", "") if link_el is not None else ""
            updated = parse_pub_date(entry.findtext("atom:updated", "", ns))
            if not title or not link:
                continue
            tags, impact, version = classify_item(title)
            items.append(
                {
                    "date": updated,
                    "region": "Reddit社群",
                    "title": title,
                    "url": link,
                    "tags": tags,
                    "version": version,
                    "impact": impact,
                }
            )
    except Exception as exc:
        print(f"[warn] Reddit feed failed: {exc}", file=sys.stderr)
    return items


def fetch_hive_board(label: str, url: str, limit: int = 12) -> list[dict[str, Any]]:
    """Best-effort parser for Com2uS Hive community SSR pages."""
    items: list[dict[str, Any]] = []
    try:
        body = http_get(url)
        # Extract anchor tags pointing to /MLB9IRIVALS/<lang>/board/<id>/<post_id>
        pattern = re.compile(
            r'href="(/(?:MLB9IRIVALS)/(?:zh-hant|ko|ja|en)/board/[^"]+/\d+)"[^>]*>(.*?)</a>',
            re.IGNORECASE | re.DOTALL,
        )
        seen_urls: set[str] = set()
        for m in pattern.finditer(body):
            rel_url = m.group(1)
            full_url = "https://community.withhive.com" + rel_url
            if full_url in seen_urls:
                continue
            title = clean_text(m.group(2))
            if len(title) < 4:
                continue
            seen_urls.add(full_url)
            tags, impact, version = classify_item(title)
            items.append(
                {
                    "date": dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).strftime("%Y-%m-%d"),
                    "region": label,
                    "title": title,
                    "url": full_url,
                    "tags": tags,
                    "version": version,
                    "impact": impact,
                }
            )
            if len(items) >= limit:
                break
    except Exception as exc:
        print(f"[warn] Hive board {label} failed: {exc}", file=sys.stderr)
    return items


def run_fetch(mode: str = "routine", dry_run: bool = False) -> dict[str, Any]:
    now_tw = dt.datetime.now(dt.timezone(dt.timedelta(hours=8)))
    now_str = now_tw.strftime("%Y-%m-%d %H:%M (UTC+8)")
    today_str = now_tw.strftime("%Y-%m-%d")

    state = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    intel = state.setdefault(
        "intel",
        {
            "lastSyncAt": now_str,
            "lastMode": mode,
            "schedule": {
                "routine": "每 2 天一次（台灣時間 20:00）",
                "tuesdayPreCheck": "每週二 18:00 偵測官方維護／改版公告",
                "wednesdayPostUpdate": "每週三 16:00 維護後深度掃描",
                "officialPattern": "Com2uS 固定於每月中旬週二 17:00 公告 → 週三維護更新",
            },
            "updateAlert": {
                "active": False,
                "headline": "尚無新版本維護警報（目前追蹤基準：v4.09.00）",
                "detectedVersion": "v4.09.00",
                "nextExpectedWindow": "2027 年 1 月中旬（週二公告 → 週三維護）",
            },
            "items": [],
        },
    )

    fetched: list[dict[str, Any]] = []
    if not dry_run:
        for label, url in HIVE_BOARD_PAGES:
            fetched.extend(fetch_hive_board(label, url))
        for src in RSS_SOURCES:
            fetched.extend(fetch_rss(src))
        fetched.extend(fetch_reddit())

    # Merge with existing items, deduplicating by normalized title
    existing_items: list[dict[str, Any]] = intel.get("items", [])
    merged_map: dict[str, dict[str, Any]] = {}
    for item in existing_items:
        key = re.sub(r"\s+", " ", (item.get("title") or "").strip().lower()) or item.get("url", "")
        merged_map[key] = item

    new_count = 0
    for item in fetched:
        key = re.sub(r"\s+", " ", (item.get("title") or "").strip().lower()) or item.get("url", "")
        if key not in merged_map:
            new_count += 1
        merged_map[key] = item

    merged = sorted(
        merged_map.values(),
        key=lambda x: (x.get("date", "0000-00-00"), "官方更新/維護" in x.get("tags", [])),
        reverse=True,
    )[:60]

    # Detect recent update notice within last 7 days
    cutoff = (now_tw - dt.timedelta(days=7)).strftime("%Y-%m-%d")
    recent_updates = [
        it
        for it in merged
        if "官方更新/維護" in it.get("tags", []) and it.get("date", "") >= cutoff
    ]

    if recent_updates:
        top = recent_updates[0]
        intel["updateAlert"] = {
            "active": True,
            "headline": f"偵測到最新官方更新／維護公告：{top['title']}（{top['date']}）",
            "detectedVersion": top.get("version") or intel["updateAlert"].get("detectedVersion", "v4.09.00"),
            "nextExpectedWindow": "請於維護完成後確認技能／潛力與新活動變動",
            "url": top.get("url", ""),
        }
    else:
        intel["updateAlert"]["active"] = False

    intel["lastSyncAt"] = now_str
    intel["lastMode"] = mode
    intel["lastNewCount"] = new_count
    intel["items"] = merged

    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Sync docs/index.html if build_pages.py exists
    build_script = BASE_DIR / "build_pages.py"
    if build_script.exists():
        import importlib.util

        spec = importlib.util.spec_from_file_location("build_pages", build_script)
        if spec and spec.loader:
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            mod.build_all()

    summary = {
        "syncedAt": now_str,
        "mode": mode,
        "fetchedTotal": len(fetched),
        "newItems": new_count,
        "totalStored": len(merged),
        "updateAlertActive": intel["updateAlert"]["active"],
        "updateHeadline": intel["updateAlert"]["headline"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # Write GitHub Actions step summary if available
    gh_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if gh_summary:
        lines = [
            f"## CLE 戰情情報自動排程報告 ({now_str})",
            f"- 執行模式：`{mode}`",
            f"- 本次抓取：{len(fetched)} 筆｜新增：{new_count} 筆｜保留總計：{len(merged)} 筆",
            f"- 更新警報：{'🚨 ' if intel['updateAlert']['active'] else '✅ '}{intel['updateAlert']['headline']}",
            "",
            "### 最新 8 筆情報",
        ]
        for it in merged[:8]:
            tags_s = " / ".join(it.get("tags", []))
            lines.append(f"- `{it['date']}` **[{it['region']}]** [{it['title']}]({it['url']}) — `{tags_s}`")
        Path(gh_summary).write_text("\n".join(lines) + "\n", encoding="utf-8")

    return summary


if __name__ == "__main__":
    mode_arg = sys.argv[1] if len(sys.argv) > 1 else "routine"
    dry_arg = "--dry-run" in sys.argv
    run_fetch(mode=mode_arg, dry_run=dry_arg)
