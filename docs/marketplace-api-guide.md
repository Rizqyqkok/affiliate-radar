# Panduan Integrasi API Resmi Marketplace — Affiliate Radar

Affiliate Radar dirancang agar **hanya memakai API resmi / sumber data yang diizinkan**, bukan scraping tanpa izin atau mengambil cookie sesi pengguna.

---

## 1. Shopee Affiliate Open API

Shopee menyediakan **Affiliate Open API** (GraphQL endpoint `productOfferV2` & laporan konversi).

### Langkah aktivasi
1. Daftar / login ke **Shopee Affiliate Program** Indonesia dan ajukan akses **Affiliate Open API** melalui dashboard Affiliate.
2. Setelah disetujui, Anda akan menerima:
   - `AppId`
   - `Secret`
3. Tambahkan ke file **`backend/.env`** (jangan pernah commit file `.env` ke Git!):
   ```dotenv
   SHOPEE_AFFILIATE_APP_ID=isi_app_id_anda
   SHOPEE_AFFILIATE_SECRET=isi_secret_anda
   SHOPEE_AFFILIATE_API_URL=https://open-api.affiliate.shopee.co.id/graphql
   ```
4. Restart server FastAPI, lalu buka halaman **Settings** (`http://localhost:5173/settings`) — status Shopee akan berubah menjadi **Configured** dan tombol **Sync Now** siap dipakai.

### Spesifikasi resmi Shopee Affiliate Open API (terverifikasi)
- **Endpoint:** `POST https://open-api.affiliate.shopee.co.id/graphql` (`Content-Type: application/json`)
- **Auth header:** `Authorization: SHA256 Credential={AppId}, Timestamp={Timestamp}, Signature={SHA256(AppId+Timestamp+Payload+Secret)}` (jam komputer harus akurat ±10 menit)
- **Rate limit:** 8.000 request/jam
- **Pagination (`scrollId`):** max 500 data/halaman; `scrollId` berlaku 1 kali selama 30 detik (untuk query ulang tanpa `scrollId`, beri jeda >30 detik)
- **Conversion report:** rentang data tersedia 3 bulan terakhir (otomatis melewati order `CANCELLED` & item `FRAUD`)
- **Kode error resmi:** `10000` (System error), `10010` (Parsing error), `10020` (Auth/signature/expired error), `10030` (Rate limit), `10031` (Access deny), `10032` (Invalid affiliate ID), `10033` (Account frozen), `10034` (Blacklist), `10035` (Belum punya akses — artikel resmi pengajuan: `https://help.shopee.co.id/portal/article/123212?source=10`), `11000` (Business error), `11001` (Params error), `11002` (Bind account error)
- **Endpoint Affiliate Radar yang sudah siap pakai setelah AppID & Secret diisi:**
  - `POST /api/integrations/shopee/sync` (`productOfferV2`: keyword, limit ≤500, sortType 1–5, is_ams_offer, is_key_seller)
  - `POST /api/integrations/shopee/short-link` (`generateShortLink`: `origin_url`, `sub_ids` max 5)
  - `POST /api/integrations/shopee/sync-conversions` (`conversionReport`: `days` 1–90, auto `scrollId` pagination → tabel `affiliate_performance`)
- **GraphQL Explorer resmi (untuk tes query setelah disetujui):** `https://open-api.affiliate.shopee.co.id/explorer/v2`

---

## 2. TikTok Shop Affiliate Open API

TikTok Shop menyediakan **Affiliate Open Collaboration API** bagi partner / aplikasi yang terotorisasi.

### Langkah aktivasi
1. Daftar di **TikTok Shop Partner Center** (`https://partner.tiktokshop.com/`).
2. Buat aplikasi, ajukan scope yang relevan:
   - `affiliate.creator.open_collaboration.read`
   - `affiliate.creator.order.read`
3. Lakukan otorisasi OAuth untuk akun kreator Anda hingga mendapatkan `access_token`.
4. Tambahkan ke file **`backend/.env`**:
   ```dotenv
   TIKTOK_SHOP_APP_KEY=isi_app_key_anda
   TIKTOK_SHOP_APP_SECRET=isi_app_secret_anda
   TIKTOK_SHOP_ACCESS_TOKEN=isi_access_token_anda
   TIKTOK_SHOP_API_URL=https://open-api.tiktokglobalshop.com
   ```
5. Restart server FastAPI dan cek di halaman **Settings**.

---

## 3. Penggunaan ProxyPin yang Benar

ProxyPin boleh digunakan **hanya untuk riset & debugging yang sah**:
- Memeriksa struktur JSON request/response dari panggilan API resmi yang sudah Anda miliki izinnya.
- Memverifikasi header signature (`Authorization: SHA256 ...` / `x-tts-access-token`) saat integrasi mengalami error.

**Jangan gunakan ProxyPin untuk:**
- Menyadap cookie sesi atau token privat aplikasi mobile untuk scraping massal.
- Melewati autentikasi, certificate pinning, rate limit, atau proteksi anti-bot platform.

---

## 4. Sementara Belum Ada Kredensial API

Anda tetap bisa memakai seluruh fitur Affiliate Radar secara penuh dengan:
- Input produk & gambar manual
- Import **Products CSV** & **Historical Snapshots CSV**
- Import **Affiliate Performance CSV** dari laporan ekspor Shopee Affiliate Center / TikTok Shop Creator Center
