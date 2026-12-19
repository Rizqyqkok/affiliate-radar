import { useCallback, useId, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, Plus, RefreshCw, Trash2, Upload } from "lucide-react";

import Modal from "../components/Modal";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import {
  intelligenceService,
  platformService,
  productService,
} from "../services/productService";
import {
  formatDate,
  formatNumber,
  formatPercent,
  formatRupiah,
  textOrDash,
} from "../utils/format";

export default function PerformancePage() {
  const fileId = useId();
  const [platformFilter, setPlatformFilter] = useState("");
  const [addOpen, setAddOpen] = useState(false);
  const [saving, setSaving] = useState(false);
  const [importing, setImporting] = useState(false);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  const [form, setForm] = useState(() => ({
    report_date: new Date().toISOString().slice(0, 10),
    platform_id: "",
    product_id: "",
    external_product_name: "",
    clicks: "0",
    orders: "0",
    gmv: "",
    commission: "",
  }));

  const perf = useApi(
    () => intelligenceService.performance(platformFilter || null),
    `perf-${platformFilter}`,
  );
  const platforms = useApi(() => platformService.list(), "platforms");
  const products = useApi(() => productService.list({ page_size: 100 }), "perf-prods");

  async function handleCreate(e) {
    e.preventDefault();
    setSaving(true);
    try {
      await intelligenceService.createPerformance({
        report_date: form.report_date,
        platform_id: Number(form.platform_id),
        product_id: form.product_id ? Number(form.product_id) : null,
        external_product_name: form.external_product_name || null,
        clicks: Number(form.clicks) || 0,
        orders: Number(form.orders) || 0,
        gmv: form.gmv || null,
        commission: form.commission || null,
      });
      setAddOpen(false);
      setToast({ type: "success", message: "Performance entry recorded." });
      perf.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setSaving(false);
    }
  }

  async function handleCsvUpload(e) {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setImporting(true);
    try {
      const res = await intelligenceService.importPerformanceCsv(file, { dryRun: false });
      setToast({
        type: "success",
        message: `Imported ${res.created} performance record(s)${res.failed ? `, ${res.failed} invalid` : ""}.`,
      });
      perf.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setImporting(false);
    }
  }

  async function handleDelete(id) {
    await intelligenceService.deletePerformance(id);
    setToast({ type: "success", message: "Record deleted." });
    perf.reload();
  }

  const data = perf.data;
  const chartData = (data?.daily || []).map((d) => ({
    date: formatDate(d.report_date),
    commission: Number(d.commission),
    orders: d.orders,
  }));

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Affiliate Performance</h1>
          <p>Actual clicks, orders, conversion rate, and commission from your affiliate reports.</p>
        </div>
        <div className="header-actions">
          <a href={intelligenceService.performanceTemplateUrl} download className="btn btn-ghost btn-sm">
            <Download size={15} /> CSV Template
          </a>
          <label htmlFor={fileId} className={`btn btn-secondary ${importing ? "is-disabled" : ""}`}>
            <Upload size={16} /> {importing ? "Importing..." : "Import CSV"}
          </label>
          <input id={fileId} type="file" accept=".csv,text/csv" className="sr-only" onChange={handleCsvUpload} disabled={importing} />
          <button type="button" className="btn btn-primary" onClick={() => setAddOpen(true)}>
            <Plus size={16} /> Add Entry
          </button>
        </div>
      </header>

      <section className="panel">
        <div className="filters">
          <label className="filter-field">
            <span>Marketplace</span>
            <select value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)}>
              <option value="">All marketplaces</option>
              {(platforms.data || []).map((p) => (
                <option key={p.id} value={String(p.id)}>{p.name}</option>
              ))}
            </select>
          </label>
        </div>

        {!data ? (
          <div className="state-box" role="status">
            <RefreshCw size={22} className="spin" />
            <p>Loading performance data…</p>
          </div>
        ) : (
          <>
            <div className="delta-strip">
              <div className="delta-card">
                <span>Total Commission</span>
                <strong className="online">{formatRupiah(data.total_commission)}</strong>
              </div>
              <div className="delta-card">
                <span>Clicks / Orders</span>
                <strong>{formatNumber(data.total_clicks)} / {formatNumber(data.total_orders)}</strong>
              </div>
              <div className="delta-card">
                <span>Actual CVR</span>
                <strong>{formatPercent(data.actual_cvr_pct)}</strong>
              </div>
              <div className="delta-card">
                <span>Actual EPC</span>
                <strong>{formatRupiah(data.actual_epc)}</strong>
              </div>
            </div>

            {chartData.length > 0 && (
              <div className="chart-box">
                <ResponsiveContainer width="100%" height={240}>
                  <BarChart data={chartData} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                    <XAxis dataKey="date" stroke="#94a3b8" fontSize={12} />
                    <YAxis stroke="#94a3b8" fontSize={12} width={64} />
                    <Tooltip
                      contentStyle={{ backgroundColor: "#111827", border: "1px solid #334155", borderRadius: 8 }}
                      formatter={(val) => [formatRupiah(val), "Commission"]}
                    />
                    <Bar dataKey="commission" fill="#22c55e" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}

            {data.items.length > 0 ? (
              <div className="table-wrap history-table-wrap">
                <table className="history-table">
                  <thead>
                    <tr>
                      <th scope="col">Date</th>
                      <th scope="col">Marketplace</th>
                      <th scope="col">Product</th>
                      <th scope="col" className="num">Clicks</th>
                      <th scope="col" className="num">Orders</th>
                      <th scope="col" className="num">GMV</th>
                      <th scope="col" className="num">Commission</th>
                      <th scope="col"><span className="sr-only">Delete</span></th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((r) => (
                      <tr key={r.id}>
                        <td className="nowrap">{formatDate(r.report_date)}</td>
                        <td>{textOrDash(r.platform_name)}</td>
                        <td>{textOrDash(r.product_name || r.external_product_name)}</td>
                        <td className="num">{formatNumber(r.clicks)}</td>
                        <td className="num">{formatNumber(r.orders)}</td>
                        <td className="num">{formatRupiah(r.gmv)}</td>
                        <td className="num"><strong>{formatRupiah(r.commission)}</strong></td>
                        <td className="actions-cell">
                          <button type="button" className="icon-btn icon-btn-danger" onClick={() => handleDelete(r.id)} aria-label="Delete">
                            <Trash2 size={15} />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="muted">No performance entries yet. Add manually or import from your Shopee/TikTok Affiliate CSV report.</p>
            )}
          </>
        )}
      </section>

      {addOpen && (
        <Modal title="Record affiliate performance" onClose={() => setAddOpen(false)} busy={saving}>
          <form onSubmit={handleCreate}>
            <div className="modal-body">
              <div className="form-grid">
                <div className="form-field">
                  <label htmlFor="pf-date">Report date</label>
                  <input id="pf-date" type="date" value={form.report_date} onChange={(e) => setForm({ ...form, report_date: e.target.value })} required />
                </div>
                <div className="form-field">
                  <label htmlFor="pf-plat">Marketplace</label>
                  <select id="pf-plat" value={form.platform_id} onChange={(e) => setForm({ ...form, platform_id: e.target.value })} required>
                    <option value="">Choose…</option>
                    {(platforms.data || []).map((p) => (
                      <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                  </select>
                </div>
                <div className="form-field span-2">
                  <label htmlFor="pf-prod">Linked saved product (optional)</label>
                  <select id="pf-prod" value={form.product_id} onChange={(e) => setForm({ ...form, product_id: e.target.value })}>
                    <option value="">None / external product…</option>
                    {(products.data?.items || []).map((p) => (
                      <option key={p.id} value={p.id}>{p.product_name}</option>
                    ))}
                  </select>
                </div>
                <div className="form-field span-2">
                  <label htmlFor="pf-ext">Product label (if not linked)</label>
                  <input id="pf-ext" value={form.external_product_name} onChange={(e) => setForm({ ...form, external_product_name: e.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="pf-clicks">Clicks</label>
                  <input id="pf-clicks" type="number" min="0" value={form.clicks} onChange={(e) => setForm({ ...form, clicks: e.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="pf-orders">Orders</label>
                  <input id="pf-orders" type="number" min="0" value={form.orders} onChange={(e) => setForm({ ...form, orders: e.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="pf-gmv">GMV (Rp)</label>
                  <input id="pf-gmv" type="number" min="0" value={form.gmv} onChange={(e) => setForm({ ...form, gmv: e.target.value })} />
                </div>
                <div className="form-field">
                  <label htmlFor="pf-comm">Commission earned (Rp)</label>
                  <input id="pf-comm" type="number" min="0" value={form.commission} onChange={(e) => setForm({ ...form, commission: e.target.value })} />
                </div>
              </div>
            </div>
            <div className="modal-footer">
              <button type="button" className="btn btn-secondary" onClick={() => setAddOpen(false)}>Cancel</button>
              <button type="submit" className="btn btn-primary" disabled={saving || !form.platform_id}>
                {saving ? "Saving..." : "Save Entry"}
              </button>
            </div>
          </form>
        </Modal>
      )}

      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
