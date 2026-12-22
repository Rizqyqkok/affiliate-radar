---
name: fal-ai-video
description: Plan and generate vertical 9:16 OOTD Hijab affiliate video clips or lifestyle images using the fal.ai Queue API (adapted from image-to-video, Kling, Wan lip-sync, and Flux routing patterns). Always enforce the Gate 2 user approval and daily budget cap before sending any paid request.
---

# fal.ai Video & Visual Producer

Adaptasi routing model & pola prompting dari arsip skill (`image-to-video`, `kling-3-0`, `video-prompt-director`, `14-video-ai.md`) ke **fal.ai Queue API**.

## Prerequisites & Security
- Credential: `FAL_KEY` disimpan **hanya** di secure credentials store Muse (atau `backend/.env`).
- Header autentikasi fal.ai: `Authorization: Key $FAL_KEY`
- Base URL queue: `https://queue.fal.run/<model_id>`
- **Dilarang keras** mencetak, menyimpan, atau membocorkan `FAL_KEY`.

## Mandatory Gate 2 (Approval & Budget Cap)
Sebelum memanggil endpoint berbayar fal.ai **apa pun**:
1. Cek kuota harian (`FAL_MAX_DAILY_VIDEOS`, default **5 klip/hari**). Jika sudah penuh, **berhenti** dan laporkan.
2. Tampilkan ke user dalam format ringkas:
   - Produk ID & nama
   - Jumlah klip yang akan digenerate (mis. 2 klip × 5 detik = 10 detik)
   - Model `fal.ai` yang dipilih & alasan
   - Prompt lengkap + negative prompt + `image_url` sumber
   - Posisi kuota harian (`X/5` setelah generate)
3. **Tunggu balasan eksplisit** (`OK` / `lanjut` / `gas`) dari user. **Jangan pernah** generate diam-diam atau mengulang retry berbayar otomatis lebih dari 1× tanpa izin.

## Intent Router (Pilih Model yang Tepat di fal.ai)

> Catatan: ID endpoint di fal.ai bisa diperbarui sewaktu-waktu. Verifikasi endpoint aktif di dashboard/docs fal.ai (`fal.ai/models`) sebelum submit pertama kali.

| Tujuan Adegan | Rekomendasi Keluarga Model di fal.ai | Mode |
|---|---|---|
| Animasikan foto produk / OOTD jadi klip sinematik 5 detik | **Kling Image-to-Video** (mis. `fal-ai/kling-video/v2.1/standard/image-to-video` atau versi Kling terbaru yang aktif) | Image-to-Video (`image_url`) |
| Ubah foto katalog polos jadi foto lifestyle model hijab / flatlay aesthetic (sebelum I2V) | **Flux** (mis. `fal-ai/flux/dev` atau `flux-pro` image-to-image / edit) | Text/Image-to-Image |
| Video pendek cepat dengan budget hemat (B-roll / tekstur kain) | **Wan I2V** (mis. `fal-ai/wan-i2v` atau versi terbaru) | Image-to-Video |
| Presenter / lip-sync dengan audio voiceover custom | **Wan / OmniHuman / lip-sync** yang tersedia di akun fal.ai | Image + Audio-to-Video |

## Alur Pemanggilan Queue API (setelah Gate 2 Disetujui)

1. **Submit job:** `POST https://queue.fal.run/<model_id>`
   - Headers: `Authorization: Key $FAL_KEY`, `Content-Type: application/json`
   - Simpan `request_id` dan `status_url` / `response_url` dari respons JSON.
   - Contoh payload Kling I2V (9:16):
     ```json
     {
       "prompt": "Slow smooth dolly-in toward the woman wearing the exact sage linen blouse and beige hijab from the photo, gentle fabric sway in soft morning window light, calm natural breathing, background minimalist cafe softly blurred, keep garment cut, color, buttons, and hijab drape unchanged, vertical 9:16, 24fps",
       "image_url": "https://...",
       "duration": "5",
       "aspect_ratio": "9:16",
       "negative_prompt": "flicker, warped hands, extra fingers, distorted face, changing outfit color, text overlay, watermark, sudden cuts"
     }
     ```
2. **Poll status:** `GET <status_url>` sampai status `COMPLETED` (atau `FAILED` — laporkan error tanpa spam retry).
3. **Ambil hasil:** `GET <response_url>` lalu simpan URL video/gambar hasil untuk perakitan + QA.

## Aturan Prompting Tajam (Hemat Saldo!)
1. **Mulai dari kata kerja gerak kamera/subjek** (`slow dolly-in`, `gentle orbit`, `soft fabric breeze`, `subtle tilt up`) — jangan mengulang deskripsi panjang benda yang sudah terlihat di `image_url`.
2. **Satu beat gerak per klip** (5 detik): jangan gabung orbit + zoom + ganti pose + ganti background dalam 1 klip.
3. **Kunci konsistensi produk & hijab:** selalu tulis `keep garment color, cut, pattern, buttons, and hijab drape identical to reference image`.
4. **Persona konsisten:** jika memakai lebih dari 1 klip dengan model, tempel blok deskripsi persona dari `brand-profile.md`.
5. **Hindari teks/harga di dalam klip AI** — teks layar, harga, dan subtitle dipasang terpisah saat editing/overlay (mis. CapCut, Remotion, atau Hyperframes) supaya ejaan 100% akurat.
6. **Negative prompt wajib:** `flicker, warped hands, extra fingers, distorted face, changing outfit color, text overlay, watermark, logo distortion, sudden cuts`.

## Output Setelah Generate (untuk QA & Perakitan)
Sertakan tabel ringkas:
- `clip_no` | `durasi` | `model_id` | `prompt_ringkas` | `output_url` | `catatan_kualitas`
- Pengingat wajib: **aktifkan toggle "AI-generated content"** di TikTok / Reels saat posting bila video terlihat realistis.
