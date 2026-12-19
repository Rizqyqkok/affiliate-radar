import { useEffect, useRef, useState } from "react";
import { BookmarkPlus, Check, Copy } from "lucide-react";

import { buildQuickFillBookmarklet } from "../utils/bookmarklet";

/**
 * Draggable 1-click Quick-Fill Bookmarklet installer.
 * Uses a DOM ref to set `href` so React does not emit javascript:-URL warnings.
 */
export default function BookmarkletCard({ compact = false }) {
  const linkRef = useRef(null);
  const [copied, setCopied] = useState(false);

  const origin =
    typeof window !== "undefined" ? window.location.origin : "http://localhost:5173";
  const bookmarkletHref = buildQuickFillBookmarklet(origin);

  useEffect(() => {
    if (linkRef.current) {
      linkRef.current.setAttribute("href", bookmarkletHref);
    }
  }, [bookmarkletHref]);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(bookmarkletHref);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      // Fallback ignored if clipboard permission unavailable
    }
  }

  return (
    <div className="bookmarklet-box">
      <div className="section-header" style={{ marginBottom: 10 }}>
        <div>
          <h4 style={{ margin: "0 0 4px" }}>Quick-Fill Bookmarklet (1 Klik dari Shopee / TikTok Shop)</h4>
          <p className="muted small" style={{ margin: 0 }}>
            Pengganti copy-paste manual saat Open API belum aktif. Hanya membaca info
            produk yang tampil di layar tab Anda (tanpa cookie/scraping otomatis).
          </p>
        </div>
      </div>

      <div className="bookmarklet-actions">
        <a
          ref={linkRef}
          className="btn btn-primary btn-sm bookmarklet-drag"
          onClick={(e) => e.preventDefault()}
          title="Tarik tombol ini ke Bookmarks Bar browser Anda"
        >
          <BookmarkPlus size={15} /> + Affiliate Radar
        </a>
        <button type="button" className="btn btn-secondary btn-sm" onClick={handleCopy}>
          {copied ? <Check size={14} /> : <Copy size={14} />}
          {copied ? "Kode disalin!" : "Salin kode bookmarklet"}
        </button>
      </div>

      {!compact && (
        <ol className="bookmarklet-steps muted small">
          <li>
            Tampilkan <strong>Bookmarks Bar</strong> di Chrome (<code>Ctrl + Shift + B</code>),
            lalu <strong>tarik tombol oranye &quot;+ Affiliate Radar&quot;</strong> di atas ke Bookmarks Bar
            (atau klik <em>Salin kode</em> lalu buat bookmark baru dan tempel di kolom URL).
          </li>
          <li>Buka halaman produk Shopee atau TikTok Shop seperti biasa.</li>
          <li>
            Klik bookmark <strong>+ Affiliate Radar</strong>:
            <br />• Jika produk <strong>belum ada</strong> → form <strong>Add Product</strong> terbuka otomatis terisi nama, harga, terjual, rating, URL, dan gambar (tinggal cek &amp; isi komisi lalu Save).
            <br />• Jika produk <strong>sudah tersimpan</strong> → langsung membuka form <strong>Record Snapshot</strong> untuk merekam perubahan harga/terjual terbaru!
          </li>
        </ol>
      )}
    </div>
  );
}
