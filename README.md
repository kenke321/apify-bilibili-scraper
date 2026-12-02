# Bilibili Video, Comments & Danmaku Scraper

[![Run on Apify](https://img.shields.io/badge/Run%20on-Apify%20Cloud-00A1D6?style=for-the-badge)](https://apify.com/extensive_rubble/apify-bilibili-scraper)

Extract **Bilibili** video metadata, engagement metrics (`views`, `likes`, `coins`, `favorites`, `shares`), **top comments**, and **timestamped danmaku (bullet comments)** by keyword, video URL/BV ID, or trending feed — **no Bilibili login or cookies required**.

## Key Business Use Cases

- **China Market & Gen-Z Trend Intelligence**: Track viral Chinese tech, AI, gaming, anime, and e-commerce topics on Bilibili at scale.
- **Audience Sentiment & Danmaku Analytics**: Extract both top comments and timestamped on-screen bullet comments (`danmaku`) to measure real-time viewer reactions.
- **AI Training & RAG Pipelines**: Pure lightweight HTTP extraction (no slow headless browser), outputting structured JSON plus clean `markdown` per video ready for LLMs, n8n, Make, or MCP agents.

## How to Scrape Bilibili Videos & Danmaku

1. Enter Chinese or English keywords in **Search Keywords** (e.g., `["AI Agent", "大模型"]`), OR paste direct URLs / `BV...` IDs in **Video URLs or BV IDs**.
2. Toggle **Include Top Comments** and **Include Danmaku** as needed.
3. Click **Start** and export to JSON, CSV, Excel, or Google Sheets.

## Sample Output (JSON)

```json
{
  "bvid": "BV1xwVr6FEh4",
  "aid": 116680671890321,
  "title": "2026 AI Agent Full Tutorial",
  "description": "Complete guide to building AI agents...",
  "url": "https://www.bilibili.com/video/BV1xwVr6FEh4",
  "category": "科技",
  "durationSec": 1820,
  "pubDateIso": "2026-11-20T10:00:00+00:00",
  "authorName": "TechCreator",
  "views": 185400,
  "likes": 12400,
  "coins": 5300,
  "favorites": 8900,
  "replies": 642,
  "comments": [
    { "author": "UserA", "content": "Very clear walkthrough!", "likes": 128 }
  ],
  "danmaku": [
    { "timeSec": 12.4, "text": "高能预警" }
  ],
  "markdown": "# 2026 AI Agent Full Tutorial\n- **BV ID:** `BV1xwVr6FEh4` ..."
}
```

## API Usage (Python)

```python
from apify_client import ApifyClient

client = ApifyClient("YOUR_APIFY_TOKEN")
run = client.actor("extensive_rubble/apify-bilibili-scraper").call(run_input={
    "searchKeywords": ["AI Agent"],
    "maxItems": 20,
    "includeComments": True,
    "includeDanmaku": True,
})
for item in client.dataset(run["defaultDatasetId"]).iterate_items():
    print(item["bvid"], item["title"], item["views"])
```

## Pricing

Transparent **Pay-Per-Event** pricing at **$3.00 per 1,000 Bilibili videos** (`$0.003 / video`), with zero proxy overhead.

## FAQ

**Do I need a Bilibili account or Chinese proxy?**
No. This Actor accesses Bilibili's public video, search, comment, and danmaku endpoints directly without cookies or login.

**Can I scrape Bilibili trending videos without keywords?**
Yes. Leave `searchKeywords` and `videoUrlsOrBvids` empty with `fetchTrendingIfEmpty: true` to automatically scrape Bilibili's Popular/Trending feed.
