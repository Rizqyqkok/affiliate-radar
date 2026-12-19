import { useId, useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, Clock, Plus, RefreshCw, Trash2, Upload } from "lucide-react";

import Modal from "./Modal";
import {
  formatDateTime,
  formatNumber,
  formatPercent,
  formatRating,
  formatRupiah,
  formatShortDateTime,
  formatSignedNumber,
  formatSignedPercent,
  formatSignedRating,
  formatSignedRupiah,
  formatSourceLabel,
  textOrDash,
} from "../utils/format";

const METRICS = [
  { key: "price", label: "Price (Rp)", color: "#f97316", format: formatRupiah },
  { key: "total_sold", label: "Total Sold", color: "#22c55e", format: formatNumber },
  { key: "commission_rate", label: "Commission (%)", color: "#38bdf8", format: formatPercent },
  { key: "rating", label: "Rating", color: "#eab308", format: formatRating },
];

function compactAxis(value, metricKey) {
  if (metricKey === "price") {
    if (value >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}jt`;
    if (value >= 1_000) return `${Math.round(value / 1_000)}rb`;
    return String(value);
  }
  if (metricKey === "commission_rate") return `${value}%`;
  return String(value);
}

/**
 * Historical data section on ProductDetailPage:
 * - Factual change pills (shown only when >= 2 observations exist)
 * - Recharts AreaChart for price, total_sold, commission_rate, rating
 * - Chronological snapshot history table with provenance & delete confirmation
 */
export default function ProductHistorySection({
  history,
  loading,
  error,
  onReload,
  onAddClick,
  onImportClick,
  onDeleteSnapshot,
}) {
  const gradientId = useId();
  const [metricKey, setMetricKey] = useState("price");
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const activeMetric = METRICS.find((m) => m.key === metricKey) || METRICS[0];
  const items = useMemo(() => history?.items || [], [history]);
  const summary = history?.summary;

  const chartData = useMemo(
    () =>
      items
        .filter((s) => s[metricKey] !== null && s[metricKey] !== undefined)
        .map((s) => ({
          id: s.id,
          label: formatShortDateTime(s.captured_at),
          fullDate: formatDateTime(s.captured_at),
          value: Number(s[metricKey]),
          source: formatSourceLabel(s.source),
        })),
    [items, metricKey],
  );

  // Table displays newest first so recent observations are right at the top.
  const newestFirst = useMemo(() => [...items].reverse(), [items]);

  async function confirmDelete() {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await onDeleteSnapshot(deleteTarget.id);
      setDeleteTarget(null);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <section className="panel">
      <div className="section-header">
        <div>
          <h3>Historical Data &amp; Snapshots</h3>
          <p className="muted small">
            {summary?.latest_captured_at ? (
              <span className="freshness">
                <Clock size={13} aria-hidden="true" />
                Last snapshot: {formatDateTime(summary.latest_captured_at)} ({summary.total} recorded)
              </span>
            ) : (
              "No snapshots recorded yet."
            )}
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary btn-sm" onClick={onImportClick}>
            <Upload size={14} /> Import CSV
          </button>
          <button type="button" className="btn btn-primary btn-sm" onClick={onAddClick}>
            <Plus size={14} /> Add Snapshot
          </button>
        </div>
      </div>

      {error ? (
        <div className="state-box state-error" role="alert">
          <AlertCircle size={24} />
          <p>{error.message}</p>
          <button type="button" className="btn btn-secondary btn-sm" onClick={onReload}>
            <RefreshCw size={14} /> Try again
          </button>
        </div>
      ) : loading && !history ? (
        <div className="state-box" role="status">
          <RefreshCw size={22} className="spin" />
          <p>Loading history…</p>
        </div>
      ) : (
        <>
          <div className="delta-strip">
            <div className="delta-card">
              <span>Price change</span>
              <strong>{formatSignedRupiah(summary?.price_change)}</strong>
            </div>
            <div className="delta-card">
              <span>Sales change</span>
              <strong>{formatSignedNumber(summary?.sold_change)}</strong>
            </div>
            <div className="delta-card">
              <span>Commission change</span>
              <strong>{formatSignedPercent(summary?.commission_change)}</strong>
            </div>
            <div className="delta-card">
              <span>Rating change</span>
              <strong>{formatSignedRating(summary?.rating_change)}</strong>
            </div>
          </div>

          <div className="metric-tabs" role="tablist" aria-label="Chart metric">
            {METRICS.map((m) => (
              <button
                key={m.key}
                type="button"
                role="tab"
                aria-selected={metricKey === m.key}
                className={metricKey === m.key ? "active" : ""}
                onClick={() => setMetricKey(m.key)}
              >
                {m.label}
              </button>
            ))}
          </div>

          {chartData.length >= 2 ? (
            <div className="chart-box">
              <ResponsiveContainer width="100%" height={250}>
                <AreaChart data={chartData} margin={{ top: 10, right: 16, left: 4, bottom: 0 }}>
                  <defs>
                    <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor={activeMetric.color} stopOpacity={0.32} />
                      <stop offset="95%" stopColor={activeMetric.color} stopOpacity={0.02} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#334155" />
                  <XAxis dataKey="label" stroke="#94a3b8" fontSize={12} tickMargin={8} />
                  <YAxis
                    stroke="#94a3b8"
                    fontSize={12}
                    width={62}
                    domain={metricKey === "rating" ? [0, 5] : ["auto", "auto"]}
                    tickFormatter={(v) => compactAxis(v, metricKey)}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#111827",
                      border: "1px solid #334155",
                      borderRadius: "8px",
                      color: "#e2e8f0",
                    }}
                    labelFormatter={(_, payload) => payload?.[0]?.payload?.fullDate || ""}
                    formatter={(val) => [activeMetric.format(val), activeMetric.label]}
                  />
                  <Area
                    type="monotone"
                    dataKey="value"
                    stroke={activeMetric.color}
                    strokeWidth={2.5}
                    fill={`url(#${gradientId})`}
                    dot={{ r: 4, fill: activeMetric.color }}
                    activeDot={{ r: 6 }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="chart-empty">
              <p className="muted">
                {chartData.length === 1
                  ? `Only 1 observation for ${activeMetric.label} so far. Record at least 2 snapshots at different times to see a trend chart.`
                  : `No observations with ${activeMetric.label} recorded yet.`}
              </p>
            </div>
          )}

          {newestFirst.length > 0 && (
            <div className="table-wrap history-table-wrap">
              <table className="history-table">
                <thead>
                  <tr>
                    <th scope="col">Captured at</th>
                    <th scope="col" className="num">Price</th>
                    <th scope="col" className="num">Discount</th>
                    <th scope="col" className="num">Total sold</th>
                    <th scope="col" className="num">Commission</th>
                    <th scope="col" className="num">Rating</th>
                    <th scope="col">Source</th>
                    <th scope="col">Notes</th>
                    <th scope="col"><span className="sr-only">Delete</span></th>
                  </tr>
                </thead>
                <tbody>
                  {newestFirst.map((s) => (
                    <tr key={s.id}>
                      <td className="nowrap">{formatDateTime(s.captured_at)}</td>
                      <td className="num">{formatRupiah(s.price)}</td>
                      <td className="num">{formatPercent(s.discount_rate)}</td>
                      <td className="num">{formatNumber(s.total_sold)}</td>
                      <td className="num">{formatPercent(s.commission_rate)}</td>
                      <td className="num">{formatRating(s.rating)}</td>
                      <td>
                        <span className={`source-pill source-${s.source}`}>
                          {formatSourceLabel(s.source)}
                        </span>
                      </td>
                      <td className="muted">{textOrDash(s.notes)}</td>
                      <td className="actions-cell">
                        <button
                          type="button"
                          className="icon-btn icon-btn-danger"
                          onClick={() => setDeleteTarget(s)}
                          aria-label={`Delete snapshot from ${formatDateTime(s.captured_at)}`}
                          title="Delete snapshot"
                        >
                          <Trash2 size={15} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {newestFirst.length === 0 && (
            <p className="muted small">
              Tip: Editing a product&apos;s price, commission, rating, or sales also
              records a snapshot automatically, or you can add dated observations
              manually / via Snapshots CSV.
            </p>
          )}
        </>
      )}

      {deleteTarget && (
        <Modal
          title="Delete snapshot?"
          onClose={() => setDeleteTarget(null)}
          size="sm"
          busy={deleting}
        >
          <div className="modal-body">
            <p className="muted">
              Remove the snapshot recorded on{" "}
              <strong>{formatDateTime(deleteTarget.captured_at)}</strong> (Price:{" "}
              {formatRupiah(deleteTarget.price)}, Sold:{" "}
              {formatNumber(deleteTarget.total_sold)})? This will not delete the
              product itself.
            </p>
          </div>
          <div className="modal-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setDeleteTarget(null)}
              disabled={deleting}
              data-autofocus
            >
              Cancel
            </button>
            <button
              type="button"
              className="btn btn-danger"
              onClick={confirmDelete}
              disabled={deleting}
            >
              <Trash2 size={15} />
              {deleting ? "Deleting..." : "Delete snapshot"}
            </button>
          </div>
        </Modal>
      )}
    </section>
  );
}
