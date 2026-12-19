# Database Setup — Affiliate Radar

Affiliate Radar menggunakan **MySQL 8.0** bawaan **Laragon** di Windows dengan karakter set `utf8mb4` (`utf8mb4_unicode_ci`).

## Database yang digunakan

| Database | Fungsi |
|---|---|
| `affiliate_radar` | Database pengembangan lokal (data aplikasi sehari-hari) |
| `affiliate_radar_test` | Database terpisah khusus `pytest` (di-reset otomatis setiap sesi tes, tidak menyentuh data dev) |

Keduanya memakai user aplikasi khusus `affiliate_app` (bukan `root`). Kredensial disimpan hanya di `backend/.env` yang di-ignore Git.

## Membuat database dari awal (HeidiSQL / MySQL CLI)

```sql
CREATE DATABASE IF NOT EXISTS affiliate_radar
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS affiliate_radar_test
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'affiliate_app'@'localhost' IDENTIFIED BY 'GANTI_PASSWORD_ANDA';
CREATE USER IF NOT EXISTS 'affiliate_app'@'127.0.0.1' IDENTIFIED BY 'GANTI_PASSWORD_ANDA';

GRANT ALL PRIVILEGES ON affiliate_radar.* TO 'affiliate_app'@'localhost';
GRANT ALL PRIVILEGES ON affiliate_radar.* TO 'affiliate_app'@'127.0.0.1';
GRANT ALL PRIVILEGES ON affiliate_radar_test.* TO 'affiliate_app'@'localhost';
GRANT ALL PRIVILEGES ON affiliate_radar_test.* TO 'affiliate_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

## Migrasi skema (Alembic)

Semua perubahan tabel dikelola oleh Alembic di `backend/alembic/versions/` — jangan ubah struktur tabel secara manual tanpa migrasi.

```cmd
cd C:\Projects\affiliate-radar
.venv\Scripts\activate
cd backend

alembic upgrade head     :: terapkan semua migrasi terbaru
alembic current          :: lihat revisi aktif saat ini
alembic check            :: pastikan model Python cocok dengan database
```

### Riwayat revisi saat ini
1. `0001_baseline` — tabel awal `platforms` dan `products` (Phase 1)
2. `0002_phase2_products` — tambah `description`, `updated_at`, nullable `external_id` & `total_sold`, index `category` & `created_at`
3. `0003_product_url_hash` — tambah `product_url_hash` (UNIQUE) untuk mencegah link produk duplikat
4. `0004_phase3_snapshots` — tambah `discount_rate`, `data_source`, `is_demo` di `products` + tabel `product_snapshots` + backfill snapshot awal
5. `0005_phase4_analytics` — tabel `scoring_weights` & `product_scores`
6. `0006_phase5_connectors` — tabel `api_sync_logs`
7. `0007_phase6_intelligence` — tabel `product_matches`, `watchlists`, `alerts`, `affiliate_performance`
