# Bilibili Video, Comments & Danmaku Scraper

Extract Bilibili video metadata, engagement metrics (views, likes, coins, favorites, shares), **top comments**, and **timestamped danmaku (bullet comments)** by keyword, video URL/BV ID, or trending feed — with clean **AI/RAG-ready JSON & Markdown output**.

## Why use this Bilibili Scraper?

- **China Market & Trend Research**: Monitor viral Chinese tech, gaming, anime, and e-commerce topics on Bilibili without needing a Bilibili account or cookies.
- **Audience Sentiment & Danmaku Analysis**: Capture both top comments and timestamped on-screen danmaku reactions for product feedback and content research.
- **AI & RAG Ready**: Pure lightweight HTTP architecture (no slow headless browser), returning structured JSON plus a clean `markdown` summary per video ready for LLMs, n8n, Make, or MCP AI agents.

## Sample Output (JSON)

```json
{
  "bvid": "BV1xx411c7mD",
  "aid": 2,
  "title": "Example Bilibili Video Title",
  "description": "Video description text...",
  "url": "https://www.bilibili.com/video/BV1xx411c7mD",
  "category": "科技",
  "durationSec": 612,
  "pubDateIso": "2026-12-01T08:00:00+00:00",
  "authorName": "TechCreator",
  "views": 185400,
  "likes": 12400,
  "coins": 5300,
  "favorites": 8900,
  "replies": 642,
  "comments": [
    { "author": "UserA", "content": "Great explanation!", "likes": 128 }
  ],
  "danmaku": [],
  "markdown": "# Example Bilibili Video Title\n- **BV ID:** `BV1xx411c7mD` ..."
}
```

## Pricing

Transparent **Pay-Per-Event** pricing — pay only for each Bilibili video extracted. Lightweight HTTP requests keep compute costs minimal.

## Input Parameters

| Field | Type | Description |
| :--- | :--- | :--- |
| `searchKeywords` | `string[]` | Keywords to search on Bilibili (Chinese or English). |
| `videoUrlsOrBvids` | `string[]` | Direct Bilibili URLs or `BV...` IDs to scrape. |
| `sortOrder` | `string` | `totalrank`, `click` (most viewed), `pubdate` (newest), `dm`, or `stow`. |
| `maxItems` | `integer` | Maximum unique videos to return (default `20`, up to `2,000`). |
| `includeComments` | `boolean` | Include top user comments per video (default `true`). |
| `includeDanmaku` | `boolean` | Include timestamped danmaku bullet comments (default `false`). |
