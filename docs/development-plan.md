# Affiliate Radar — Master Blueprint & Development Plan

> **Proyek:** Affiliate Radar (Cross-Platform Affiliate Intelligence Platform)  
> **Target Marketplace:** Shopee & TikTok Shop  
> **Metode:** Semi-otomatis bertahap (manual/CSV → analitik → integrasi API resmi → otomasi)  
> **Lingkungan Lokal:** Windows + Laragon (MySQL 8.0) + Python FastAPI + React Vite  
> **Versi saat ini:** `1.0.0` (Phase 1 – Phase 6 selesai!)

---

## 1. Visi Produk

Affiliate Radar bukan sekadar scraper produk, melainkan sistem riset & analitik produk afiliasi lintas platform (Shopee + TikTok Shop) untuk membantu affiliate marketer menemukan:

- Produk yang sedang mengalami **kenaikan penjualan** (bukan sekadar total penjualan lama yang stagnan).
- Produk dengan **potensi komisi tinggi** dan estimasi pendapatan realistis.
- Produk yang **mulai naik (emerging/trending)** namun belum terlalu padat persaingannya.
- Perbandingan **produk yang sama di Shopee vs TikTok Shop** (harga, komisi, momentum).
- Rekomendasi produk, watchlist, alert perubahan tren, dan laporan performa affiliate.

### Aturan Data & Integritas (Wajib di Semua Phase)
1. **Total terjual tinggi ≠ sedang trending.** Analisis tren wajib memakai observasi berkala bertanda waktu (*timestamped snapshots*).
2. **Jangan mengarang metrik.** Jangan memalsukan angka penjualan, komisi, konversi, atau skor. Nilai kosong disimpan sebagai `NULL` dan ditampilkan `—`, bukan `0`.
3. **Pisahkan asal data dengan jelas:** data demo/sample, input manual, import CSV, data API resmi, dan estimasi/proyeksi harus selalu dibedakan.
4. **Catat provenance:** setiap data eksternal/snapshot menyimpan sumber (`source`) dan waktu pengambilan (`captured_at`).
5. **Komisi tidak universal:** rate komisi dapat berubah menurut campaign, kategori, seller, akun, dan waktu.
6. **Skor wajib explainable:** skor peluang (0–100) harus menampilkan rincian nilai per komponen faktor dan bobotnya.
7. **Cross-platform matching tidak boleh asal yakin:** sediakan skor kemiripan/status ragu dan review manual.
8. **Kepatuhan platform:** hanya pakai API resmi/izin sah (Shopee Affiliate Open API, TikTok Shop Open Collaboration API) atau sumber data yang diizinkan. ProxyPin hanya untuk debugging/riset format data yang sah — bukan untuk melewati autentikasi, cookie sesi, certificate pinning, atau proteksi anti-bot.
9. **Keamanan kredensial:** semua secret disimpan di `.env` (di-ignore Git), jangan pernah simpan cookie sesi atau token pribadi ke tabel produk.

---

## 2. Arsitektur Sistem & Penyesuaian Stack Lokal

```text
DATA SOURCES
  Shopee (Affiliate Open API / Manual / CSV)
  TikTok Shop (Open Collaboration API / Manual / CSV)
          │
          ▼
DATA COLLECTION (Phase 5–6)
  backend/app/connectors/  — Official API clients, rate limit, retry, sync logs
          │
          ▼
PROCESSING & STORAGE (Phase 1–3)
  backend/app/services/    — Cleaning, normalization, deduplication, snapshots
  MySQL 8.0 (Laragon)      — Database `affiliate_radar` (utf8mb4) + Alembic migrations
          │
          ▼
INTELLIGENCE ENGINE (Phase 4 & 6)
  backend/app/analyzers/   — Product Scoring, Trend Detection, Revenue Estimator,
                             Competition Analyzer, Cross-platform Matching
          │
          ▼
WEB DASHBOARD (Phase 1–6)
  frontend/ (React + Vite + Lucide + Recharts)
  Overview · Product Discovery · Trending Radar · Hot Opportunities ·
  Cross-platform · Commission Analyzer · Watchlist · Alerts · Settings
```

### Catatan Adaptasi Stack
Blueprint konsep awal menyebut PostgreSQL, Redis, Celery, dan Docker. Untuk pengembangan lokal di Windows + Laragon:
- **Database utama:** **MySQL 8.0.30** bawaan Laragon (`affiliate_radar`, `utf8mb4_unicode_ci`, tes terpisah di `affiliate_radar_test`). Semua tabel blueprint kompatibel penuh dengan MySQL (`BIGINT AUTO_INCREMENT`, `DECIMAL`). Migrasi ke PostgreSQL di produksi tetap mudah karena seluruh query memakai SQLAlchemy 2.x + Alembic.
- **Redis, Celery, Docker:** ditunda sampai Phase 5–6 ketika sinkronisasi jadwal otomatis benar-benar dibutuhkan.

---

## 3. Desain Database Bertahap (MySQL 8.0 + Alembic)

### Sudah ada (Phase 1–2, revisi `0001`–`0003`)
- **`platforms`** — `id`, `name` (`Shopee`, `TikTok Shop`)
- **`products`** — `id`, `platform_id`, `external_id`, `product_name`, `brand`, `category`, `description`, `product_url`, `product_url_hash` (UNIQUE SHA-256 URL ternormalisasi), `image_url`, `current_price`, `commission_rate`, `rating`, `total_sold`, `created_at`, `updated_at`

### Direncanakan (Phase 3–6)
- **Phase 3 — `product_snapshots`**
  - `id`, `product_id` (FK `products.id` ON DELETE CASCADE), `price` (`DECIMAL(15,2)`), `original_price` (`DECIMAL(15,2)`), `discount_rate` (`DECIMAL(5,2)`), `total_sold` (`BIGINT`), `commission_rate` (`DECIMAL(8,4)`), `rating` (`DECIMAL(4,2)`), `review_count` (`BIGINT`), `source` (`VARCHAR(50)` — `manual`, `csv_import`, `demo`, `shopee_api`, `tiktok_api`), `notes` (`TEXT`), `captured_at` (`DATETIME`)
  - Tambahan kolom di `products`: `data_source` (`VARCHAR(50)`), `is_demo` (`BOOLEAN`), `discount_rate` (`DECIMAL(5,2)`).
- **Phase 4 — `product_scores` & `scoring_weights`**
  - `product_scores`: `id`, `product_id`, `sales_velocity_score`, `demand_score`, `commission_score`, `trend_score`, `competition_score`, `quality_score`, `total_score` (0–100), `trend_status` (`emerging`, `trending`, `stable`, `saturated`, `declining`, `insufficient_data`), `daily_sales_delta`, `breakdown_json`, `calculated_at`
  - Bobot default (total 100%, dapat dikonfigurasi):
    - Sales velocity: **25%**
    - Demand / popularitas: **20%**
    - Komisi affiliate: **20%**
    - Trend growth: **15%**
    - Competition score *(terbalik: makin ramai saingan, makin rendah skor)*: **10%**
    - Rating & kualitas produk: **10%**
  - **Modul E (Commission & Revenue Analyzer):** kalkulator proyeksi `Revenue = Clicks × CVR × AOV × Commission` (selalu diberi label **proyeksi/estimasi**).
- **Phase 5 — `api_sync_logs` & konfigurasi konektor**
  - Menyimpan status sinkronisasi, jumlah item diambil/diperbarui, error log, dan *freshness timestamp*. Kredensial API tetap hanya di `.env`.
- **Phase 6 — `product_matches`, `watchlists`, `alerts`, `affiliate_performance`**
  - `product_matches`: pasangan produk lintas platform (`product_a_id`, `product_b_id`, `similarity_score`, `status`: `suggested` / `confirmed` / `rejected`, `match_reason`).
  - `watchlists`: daftar produk pantauan + catatan/target harga atau komisi.
  - `alerts`: notifikasi perubahan harga, kenaikan komisi, lonjakan tren.
  - `affiliate_performance`: `id`, `platform_id`, `product_id`, `clicks`, `orders`, `commission`, `report_date`, `source` (import laporan aktual affiliate).

---

## 4. Peta Tahapan Implementasi

### Phase 1 — Local Application Foundation ✅ SELESAI (v0.1.0)
- [x] Verifikasi Laragon MySQL 8.0, Python `.venv`, Node.js
- [x] Database `affiliate_radar` + user khusus `affiliate_app` + `.env` (di-ignore Git)
- [x] FastAPI + SQLAlchemy 2 + PyMySQL + seed `Shopee` & `TikTok Shop`
- [x] `/api/health`, `/api/platforms`, Swagger `/docs`
- [x] Dashboard React + Vite menampilkan status live backend

### Phase 2 — Product Data Management / Modul A ✅ SELESAI (v0.2.0)
- [x] Alembic migrations (`0001_baseline`, `0002_phase2_products`, `0003_product_url_hash`)
- [x] Product CRUD API (`GET`, `POST`, `GET/{id}`, `PATCH/{id}`, `DELETE/{id}`, `GET/categories`)
- [x] Validasi Pydantic v2, Decimal presisi, `NULL` untuk data tak diketahui
- [x] Live search (debounced), filter marketplace & kategori, sorting whitelist, pagination
- [x] Penyeragaman kategori otomatis & pencegahan URL produk duplikat (termasuk parameter tracking)
- [x] Import CSV dengan preview (`dry_run`), template download, dukungan koma & titik koma Excel ID
- [x] Upload gambar lokal + preview + pembersihan file otomatis + ilustrasi demo lokal
- [x] Halaman Products, Product Detail, modal Add/Edit/Delete/Import responsive desktop & mobile
- [x] 49 tes otomatis pytest di `affiliate_radar_test` + verifikasi browser

**Kelengkapan Modul A (selesai di v0.3.0):**
- [x] Filter lanjutan: rentang harga (`min_price`–`max_price`), `min_commission`, `min_rating`, `min_sold`, filter `all/real/demo`
- [x] Kolom `discount_rate` & kolom `total_sold` di tabel Products
- [x] Penanda eksplisit `data_source` / `is_demo` agar data demo, manual, dan CSV terpisah rapi di database

### Phase 3 — Historical Data (`product_snapshots`) ✅ SELESAI (v0.3.0)
- [x] Migrasi Alembic `0004_phase3_snapshots`: tabel `product_snapshots` + kolom `data_source`, `is_demo`, `discount_rate` di `products`
- [x] API snapshot: `GET /api/products/{id}/snapshots`, `POST /api/products/{id}/snapshots`, `DELETE /api/products/{id}/snapshots/{snapshot_id}`, dan import snapshot massal lewat CSV (`dry_run` preview + template)
- [x] Otomatis buat snapshot awal saat produk baru ditambahkan & rekam snapshot baru saat metrik produk diperbarui
- [x] Pasang **Recharts** di frontend: grafik riwayat harga, total terjual, komisi, dan rating di halaman Product Detail + form tambah snapshot + indikator *data freshness*

### Phase 4 — Analytics, Scoring, Trend & Revenue Analyzer (Modul B, C, E) ✅ SELESAI (v0.4.0)
- [x] Migrasi Alembic `0005_phase4_analytics`: tabel `product_scores` & `scoring_weights`
- [x] `analyzers/trend_detector.py`: hitung *sales velocity* (delta harian dari snapshot), pertumbuhan tren, dan klasifikasi status (`Emerging`, `Trending`, `Stable`, `Saturated`, `Declining`, `Insufficient Data`)
- [x] `analyzers/scoring_engine.py`: skor 0–100 berbobot yang bisa diatur, skor kompetisi terbalik, *data completeness*, & rincian transparan per indikator
- [x] `analyzers/revenue_estimator.py`: kalkulator `Clicks × CVR × AOV × Commission` (jelas berlabel proyeksi) + 3 skenario
- [x] Halaman **Trending Radar**, **Hot Opportunities**, **Commission Analyzer**, dan ringkasan angka asli di **Dashboard**

### Phase 5 — Authorized Marketplace Integrations ✅ SELESAI (v0.5.0)
- [x] Panduan akses resmi di [docs/marketplace-api-guide.md](marketplace-api-guide.md) (Shopee Affiliate Open API & TikTok Shop Open Collaboration API)
- [x] Konektor modular di `backend/app/connectors/` (`shopee_affiliate.py`, `tiktok_shop_affiliate.py`) dengan official SHA256/HMAC signing, rate limiter, retry backoff, `api_sync_logs` (migrasi `0006_phase5_connectors`), dan pemisahan tegas data demo vs data API
- [x] Halaman **Settings** untuk status konektor, *dry-run sync*, & riwayat sinkronisasi (kredensial tetap hanya di `.env`)

### Phase 6 — Cross-platform Matching, Watchlist, Alerts & Performance (Modul D) ✅ SELESAI (v1.0.0)
- [x] Migrasi Alembic `0007_phase6_intelligence`: tabel `product_matches`, `watchlists`, `alerts`, `affiliate_performance`
- [x] `analyzers/cross_platform_matcher.py`: normalisasi nama/brand + fuzzy matching Shopee ↔ TikTok Shop + alur konfirmasi/tolak manual
- [x] Halaman **Cross Platform** (perbandingan harga, komisi, rating, terjual Shopee vs TikTok Shop + manual match)
- [x] **Watchlist** & **Alerts** (notifikasi target harga/komisi, penurunan harga ≥5%, kenaikan komisi, lonjakan tren)
- [x] Tabel & halaman **Affiliate Performance** (KPI CVR/EPC aktual, grafik Recharts, import laporan CSV + template)
- [x] `analyzers/content_advisor.py` (rekomendasi sudut konten berbasis data nyata di halaman Product Detail) & scheduler periodik opsional (`ENABLE_SCHEDULER`)
