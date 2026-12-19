# Affiliate Radar

Cross-platform affiliate product research & intelligence tool (Shopee & TikTok Shop).
**Version 1.0.0 — Phases 1–6 Complete.**
Real, demo, CSV, and official API data are strictly separated and transparently sourced.

## Stack
- Backend: Python 3.11, FastAPI, SQLAlchemy 2, PyMySQL, Alembic
- Database: MySQL 8.0 via Laragon (`affiliate_radar`, utf8mb4)
- Frontend: React + Vite, React Router, Lucide, Recharts

## First-time setup (Windows CMD)

```cmd
cd C:\Projects\affiliate-radar
python -m venv .venv
.venv\Scripts\activate
pip install -r backend\requirements-dev.txt

copy backend\.env.example backend\.env
:: edit backend\.env with the real DB user/password

cd backend
alembic upgrade head

cd ..\frontend
npm install
```

## Run

1. Laragon → **Start All** (MySQL must be running).
2. Backend (terminal 1):
   ```cmd
   cd C:\Projects\affiliate-radar
   .venv\Scripts\activate
   cd backend
   uvicorn app.main:app --reload
   ```
3. Frontend (terminal 2):
   ```cmd
   cd C:\Projects\affiliate-radar\frontend
   npm run dev
   ```

## URLs
- Dashboard: http://localhost:5173
- Products: http://localhost:5173/products
- Swagger docs: http://127.0.0.1:8000/docs

## Product & Snapshot API

| Method | Endpoint | Notes |
|---|---|---|
| GET | `/api/dashboard/summary` | real vs demo counts, total snapshots |
| GET | `/api/products` | `page`, `page_size` (≤100), `search`, `platform_id`, `category`, `min_price`, `max_price`, `min_commission`, `min_rating`, `min_sold`, `demo_filter`, `sort_by`, `sort_order` |
| POST | `/api/products` | 201 Created (also records initial snapshot if metrics present) |
| GET | `/api/products/categories` | distinct categories for filters (case-insensitive canonical) |
| GET | `/api/products/import-template` | download products CSV import template |
| POST | `/api/products/import-csv` | upload UTF-8 products CSV (`?dry_run=true` for preview) |
| POST | `/api/products/upload-image` | upload product image (JPG/PNG/WebP/GIF, ≤3 MB) |
| GET | `/api/products/{id}` | 404 if missing |
| PATCH | `/api/products/{id}` | partial update; auto-records snapshot when metrics change |
| DELETE | `/api/products/{id}` | 204 No Content (cascades snapshots & removes unused uploaded image) |
| GET | `/api/products/{id}/snapshots` | chronological snapshots + factual delta summary |
| POST | `/api/products/{id}/snapshots` | record timestamped observation (syncs product if newest) |
| DELETE | `/api/products/{id}/snapshots/{sid}` | delete one snapshot |
| GET | `/api/products/snapshots/import-template` | download historical snapshots CSV template |
| POST | `/api/products/snapshots/import-csv` | bulk import historical snapshots CSV (`?dry_run=true` preview) |
| GET/PUT | `/api/analytics/weights` | read / update configurable scoring weights (must sum to 100%) |
| POST | `/api/analytics/recalculate` | recalculate explainable scores & trend statuses |
| GET | `/api/analytics/opportunities`, `/api/analytics/trending` | ranked opportunities & trend radar |
| POST | `/api/analytics/revenue-estimate` | `Clicks × CVR × AOV × Commission` projection + scenarios |
| GET/POST | `/api/integrations/status`, `/api/integrations/{key}/sync`, `/api/integrations/logs` | official Shopee/TikTok API connectors & sync freshness logs |
| GET/POST/PATCH | `/api/cross-platform/matches`, `/api/cross-platform/scan` | Shopee ↔ TikTok Shop matching with manual review |
| GET/POST/PATCH/DELETE | `/api/watchlist`, `/api/alerts`, `/api/alerts/check` | target monitoring & change alerts |
| GET/POST/DELETE | `/api/performance`, `/api/performance/import-csv` | actual clicks, orders, CVR, EPC, & commission tracking |
| GET | `/api/products/{id}/content-angles` | data-grounded affiliate content angle suggestions |

List response: `{ items, total, page, page_size, total_pages }`.
`sort_by` ∈ `product_name, current_price, discount_rate, commission_rate, rating, total_sold, created_at, updated_at`.
Money / percentages are returned as decimal strings (e.g. `"149000.00"`).

## Database migrations (Alembic)

```cmd
cd backend
alembic upgrade head                       :: apply migrations
alembic current                            :: show current revision
alembic revision --autogenerate -m "msg"   :: after changing models — review the file before upgrading!
```

## Tests

Tests use a **separate** database `affiliate_radar_test` (created once in
Laragon, same user). The dev database is never touched.

```cmd
cd backend
..\.venv\Scripts\python -m pytest
```

## Config
`backend/.env` (git-ignored) holds `DATABASE_URL`. Frontend can override the
API URL with `frontend/.env` → `VITE_API_BASE_URL` (see `.env.example`).
