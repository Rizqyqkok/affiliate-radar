import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { BellRing, Bookmark, Plus, RefreshCw, Trash2 } from "lucide-react";

import Modal from "../components/Modal";
import ProductThumb from "../components/ProductThumb";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import { intelligenceService, productService } from "../services/productService";
import { formatPercent, formatRupiah, textOrDash } from "../utils/format";

export default function WatchlistPage() {
  const list = useApi(() => intelligenceService.watchlist(), "watchlist");
  const products = useApi(() => productService.list({ page_size: 100 }), "watchlist-prods");

  const [addOpen, setAddOpen] = useState(false);
  const [productId, setProductId] = useState("");
  const [targetPrice, setTargetPrice] = useState("");
  const [targetComm, setTargetComm] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [checking, setChecking] = useState(false);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  async function handleAdd(e) {
    e.preventDefault();
    if (!productId) return;
    setSaving(true);
    try {
      await intelligenceService.addWatchlist({
        product_id: Number(productId),
        target_price: targetPrice || null,
        target_commission: targetComm || null,
        notes: notes || null,
      });
      setAddOpen(false);
      setProductId("");
      setTargetPrice("");
      setTargetComm("");
      setNotes("");
      setToast({ type: "success", message: "Added to watchlist." });
      list.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setSaving(false);
    }
  }

  async function handleRemove(id) {
    try {
      await intelligenceService.removeWatchlist(id);
      setToast({ type: "success", message: "Removed from watchlist." });
      list.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    }
  }

  async function handleCheckAlerts() {
    setChecking(true);
    try {
      const res = await intelligenceService.checkAlerts();
      setToast({
        type: "success",
        message: `Alert check done: ${res.created} new alert(s), ${res.unread_total} unread total.`,
      });
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setChecking(false);
    }
  }

  const watchedIds = new Set((list.data || []).map((w) => w.product_id));
  const availableProducts = (products.data?.items || []).filter(
    (p) => !watchedIds.has(p.id),
  );

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Watchlist</h1>
          <p>Monitor target prices and commissions for high-potential products.</p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleCheckAlerts}
            disabled={checking}
          >
            <BellRing size={16} /> {checking ? "Checking..." : "Check Alerts"}
          </button>
          <button type="button" className="btn btn-primary" onClick={() => setAddOpen(true)}>
            <Plus size={16} /> Add to Watchlist
          </button>
        </div>
      </header>

      <section className="panel">
        {!list.data ? (
          <div className="state-box" role="status">
            <RefreshCw size={22} className="spin" />
            <p>Loading watchlist…</p>
          </div>
        ) : list.data.length === 0 ? (
          <div className="state-box">
            <Bookmark size={32} />
            <h3>Your watchlist is empty</h3>
            <p>Pin products you want to track for price drops or commission increases.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="product-table">
              <thead>
                <tr>
                  <th scope="col">Product</th>
                  <th scope="col" className="num">Current Price</th>
                  <th scope="col" className="num">Target Price</th>
                  <th scope="col" className="num">Current Comm.</th>
                  <th scope="col" className="num">Target Comm.</th>
                  <th scope="col">Notes</th>
                  <th scope="col" className="actions-col">Remove</th>
                </tr>
              </thead>
              <tbody>
                {list.data.map((w) => (
                  <tr key={w.id}>
                    <td className="name-cell">
                      <div className="opp-prod">
                        <ProductThumb src={w.product.image_url} alt={w.product.product_name} size={40} />
                        <div>
                          <Link to={`/products/${w.product_id}`}>
                            <strong>{w.product.product_name}</strong>
                          </Link>
                          <small className="muted">{w.product.platform_name}</small>
                        </div>
                      </div>
                    </td>
                    <td className="num">{formatRupiah(w.product.current_price)}</td>
                    <td className="num">
                      {formatRupiah(w.target_price)}
                      {w.target_price_met && <span className="badge" style={{ marginLeft: 6 }}>Met</span>}
                    </td>
                    <td className="num">{formatPercent(w.product.commission_rate)}</td>
                    <td className="num">
                      {formatPercent(w.target_commission)}
                      {w.target_commission_met && <span className="badge" style={{ marginLeft: 6 }}>Met</span>}
                    </td>
                    <td className="muted">{textOrDash(w.notes)}</td>
                    <td className="actions-cell">
                      <button
                        type="button"
                        className="icon-btn icon-btn-danger"
                        onClick={() => handleRemove(w.id)}
                        aria-label={`Remove ${w.product.product_name}`}
                      >
                        <Trash2 size={16} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {addOpen && (
        <Modal title="Add product to watchlist" onClose={() => setAddOpen(false)} busy={saving}>
          <form onSubmit={handleAdd}>
            <div className="modal-body">
              <div className="form-grid">
                <div className="form-field span-2">
                  <label htmlFor="wl-prod">Product</label>
                  <select id="wl-prod" value={productId} onChange={(e) => setProductId(e.target.value)} required>
                    <option value="">Choose a product…</option>
                    {availableProducts.map((p) => (
                      <option key={p.id} value={p.id}>
                        [{p.platform_name}] {p.product_name}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="form-field">
                  <label htmlFor="wl-price">Target price ≤ (Rp)</label>
                  <input id="wl-price" type="number" min="0" value={targetPrice} onChange={(e) => setTargetPrice(e.target.value)} placeholder="Optional" />
                </div>
                <div className="form-field">
                  <label htmlFor="wl-comm">Target commission ≥ (%)</label>
                  <input id="wl-comm" type="number" min="0" max="100" step="0.5" value={targetComm} onChange={(e) => setTargetComm(e.target.value)} placeholder="Optional" />
                </div>
                <div className="form-field span-2">
                  <label htmlFor="wl-notes">Notes</label>
                  <input id="wl-notes" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="e.g. Buat video review kalau komisi naik ke 12%" />
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn btn-secondary" onClick={() => setAddOpen(false)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={saving || !productId}>
                {saving ? "Saving..." : "Add to Watchlist"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
