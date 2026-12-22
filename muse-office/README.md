# Kantor Affiliate AI untuk Muse.ai (OOTD Cewek / Hijab)

> **Versi 1 File Siap Kirim ke Muse.ai (Semua Gaya OOTD Cewek — bukan cuma hijab):**
> Kirim atau upload **[KANTOR-AFFILIATE-OOTD-CEWEK-MUSE.md](KANTOR-AFFILIATE-OOTD-CEWEK-MUSE.md)** langsung ke Muse.ai. File tunggal tersebut sudah merangkum brand profile semua gaya OOTD cewek Indonesia, SOP 6 agen, kontrak API Affiliate Radar, dan seluruh 5 skill pack terkurasi.

Paket modular di folder ini **hanya Markdown (tanpa script dan tanpa API key)**. Jangan pernah menyimpan kunci rahasia, token, atau password di folder ini atau di chat.

---

## Arsitektur Tim & 2 Gate Approval Wajib

```text
[Kamu] -> 01 Manager
            ├── 02 Research (Apify MCP + Affiliate Radar ingest)
            ├── 03 Analyst (GET /api/agent/briefing -> Top 5)
            │
            ▼
   🔒 GATE 1: Kamu approve produk pilihan (ID mana yang diproduksi)
            │
            ├── 04 Copywriter (GET creative-brief -> hook, script, caption)
            ├── 05 Video Producer (shot list + prompt fal.ai + VO + cover)
            │
            ▼
   🔒 GATE 2: Kamu approve script, prompt, model fal.ai, dan estimasi biaya
            │   (BARU boleh kirim request berbayar ke fal.ai)
            ▼
            └── 06 QA & Compliance (cek fakta, missing_fields, label AI)
                    │
                    ▼
            [Siap Kamu Posting ke Shopee Video / TikTok / Reels]
```

| File | Peran |
|---|---|
| [brand-profile.md](brand-profile.md) | Profil niche, tone bahasa, kata terlarang, 18 kategori, aturan budget `fal.ai` |
| [skills/affiliate-radar-connector/SKILL.md](skills/affiliate-radar-connector/SKILL.md) | Kontrak API Affiliate Radar (`/api/agent/*` + helper baca) |
| [skills/fal-ai-video/SKILL.md](skills/fal-ai-video/SKILL.md) | Adaptasi routing & prompting video ke **fal.ai Queue API** + batas harian |
| [skills/ootd-hijab-playbook/SKILL.md](skills/ootd-hijab-playbook/SKILL.md) | Hook 3 detik, 4 template konten affiliate, anti-AI humanizer, disclosure AI |
| [agents/01-manager.md](agents/01-manager.md) | SOP Manager / Orchestrator |
| [agents/02-research.md](agents/02-research.md) | SOP Research & Trend Scout (Apify MCP) |
| [agents/03-analyst.md](agents/03-analyst.md) | SOP Product & Commission Analyst |
| [agents/04-copywriter.md](agents/04-copywriter.md) | SOP Copywriter & Hook Specialist |
| [agents/05-video-producer.md](agents/05-video-producer.md) | SOP Video Producer (`fal.ai`) |
| [agents/06-qa-compliance.md](agents/06-qa-compliance.md) | SOP QA & Compliance Officer |

---

## Cara Setup Langkah demi Langkah

### 1. Buat `AGENT_API_KEY` dan aktifkan proteksi tunnel di Affiliate Radar
Jangan pernah meng-expose backend tanpa API key. Buat kunci acak kuat lewat PowerShell:

```powershell
# Opsi A (Python venv project)
c:\Projects\affiliate-radar\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"

# Opsi B (PowerShell murni)
[Convert]::ToBase64String((1..32 | ForEach-Object { Get-Random -Maximum 256 }))
```

Lalu buka `backend/.env` (file ini di-ignore Git) dan tambahkan:

```env
AGENT_API_KEY=TEMPEL_KEY_YANG_BARU_DIBUAT
PUBLIC_API_KEY_REQUIRED=true
TRUST_LOCALHOST_WITHOUT_KEY=true
FAL_MAX_DAILY_VIDEOS=5
```

> **Catatan:** Jangan kirim isi `AGENT_API_KEY`, `FAL_KEY`, atau token Apify ke chat AI maupun ke Git. Simpan kunci `FAL_KEY` hanya di credential store Muse (atau `backend/.env` kalau nanti dijalankan lokal).

### 2. Nyalakan Laragon + Backend + Cloudflare Tunnel (HTTPS publik)
Muse berjalan di cloud Meta sehingga **tidak bisa mengakses `127.0.0.1` / `localhost`**. Ekspos sementara lewat Cloudflare Tunnel:

```powershell
# Terminal 1: pastikan Laragon (MySQL 3306) sudah Start, lalu nyalakan backend
cd c:\Projects\affiliate-radar\backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: buka HTTPS tunnel (install cloudflared jika belum ada)
cloudflared tunnel --url http://127.0.0.1:8000
```

Catat URL `https://xxxx.trycloudflare.com` yang muncul, lalu tes dari PowerShell:

```powershell
$BASE = "https://xxxx.trycloudflare.com"
$KEY  = "TEMPEL_KEY_KAMU_DI_TERMINAL_SAJA"

# Health check (tanpa key -> harus 200)
Invoke-RestMethod "$BASE/api/health"

# Agent briefing tanpa key (harus ditolak 401!)
try { Invoke-RestMethod "$BASE/api/agent/briefing" } catch { $_.Exception.Response.StatusCode.value__ }

# Agent briefing dengan key (harus 200!)
Invoke-RestMethod "$BASE/api/agent/briefing?limit=3" -Headers @{ "X-API-Key" = $KEY }
```

*(Untuk pemakaian permanen 24/7, deploy backend + MySQL ke VPS dengan domain HTTPS tetap dan reverse proxy.)*

### 3. Sambungkan Connector di Muse.ai
> **PENTING:** Akun **Antigravity** tidak bisa dan tidak perlu diberikan ke Muse. Jangan pernah membagikan password, cookie, atau token sesi akun Antigravity.

Yang disambungkan di **Secure Credentials Store / Custom Connectors** milik Muse hanya:
1. **Affiliate Radar Connector**: Base URL `https://<url-tunnel-atau-vps>` + header `X-API-Key: <AGENT_API_KEY>`.
2. **Apify MCP**: Token API Apify milik kamu sendiri (pakai untuk riset tren publik — perhatikan catatan ToS di `agents/02-research.md`).
3. **fal.ai**: API key `FAL_KEY` kamu sendiri (disimpan sebagai credential rahasia, hanya dipakai setelah Gate 2 disetujui).

### 4. Pasang Skill & Agen di Muse.ai
1. Berikan isi `brand-profile.md` sebagai konteks bersama (shared knowledge).
2. Pasang 3 skill custom:
   - `skills/affiliate-radar-connector/SKILL.md`
   - `skills/fal-ai-video/SKILL.md`
   - `skills/ootd-hijab-playbook/SKILL.md`
3. Buat 6 agen / instruksi peran dengan menempel masing-masing file di `agents/01-manager.md` s.d. `agents/06-qa-compliance.md`.

### 5. Prompt Kickoff Harian (Tempel ke Agen Manager)

```text
Jalankan briefing harian Kantor Affiliate untuk niche OOTD Hijab Daily.
Target hari ini:
1. Minta Analyst menarik Top 5 produk real dari Affiliate Radar (abaikan demo).
2. (Opsional) Minta Research cek tren hashtag TikTok/OOTD hijab minggu ini lewat Apify MCP untuk topik yang belum ada di database.
3. Gabungkan hasilnya jadi daftar shortlist maksimal 5 produk beserta alasan skor, komisi, dan missing_fields.
4. BERHENTI di Gate 1 dan tunggu aku memilih 1-2 ID produk sebelum memanggil Copywriter atau Video Producer.
5. Jangan pernah menjalankan request berbayar ke fal.ai sebelum Gate 2 aku setujui secara eksplisit.
```

---

## Sumber Skill Kurasi (Referensi)
Pola kerja di paket ini diadaptasi dari koleksi skill Markdown aman di arsip lokal `aiskill-on-bot`:
- `writing-for-agents`, `handoff`, `research`, `viral-reverse-engineering`
- `viral-hooks`, `hook-writer`, `viral-tiktok-content`, `ad-creative`, `copywriting`, `humanizer`
- `image-to-video`, `kling-3-0`, `video-prompt-director`, `thumbnail-design`
- Prompt pack Shopee Affiliate (`01-ugc-jualan-shopee.md`, `02-ugc-shopee-demo-bukti.md`, `03-affiliate-racun-shopee.md`, `14-video-ai.md`)
