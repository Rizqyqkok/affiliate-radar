import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Info, RefreshCw, TrendingUp } from "lucide-react";

import Pagination from "../components/Pagination";
import ProductThumb from "../components/ProductThumb";
import ScoreBreakdownModal from "../components/ScoreBreakdownModal";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import {
  analyticsService,
  platformService,
  productService,
} from "../services/productService";
import { formatPercent, formatRupiah, textOrDash } from "../utils/format";

const TREND_TABS = [
  { key: "", label: "All" },
  { key: "trending", label: "Trending" },
  { key: "emerging", label: "Emerging" },
  { key: "stable", label: "Stable" },
  { key: "saturated", label: "Saturated" },
  { key: "declining", label: "Declining" },
  { key: "insufficient_data", label: "Insufficient Data" },
];

export default function TrendingRadarPage() {
  const [trendStatus, setTrendStatus] = useState("");
  const [platformId, setPlatformId] = useState("");
  const [category, setCategory] = useState("");
  const [demoFilter, setDemoFilter] = useState("all");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [recalculating, setRecalculating] = useState(false);
  const [selected, setSelected] = useState(null);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  const queryKey = JSON.stringify({
    trendStatus,
    platformId,
    category,
    demoFilter,
    page,
    pageSize,
  });

  const data = useApi(
    () =>
      analyticsService.trending({
        page,
        page_size: pageSize,
        platform_id: platformId,
        category,
        trend_status: trendStatus,
        demo_filter: demoFilter,
      }),
    queryKey,
  );
  const platforms = useApi(() => platformService.list(), "platforms");
  const categories = useApi(() => productService.categories(), "categories");

  async function handleRecalculate() {
    setRecalculating(true);
    try {
      const res = await analyticsService.recalculate();
      setToast({
        type: "success",
        message: `Recalculated trends & scores for ${res.recalculated} product(s).`,
      });
      data.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setRecalculating(false);
    }
  }

  const res = data.data;
  const counts = res?.status_counts || {};

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Trending Radar</h1>
          <p>Sales velocity &amp; momentum detected strictly from timestamped snapshots.</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={handleRecalculate}
          disabled={recalculating}
        >
          <RefreshCw size={16} className={recalculating ? "spin" : ""} />
          {recalculating ? "Recalculating..." : "Recalculate"}
        </button>
      </header>

      <section className="panel">
        <div className="tab-switch" role="tablist" aria-label="Trend status filter">
          {TREND_TABS.map((t) => (
            <button
              key={t.key || "all"}
              type="button"
              role="tab"
              aria-selected={trendStatus === t.key}
              className={trendStatus === t.key ? "active" : ""}
              onClick={() => {
                setTrendStatus(t.key);
                setPage(1);
              }}
            >
              {t.label}
              {t.key && counts[t.key] ? ` (${counts[t.key]})` : ""}
            </button>
          ))}
        </div>

        <div className="filters">
          <label className="filter-field">
            <span>Marketplace</span>
            <select
              value={platformId}
              onChange={(e) => {
                setPlatformId(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All marketplaces</option>
              {(platforms.data || []).map((p) => (
                <option key={p.id} value={String(p.id)}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-field">
            <span>Category</span>
            <select
              value={category}
              onChange={(e) => {
                setCategory(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All categories</option>
              {(categories.data || []).map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-field">
            <span>Data type</span>
            <select
              value={demoFilter}
              onChange={(e) => {
                setDemoFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="all">All products</option>
              <option value="real">Real / manual only</option>
              <option value="demo">Demo / sample only</option>
            </select>
          </label>
        </div>

        {data.error ? (
          <div className="state-box state-error" role="alert">
            <AlertCircle size={28} />
            <p>{data.error.message}</p>
          </div>
        ) : !res ? (
          <div className="state-box" role="status">
            <RefreshCw size={24} className="spin" />
            <p>Analyzing trends…</p>
          </div>
        ) : res.items.length === 0 ? (
          <div className="state-box">
            <TrendingUp size={32} />
            <h3>No products in this trend bucket</h3>
            <p>Record at least 2 dated snapshots per product to detect sales velocity and trends.</p>
          </div>
        ) : (
          <>
            <div className="table-wrap">
              <table className="product-table">
                <thead>
                  <tr>
                    <th scope="col"><span className="sr-only">Image</span></th>
                    <th scope="col">Product</th>
                    <th scope="col">Status</th>
                    <th scope="col" className="num">Velocity / day</th>
                    <th scope="col" className="num">Growth</th>
                    <th scope="col" className="num">Price</th>
                    <th scope="col" className="num">Commission</th>
                    <th scope="col" className="num">Score</th>
                    <th scope="col" className="actions-col">Explain</th>
                  </tr>
                </thead>
                <tbody>
                  {res.items.map((item) => (
                    <tr key={item.product_id}>
                      <td className="thumb-cell">
                        <ProductThumb src={item.image_url} alt={item.product_name} />
                      </td>
                      <td className="name-cell">
                        <div className="name-line">
                          <Link to={`/products/${item.product_id}`}>{item.product_name}</Link>
                          {item.is_demo && <span className="demo-pill">DEMO</span>}
                        </div>
                        <small className="muted">
                          {textOrDash(item.platform_name)} · {textOrDash(item.category)}
                        </small>
                      </td>
                      <td>
                        <span className={`trend-pill trend-${item.trend_status}`}>
                          {TREND_TABS.find((t) => t.key === item.trend_status)?.label || item.trend_status}
                        </span>
                      </td>
                      <td className="num">
                        {item.daily_sales_velocity !== null
                          ? `${Number(item.daily_sales_velocity).toLocaleString("id-ID")} /hari`
                          : "—"}
                      </td>
                      <td className="num">
                        {item.sales_growth_pct !== null
                          ? `${Number(item.sales_growth_pct) > 0 ? "+" : ""}${Number(item.sales_growth_pct).toLocaleString("id-ID")}%`
                          : "—"}
                      </td>
                      <td className="num">{formatRupiah(item.current_price)}</td>
                      <td className="num">{formatPercent(item.commission_rate)}</td>
                      <td className="num">
                        <span className="score-badge">
                          {Math.round(Number(item.total_score))}/100
                        </span>
                      </td>
                      <td className="actions-cell">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => setSelected(item)}
                        >
                          <Info size={14} /> Why
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination
              page={res.page}
              pageSize={res.page_size}
              total={res.total}
              totalPages={res.total_pages}
              onPageChange={setPage}
              onPageSizeChange={(n) => {
                setPageSize(n);
                setPage(1);
              }}
            />
          </>
        )}
      </section>

      {selected && (
        <ScoreBreakdownModal item={selected} onClose={() => setSelected(null)} />
      )}
      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
