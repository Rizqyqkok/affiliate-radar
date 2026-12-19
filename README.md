# Affiliate Radar

Cross-platform affiliate product research tool (Shopee & TikTok Shop).
**Version 0.2.0 — Phase 2 (Product Data Management).**
No live marketplace data yet: every product is entered manually.

## Stack
- Backend: Python 3.11, FastAPI, SQLAlchemy 2, PyMySQL, Alembic
- Database: MySQL 8.0 via Laragon (`affiliate_radar`, utf8mb4)
- Frontend: React + Vite, React Router, lucide-react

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

## Product API

| Method | Endpoint | Notes |
|---|---|---|
| GET | `/api/products` | `page`, `page_size` (≤100), `search`, `platform_id`, `category`, `sort_by`, `sort_order` |
| POST | `/api/products` | 201 Created |
| GET | `/api/products/categories` | distinct categories for filters (case-insensitive canonical) |
| GET | `/api/products/import-template` | download CSV import template |
| POST | `/api/products/import-csv` | upload UTF-8 CSV (`?dry_run=true` for preview) |
| POST | `/api/products/upload-image` | upload product image (JPG/PNG/WebP/GIF, ≤3 MB) |
| GET | `/api/products/{id}` | 404 if missing |
| PATCH | `/api/products/{id}` | partial update: only sent fields change; `null` clears an optional field |
| DELETE | `/api/products/{id}` | 204 No Content |

List response: `{ items, total, page, page_size, total_pages }`.
`sort_by` ∈ `product_name, current_price, commission_rate, rating, total_sold, created_at, updated_at`.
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
