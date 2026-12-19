import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { Check, GitCompareArrows, Link2, RefreshCw, Trash2, X } from "lucide-react";

import Modal from "../components/Modal";
import ProductThumb from "../components/ProductThumb";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import { intelligenceService, productService } from "../services/productService";
import { formatNumber, formatPercent, formatRating, formatRupiah } from "../utils/format";

function ProductSide({ p }) {
  return (
    <div className="compare-side">
      <div className="opp-prod">
        <ProductThumb src={p.image_url} alt={p.product_name} size={48} />
        <div style={{ minWidth: 0 }}>
          <span className={`platform-tag platform-${p.platform_id}`}>{p.platform_name}</span>
          <div className="name-line" style={{ marginTop: 4 }}>
            <Link to={`/products/${p.id}`}><strong>{p.product_name}</strong></Link>
            {p.is_demo && <span className="demo-pill">DEMO</span>}
          </div>
        </div>
      </div>
      <div className="compare-metrics">
        <span>Price: <strong>{formatRupiah(p.current_price)}</strong></span>
        <span>Commission: <strong>{formatPercent(p.commission_rate)}</strong></span>
        <span>Sold: <strong>{formatNumber(p.total_sold)}</strong></span>
        <span>Rating: <strong>{formatRating(p.rating)}</strong></span>
      </div>
    </div>
  );
}

export default function CrossPlatformPage() {
  const [statusFilter, setStatusFilter] = useState("");
  const [scanning, setScanning] = useState(false);
  const [manualOpen, setManualOpen] = useState(false);
  const [prodA, setProdA] = useState("");
  const [prodB, setProdB] = useState("");
  const [savingManual, setSavingManual] = useState(false);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  const matches = useApi(
    () => intelligenceService.matches(statusFilter || null),
    `matches-${statusFilter}`,
  );
  const products = useApi(
    () => productService.list({ page_size: 100 }),
    "cross-products",
  );

  async function handleScan() {
    setScanning(true);
    try {
      const res = await intelligenceService.scanMatches(45);
      setToast({
        type: "success",
        message: `Checked ${res.total_pairs_checked} pair(s): ${res.created} new suggestion(s), ${res.updated} updated.`,
      });
      matches.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setScanning(false);
    }
  }

  async function handleReview(id, nextStatus) {
    try {
      await intelligenceService.reviewMatch(id, nextStatus);
      setToast({ type: "success", message: `Match marked as ${nextStatus}.` });
      matches.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    }
  }

  async function handleDelete(id) {
    try {
      await intelligenceService.deleteMatch(id);
      setToast({ type: "success", message: "Match deleted." });
      matches.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    }
  }

  async function handleManualSubmit(e) {
    e.preventDefault();
    if (!prodA || !prodB) return;
    setSavingManual(true);
    try {
      await intelligenceService.createManualMatch({
        product_a_id: Number(prodA),
        product_b_id: Number(prodB),
      });
      setManualOpen(false);
      setProdA("");
      setProdB("");
      setToast({ type: "success", message: "Manual cross-platform match saved." });
      matches.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setSavingManual(false);
    }
  }

  const allProducts = products.data?.items || [];

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Cross-Platform Comparison</h1>
          <p>Compare matching products between Shopee and TikTok Shop with manual verification.</p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary" onClick={() => setManualOpen(true)}>
            <Link2 size={16} /> Manual Match
          </button>
          <button type="button" className="btn btn-primary" onClick={handleScan} disabled={scanning}>
            <RefreshCw size={16} className={scanning ? "spin" : ""} />
            {scanning ? "Scanning..." : "Scan for Matches"}
          </button>
        </div>
      </header>

      <section className="panel">
        <div className="tab-switch" role="tablist">
          {[
            ["", "All"],
            ["suggested", "Suggested (Needs Review)"],
            ["confirmed", "Confirmed"],
            ["rejected", "Rejected"],
          ].map(([k, label]) => (
            <button
              key={k || "all"}
              type="button"
              role="tab"
              aria-selected={statusFilter === k}
              className={statusFilter === k ? "active" : ""}
              onClick={() => setStatusFilter(k)}
            >
              {label}
            </button>
          ))}
        </div>

        {!matches.data ? (
          <div className="state-box" role="status">
            <RefreshCw size={22} className="spin" />
            <p>Loading matches…</p>
          </div>
        ) : matches.data.length === 0 ? (
          <div className="state-box">
            <GitCompareArrows size={32} />
            <h3>No cross-platform matches yet</h3>
            <p>Click &quot;Scan for Matches&quot; to find similar products across Shopee &amp; TikTok Shop, or link a pair manually.</p>
          </div>
        ) : (
          <div className="match-list">
            {matches.data.map((m) => (
              <div key={m.id} className="match-card">
                <div className="section-header" style={{ marginBottom: 12 }}>
                  <div className="tag-row">
                    <span className="score-badge">
                      Similarity {Math.round(Number(m.similarity_score))}%
                    </span>
                    <span className={`issue-tag ${m.match_status === "confirmed" ? "status-ok" : m.match_status === "rejected" ? "issue-error" : "issue-duplicate"}`}>
                      {m.match_status}
                    </span>
                    <span className="muted small">{m.match_reason}</span>
                  </div>
                  <div className="header-actions">
                    {m.match_status !== "confirmed" && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleReview(m.id, "confirmed")}
                      >
                        <Check size={14} /> Confirm
                      </button>
                    )}
                    {m.match_status !== "rejected" && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleReview(m.id, "rejected")}
                      >
                        <X size={14} /> Reject
                      </button>
                    )}
                    <button
                      type="button"
                      className="icon-btn icon-btn-danger"
                      onClick={() => handleDelete(m.id)}
                      aria-label="Delete match"
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                </div>

                <div className="compare-grid">
                  <ProductSide p={m.product_a} />
                  <ProductSide p={m.product_b} />
                </div>

                <p className="compare-note">{m.comparison_note}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      {manualOpen && (
        <Modal title="Link cross-platform pair manually" onClose={() => setManualOpen(false)} busy={savingManual}>
          <form onSubmit={handleManualSubmit}>
            <div className="modal-body">
              <div className="form-grid">
                <div className="form-field span-2">
                  <label htmlFor="match-a">Product A</label>
                  <select id="match-a" value={prodA} onChange={(e) => setProdA(e.target.value)} required>
                    <option value="">Select product…</option>
                    {allProducts.map((p) => (
                      <option key={p.id} value={p.id}>
                        [{p.platform_name}] {p.product_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field span-2">
                  <label htmlFor="match-b">Product B (different marketplace)</label>
                  <select id="match-b" value={prodB} onChange={(e) => setProdB(e.target.value)} required>
                    <option value="">Select product…</option>
                    {allProducts.map((p) => (
                      <option key={p.id} value={p.id}>
                        [{p.platform_name}] {p.product_name}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn btn-secondary" onClick={() => setManualOpen(false)}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary" disabled={savingManual || !prodA || !prodB}>
                Save Confirmed Match
              </button>
            </div>
          </form>
        </Modal>
      )}

      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
