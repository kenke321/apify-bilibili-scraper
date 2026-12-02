from __future__ import annotations

import asyncio
import datetime as dt
import html
import re
import xml.etree.ElementTree as ET
import zlib
from typing import Any

import httpx
from apify import Actor

BILI_API = "https://api.bilibili.com"
BILI_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.bilibili.com/",
    "Origin": "https://www.bilibili.com",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

BV_PATTERN = re.compile(r"(BV[0-9A-Za-z]{10})")
HTML_TAG_RE = re.compile(r"<[^>]+>")


def strip_html(text: str) -> str:
    return html.unescape(HTML_TAG_RE.sub("", text or "")).strip()


def to_iso(ts: int | float | None) -> str:
    if not ts:
        return ""
    return dt.datetime.fromtimestamp(float(ts), tz=dt.timezone.utc).isoformat()


def extract_bvid(raw: str) -> str | None:
    m = BV_PATTERN.search(raw.strip())
    return m.group(1) if m else None


def build_markdown(item: dict[str, Any]) -> str:
    lines = [
        f"# {item['title']}",
        f"- **BV ID:** `{item['bvid']}` | **Creator:** {item['authorName']} | **Category:** {item['category']}",
        f"- **Stats:** {item['views']:,} views · {item['likes']:,} likes · {item['coins']:,} coins · "
        f"{item['favorites']:,} favorites · {item['replies']:,} comments",
        f"- **Published:** {item['pubDateIso']} | **URL:** {item['url']}",
    ]
    if item.get("description"):
        lines.append("")
        lines.append(item["description"])
    if item.get("comments"):
        lines.append("")
        lines.append("## Top Comments")
        for c in item["comments"]:
            lines.append(f"- **{c['author']}** ({c['likes']} likes): {c['content']}")
    if item.get("danmaku"):
        lines.append("")
        lines.append("## Sample Danmaku")
        for d in item["danmaku"][:15]:
            lines.append(f"- `[{d['timeSec']}s]` {d['text']}")
    return "\n".join(lines)


async def safe_charge(event_name: str, count: int) -> None:
    if count <= 0:
        return
    try:
        if hasattr(Actor, "charge"):
            await Actor.charge(event_name=event_name, count=count)
    except Exception as exc:
        Actor.log.debug(f"PPE charge skipped/local mode ({event_name} x{count}): {exc}")


async def init_bili_cookies(client: httpx.AsyncClient) -> None:
    """Warm up buvid3/buvid4 cookies from Bilibili homepage so search/view APIs succeed reliably."""
    try:
        await client.get("https://www.bilibili.com/", timeout=15.0)
    except Exception as exc:
        Actor.log.warning(f"Bilibili cookie warm-up warning: {exc}")


async def search_videos(
    client: httpx.AsyncClient,
    keyword: str,
    sort_order: str,
    max_items: int,
) -> list[str]:
    bvids: list[str] = []
    page = 1
    while len(bvids) < max_items and page <= 25:
        params = {
            "search_type": "video",
            "keyword": keyword,
            "order": sort_order,
            "page": page,
            "page_size": 20,
        }
        try:
            resp = await client.get(
                f"{BILI_API}/x/web-interface/search/type",
                params=params,
                timeout=15.0,
            )
            payload = resp.json()
        except Exception as exc:
            Actor.log.warning(f"Search page {page} for '{keyword}' failed: {exc}")
            break

        if payload.get("code") != 0:
            Actor.log.warning(f"Bilibili search code={payload.get('code')} msg={payload.get('message')}")
            break

        results = (payload.get("data") or {}).get("result") or []
        if not results:
            break
        for row in results:
            bv = row.get("bvid")
            if bv and bv not in bvids:
                bvids.append(bv)
                if len(bvids) >= max_items:
                    break
        page += 1
        await asyncio.sleep(0.35)
    return bvids[:max_items]


async def fetch_trending_bvids(client: httpx.AsyncClient, max_items: int) -> list[str]:
    bvids: list[str] = []
    page = 1
    while len(bvids) < max_items and page <= 10:
        try:
            resp = await client.get(
                f"{BILI_API}/x/web-interface/popular",
                params={"ps": 20, "pn": page},
                timeout=15.0,
            )
            payload = resp.json()
        except Exception as exc:
            Actor.log.warning(f"Trending page {page} failed: {exc}")
            break
        items = (payload.get("data") or {}).get("list") or []
        if not items:
            break
        for row in items:
            bv = row.get("bvid")
            if bv and bv not in bvids:
                bvids.append(bv)
                if len(bvids) >= max_items:
                    break
        page += 1
        await asyncio.sleep(0.25)
    return bvids[:max_items]


async def fetch_video_detail(client: httpx.AsyncClient, bvid: str) -> dict[str, Any] | None:
    try:
        resp = await client.get(
            f"{BILI_API}/x/web-interface/view",
            params={"bvid": bvid},
            timeout=15.0,
        )
        payload = resp.json()
        if payload.get("code") == 0 and isinstance(payload.get("data"), dict):
            return payload["data"]
    except Exception as exc:
        Actor.log.warning(f"Video detail failed for {bvid}: {exc}")
    return None


async def fetch_comments(
    client: httpx.AsyncClient,
    aid: int,
    max_comments: int,
) -> list[dict[str, Any]]:
    comments: list[dict[str, Any]] = []
    page = 1
    while len(comments) < max_comments and page <= 5:
        try:
            resp = await client.get(
                f"{BILI_API}/x/v2/reply",
                params={"type": 1, "oid": aid, "sort": 2, "pn": page, "ps": min(20, max_comments)},
                timeout=15.0,
            )
            payload = resp.json()
        except Exception:
            break
        if payload.get("code") != 0:
            break
        replies = (payload.get("data") or {}).get("replies") or []
        if not replies:
            break
        for r in replies:
            member = r.get("member") or {}
            content = (r.get("content") or {}).get("message") or ""
            comments.append(
                {
                    "rpid": r.get("rpid"),
                    "author": str(member.get("uname") or ""),
                    "authorMid": member.get("mid"),
                    "content": content.strip(),
                    "likes": int(r.get("like") or 0),
                    "replyCount": int(r.get("rcount") or 0),
                    "createdIso": to_iso(r.get("ctime")),
                }
            )
            if len(comments) >= max_comments:
                break
        page += 1
        await asyncio.sleep(0.25)
    return comments


async def fetch_danmaku(
    client: httpx.AsyncClient,
    cid: int,
    max_danmaku: int,
) -> list[dict[str, Any]]:
    if not cid:
        return []
    try:
        resp = await client.get(f"https://comment.bilibili.com/{cid}.xml", timeout=15.0)
        raw = resp.content
        try:
            xml_bytes = zlib.decompress(raw, -zlib.MAX_WBITS)
        except zlib.error:
            xml_bytes = raw
        root = ET.fromstring(xml_bytes.decode("utf-8", errors="replace"))
        items: list[dict[str, Any]] = []
        for elem in root.findall("d"):
            text = (elem.text or "").strip()
            if not text:
                continue
            p_attr = (elem.attrib.get("p") or "").split(",")
            time_sec = round(float(p_attr[0]), 2) if p_attr and p_attr[0] else 0.0
            items.append({"timeSec": time_sec, "text": text})
            if len(items) >= max_danmaku:
                break
        return items
    except Exception:
        return []


def normalize_video(
    raw: dict[str, Any],
    matched_source: str,
    comments: list[dict[str, Any]],
    danmaku: list[dict[str, Any]],
) -> dict[str, Any]:
    bvid = str(raw.get("bvid") or "")
    owner = raw.get("owner") or {}
    stat = raw.get("stat") or {}
    item: dict[str, Any] = {
        "bvid": bvid,
        "aid": int(raw.get("aid") or 0),
        "cid": int(raw.get("cid") or 0),
        "title": strip_html(str(raw.get("title") or "")),
        "description": strip_html(str(raw.get("desc") or "")),
        "url": f"https://www.bilibili.com/video/{bvid}",
        "coverUrl": str(raw.get("pic") or ""),
        "category": str(raw.get("tname") or ""),
        "durationSec": int(raw.get("duration") or 0),
        "pubDateUtc": int(raw.get("pubdate") or 0),
        "pubDateIso": to_iso(raw.get("pubdate")),
        "authorMid": int(owner.get("mid") or 0),
        "authorName": str(owner.get("name") or ""),
        "authorFace": str(owner.get("face") or ""),
        "views": int(stat.get("view") or 0),
        "danmakuCount": int(stat.get("danmaku") or 0),
        "replies": int(stat.get("reply") or 0),
        "favorites": int(stat.get("favorite") or 0),
        "coins": int(stat.get("coin") or 0),
        "shares": int(stat.get("share") or 0),
        "likes": int(stat.get("like") or 0),
        "matchedSource": matched_source,
        "comments": comments,
        "danmaku": danmaku,
    }
    item["markdown"] = build_markdown(item)
    return item


async def main() -> None:
    async with Actor:
        actor_input = await Actor.get_input() or {}

        keywords = [
            str(k).strip() for k in (actor_input.get("searchKeywords") or []) if str(k).strip()
        ]
        direct_inputs = [
            str(u).strip() for u in (actor_input.get("videoUrlsOrBvids") or []) if str(u).strip()
        ]
        sort_order = str(actor_input.get("sortOrder") or "totalrank")
        max_items = max(1, min(2000, int(actor_input.get("maxItems") or 20)))
        include_comments = bool(actor_input.get("includeComments", True))
        max_comments = max(1, min(100, int(actor_input.get("maxCommentsPerVideo") or 10)))
        include_danmaku = bool(actor_input.get("includeDanmaku", False))
        max_danmaku = max(1, min(500, int(actor_input.get("maxDanmakuPerVideo") or 30)))
        fetch_trending = bool(actor_input.get("fetchTrendingIfEmpty", True))

        async with httpx.AsyncClient(headers=BILI_HEADERS, follow_redirects=True) as client:
            await init_bili_cookies(client)

            targets: list[tuple[str, str]] = []  # (bvid, source_label)
            seen_bvids: set[str] = set()

            for raw_u in direct_inputs:
                bv = extract_bvid(raw_u)
                if bv and bv not in seen_bvids:
                    seen_bvids.add(bv)
                    targets.append((bv, f"direct:{bv}"))

            if keywords and len(targets) < max_items:
                per_kw = max(5, (max_items - len(targets)) // len(keywords) + 5)
                for kw in keywords:
                    if len(targets) >= max_items:
                        break
                    Actor.log.info(f"Searching Bilibili for keyword: {kw}")
                    found = await search_videos(client, kw, sort_order, per_kw)
                    for bv in found:
                        if bv not in seen_bvids:
                            seen_bvids.add(bv)
                            targets.append((bv, f"search:{kw}"))
                            if len(targets) >= max_items:
                                break

            if not targets and fetch_trending:
                Actor.log.info("No keywords/URLs matched; fetching Bilibili Popular/Trending feed.")
                found = await fetch_trending_bvids(client, max_items)
                for bv in found:
                    if bv not in seen_bvids:
                        seen_bvids.add(bv)
                        targets.append((bv, "trending"))

            targets = targets[:max_items]
            Actor.log.info(f"Extracting full details for {len(targets)} Bilibili videos...")

            batch: list[dict[str, Any]] = []
            total_pushed = 0

            for bvid, src_label in targets:
                detail = await fetch_video_detail(client, bvid)
                if not detail:
                    continue
                aid = int(detail.get("aid") or 0)
                cid = int(detail.get("cid") or 0)

                comments = (
                    await fetch_comments(client, aid, max_comments)
                    if include_comments and aid
                    else []
                )
                danmaku = (
                    await fetch_danmaku(client, cid, max_danmaku)
                    if include_danmaku and cid
                    else []
                )

                item = normalize_video(detail, src_label, comments, danmaku)
                batch.append(item)

                if len(batch) >= 10:
                    await Actor.push_data(batch)
                    await safe_charge("result", len(batch))
                    total_pushed += len(batch)
                    Actor.log.info(f"Pushed {total_pushed}/{len(targets)} videos")
                    batch = []
                await asyncio.sleep(0.2)

            if batch:
                await Actor.push_data(batch)
                await safe_charge("result", len(batch))
                total_pushed += len(batch)

            Actor.log.info(f"Done! Total Bilibili videos extracted: {total_pushed}")
