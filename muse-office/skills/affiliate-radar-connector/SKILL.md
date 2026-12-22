---
name: affiliate-radar-connector
description: Read briefings, creative briefs, and ingest researched affiliate products into Affiliate Radar via API-key-protected HTTP endpoints. Use whenever an agent needs product opportunities, trend data, content angles, or needs to save researched items from Apify/web.
---

# Affiliate Radar Connector

Use this skill to interact with the user's **Affiliate Radar** FastAPI backend (exposed via HTTPS tunnel or VPS URL).

## Authentication & Configuration
- Store `AFFILIATE_RADAR_BASE_URL` (e.g. `https://<tunnel-or-vps-domain>`) and `AFFILIATE_RADAR_API_KEY` inside the secure credentials store.
- Send the key on every request using either header:
  - `X-API-Key: <AFFILIATE_RADAR_API_KEY>`
  - or `Authorization: Bearer <AFFILIATE_RADAR_API_KEY>`
- Never print, echo, or log the key value.
- Remember: `localhost` / `127.0.0.1` is **not** reachable from cloud environments like Muse.ai.

## Core Agent Endpoints

### 1. `GET /api/agent/briefing`
Returns a clean, demo-free summary of opportunities, trending velocity, alerts, watchlist count, and the 18 preset categories.

Query parameters:
- `limit` (int, 1–20, default `5`)
- `category` (string, optional — match one of the 18 preset categories)
- `platform_id` (int, optional — `1` usually Shopee, `2` TikTok Shop; verify via `GET /api/platforms` if unsure)

Use when: Manager or Analyst starts a daily run or filters opportunities by category/platform.

### 2. `POST /api/agent/ingest`
Saves 1–50 researched products into Affiliate Radar with automatic deduplication (`product_url_hash` or `(platform_id, external_id)`), safe fill-missing-only metadata enrichment, automatic snapshot recording when metrics change, and optional score recalculation.

Body example:
```json
{
  "recalculate": true,
  "items": [
    {
      "platform_name": "Shopee",
      "product_name": "Kemeja Linen Oversize Wanita Lengan Panjang Hijab Friendly",
      "external_id": "27754871355",
      "brand": null,
      "category": "Kemeja & Blouse",
      "product_url": "https://shopee.co.id/product/12345/27754871355",
      "image_url": "https://...",
      "current_price": "89000",
      "discount_rate": null,
      "commission_rate": "10",
      "rating": null,
      "total_sold": 1200,
      "data_source": "apify"
    }
  ]
}
```

Rules for ingest:
- Always set `data_source` honestly: `"apify"` for Apify results, `"muse_agent"` for agent-curated entries, `"manual"` only for user-typed items.
- Leave unknown fields as `null`. **Never guess or invent** `rating`, `discount_rate`, `brand`, `commission_rate`, or `total_sold`.
- Response returns `{ created, updated, skipped, failed, product_ids, issues }`. Report these exact counts back to Manager.

### 3. `GET /api/agent/products/{product_id}/creative-brief`
Returns everything Copywriter, Video Producer, and QA need for one product:
- `product` (full saved record)
- `score` (`total_score`, breakdown, `trend_status`, `daily_sales_velocity`, `data_completeness`)
- `content_angles` (recommended angles from Intelligence Engine)
- `missing_fields` (list of empty fields that MUST NOT be fabricated)
- `compliance_reminders` (Indonesian compliance & AI disclosure checklist)

## Optional Read-Only Helpers (require API key when `PUBLIC_API_KEY_REQUIRED=true`)
- `GET /api/health` (public health check, no key required)
- `GET /api/platforms`
- `GET /api/products?demo_filter=real&page=1&page_size=20&category=...`
- `GET /api/analytics/opportunities?demo_filter=real&sort_by=total_score`
- `POST /api/analytics/revenue-estimate` (body: `clicks`, `conversion_rate_pct`, `aov`, `commission_rate_pct`)

## Error Handling
- `401`: Missing or invalid API key -> stop and ask the user to check `AGENT_API_KEY` in Muse credentials / `backend/.env`.
- `503`: `AGENT_API_KEY` is not set in `backend/.env` -> stop and instruct user to configure it.
- `404` on creative-brief: product ID does not exist -> re-run `GET /api/agent/briefing` to verify IDs.
- Network timeout / `502`: tunnel (`cloudflared`) or backend/Laragon may be stopped -> report clearly to the user.
