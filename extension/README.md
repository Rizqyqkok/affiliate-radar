# Affiliate Radar — Quick Capture Chrome Extension (Lokal)

Ekstensi Chrome lokal (Manifest V3) untuk menangkap info produk **dari halaman yang sedang Anda buka sendiri** di:
- **Shopee** (halaman detail produk, pencarian, kategori)
- **Shopee Affiliate Center** (daftar penawaran produk)
- **TikTok Shop / Shop | Tokopedia** (halaman detail produk & daftar kartu)

> **Prinsip aman:** Tidak membaca cookie, tidak memakai token sesi akun, tidak melakukan auto-crawling atau auto-pagination di background, dan hanya mengirim data ke backend lokal Anda (`http://127.0.0.1:8000`).

## Cara Pasang (3 langkah)

1. Buka Chrome, ketik di address bar:
   ```text
   chrome://extensions
   ```
2. Aktifkan sakelar **Developer mode** di pojok kanan atas.
3. Klik **Load unpacked** → pilih folder:
   ```text
   C:\Projects\affiliate-radar\extension
   ```
4. *(Opsional)* Klik ikon puzzle di kanan atas Chrome lalu **Pin** ikon oranye **Affiliate Radar**.

## Cara Pakai

1. Pastikan **Laragon MySQL** dan backend FastAPI (`http://127.0.0.1:8000`) sedang menyala.
2. Buka halaman produk **atau** halaman hasil pencarian di Shopee / Shopee Affiliate Center / TikTok Shop.
3. Klik ikon **Affiliate Radar** di toolbar Chrome (atau tombol **Capture Halaman Ini**):
   - Ekstensi akan menampilkan daftar produk yang terlihat di layar (nama, gambar, harga, diskon, komisi jika tampil, terjual, rating).
   - Produk **Baru** akan ditambahkan lewat `POST /api/products`.
   - Produk **Tersimpan** (dikenali lewat `/api/products/lookup-url` walau parameter `?sp_atk=...` berbeda) otomatis akan mencatat **Snapshot** baru untuk grafik tren & scoring!
4. Isi kategori default atau sesuaikan komisi % per produk bila perlu, centang yang diinginkan, lalu klik **Kirim Produk ke Affiliate Radar**.

## Cara Update setelah Kode Berubah

Buka `chrome://extensions` → klik ikon **Reload (↻)** di kartu **Affiliate Radar — Quick Capture**.
