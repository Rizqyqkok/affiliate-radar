import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Flame, Info, RefreshCw, Save, Sliders } from "lucide-react";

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
import { formatPercent, formatRating, formatRupiah, textOrDash } from "../utils/format";

const WEIGHT_FIELDS = [
  ["sales_velocity_weight", "Sales Velocity (%)"],
  ["demand_weight", "Demand / Popularity (%)"],
  ["commission_weight", "Commission (%)"],
  ["trend_growth_weight", "Trend Growth (%)"],
  ["competition_weight", "Competition (Inverted) (%)"],
  ["quality_weight", "Product Quality (%)"],
];

function WeightsEditor({ initial, onSaved, onCancel }) {
  const [vals, setVals] = useState(() => ({
    sales_velocity_weight: String(Number(initial.sales_velocity_weight)),
    demand_weight: String(Number(initial.demand_weight)),
    commission_weight: String(Number(initial.commission_weight)),
    trend_growth_weight: String(Number(initial.trend_growth_weight)),
    competition_weight: String(Number(initial.competition_weight)),
    quality_weight: String(Number(initial.quality_weight)),
  }));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const total = WEIGHT_FIELDS.reduce((acc, [k]) => acc + (Number(vals[k]) || 0), 0);

  async function handleSave(e) {
    e.preventDefault();
    if (Math.abs(total - 100) > 0.01) {
      setError(`Weights must total 100% (currently ${total.toFixed(1)}%).`);
      return;
    }
    setSaving(true);
    setError("");
    try {
      const payload = {};
      for (const [k] of WEIGHT_FIELDS) payload[k] = Number(vals[k]);
      await analyticsService.updateWeights(payload);
      onSaved();
    } catch (err) {
      setError(err.message);
      setSaving(false);
    }
  }

  return (
    <form className="weights-panel" onSubmit={handleSave}>
      <div className="section-header">
        <div>
          <h3>Scoring Weights Configuration</h3>
          <p className="muted small">
            Total must equal 100%. Current total:{" "}
            <strong className={Math.abs(total - 100) <= 0.01 ? "online" : "offline"}>
              {total.toFixed(1)}%
            </strong>
          </p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary btn-sm" onClick={onCancel} disabled={saving}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary btn-sm" disabled={saving}>
            <Save size={14} /> {saving ? "Saving..." : "Save & Recalculate"}
          </button>
        </div>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="filters-advanced">
        {WEIGHT_FIELDS.map(([key, label]) => (
          <label key={key} className="filter-field">
            <span>{label}</span>
            <input
              type="number"
              min="0"
              max="100"
              step="1"
              value={vals[key]}
              onChange={(e) => setVals((v) => ({ ...v, [key]: e.target.value }))}
              disabled={saving}
            />
          </label>
        ))}
      </div>
    </form>
  );
}

export default function HotOpportunitiesPage() {
  const [platformId, setPlatformId] = useState("");
  const [category, setCategory] = useState("");
  const [demoFilter, setDemoFilter] = useState("all");
  const [minScore, setMinScore] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(20);
  const [editingWeights, setEditingWeights] = useState(false);
  const [recalculating, setRecalculating] = useState(false);
  const [selected, setSelected] = useState(null);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  const queryKey = JSON.stringify({
    platformId,
    category,
    demoFilter,
    minScore,
    page,
    pageSize,
  });

  const data = useApi(
    () =>
      analyticsService.opportunities({
        page,
        page_size: pageSize,
        platform_id: platformId,
        category,
        demo_filter: demoFilter,
        min_score: minScore,
        sort_by: "total_score",
      }),
    queryKey,
  );
  const weights = useApi(() => analyticsService.weights(), "weights");
  const platforms = useApi(() => platformService.list(), "platforms");
  const categories = useApi(() => productService.categories(), "categories");

  async function handleRecalculate() {
    setRecalculating(true);
    try {
      const res = await analyticsService.recalculate();
      setToast({
        type: "success",
        message: `Scored ${res.recalculated} product(s).`,
      });
      data.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setRecalculating(false);
    }
  }

  const res = data.data;

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Hot Opportunities</h1>
          <p>Explainable 0–100 product ranking with configurable weights and inverted competition.</p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setEditingWeights((v) => !v)}
            disabled={!weights.data}
          >
            <Sliders size={16} /> Weights
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={handleRecalculate}
            disabled={recalculating}
          >
            <RefreshCw size={16} className={recalculating ? "spin" : ""} />
            {recalculating ? "Scoring..." : "Recalculate"}
          </button>
        </div>
      </header>

      {editingWeights && weights.data && (
        <section className="panel">
          <WeightsEditor
            initial={weights.data}
            onCancel={() => setEditingWeights(false)}
            onSaved={() => {
              setEditingWeights(false);
              weights.reload();
              data.reload();
              setToast({ type: "success", message: "Scoring weights saved & scores recalculated." });
            }}
          />
        </section>
      )}

      <section className="panel">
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
            <span>Minimum score</span>
            <select
              value={minScore}
              onChange={(e) => {
                setMinScore(e.target.value);
                setPage(1);
              }}
            >
              <option value="">Any score</option>
              <option value="80">80+ (Hot candidate)</option>
              <option value="70">70+ (Strong)</option>
              <option value="50">50+ (Moderate)</option>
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
            <p>Loading opportunities…</p>
          </div>
        ) : res.items.length === 0 ? (
          <div className="state-box">
            <Flame size={32} />
            <h3>No scored products match your filters</h3>
            <p>Add products and historical snapshots to start ranking opportunities.</p>
          </div>
        ) : (
          <>
            <div className="table-wrap">
              <table className="product-table">
                <thead>
                  <tr>
                    <th scope="col">#</th>
                    <th scope="col">Product</th>
                    <th scope="col" className="num">Score</th>
                    <th scope="col">Trend</th>
                    <th scope="col" className="num">Price</th>
                    <th scope="col" className="num">Commission</th>
                    <th scope="col" className="num">Rating</th>
                    <th scope="col" className="num">Data</th>
                    <th scope="col" className="actions-col">Breakdown</th>
                  </tr>
                </thead>
                <tbody>
                  {res.items.map((item, idx) => (
                    <tr key={item.product_id}>
                      <td className="muted">{(res.page - 1) * res.page_size + idx + 1}</td>
                      <td className="name-cell">
                        <div className="opp-prod">
                          <ProductThumb src={item.image_url} alt={item.product_name} size={40} />
                          <div>
                            <div className="name-line">
                              <Link to={`/products/${item.product_id}`}>{item.product_name}</Link>
                              {item.is_demo && <span className="demo-pill">DEMO</span>}
                            </div>
                            <small className="muted">
                              {textOrDash(item.platform_name)} · {textOrDash(item.category)}
                            </small>
                          </div>
                        </div>
                      </td>
                      <td className="num">
                        <span
                          className={`score-badge ${Number(item.total_score) >= 75 ? "score-hot" : Number(item.total_score) >= 55 ? "score-mid" : "score-low"}`}
                        >
                          {Math.round(Number(item.total_score))}/100
                        </span>
                      </td>
                      <td>
                        <span className={`trend-pill trend-${item.trend_status}`}>
                          {item.trend_status.replace("_", " ")}
                        </span>
                      </td>
                      <td className="num">{formatRupiah(item.current_price)}</td>
                      <td className="num">{formatPercent(item.commission_rate)}</td>
                      <td className="num">{formatRating(item.rating)}</td>
                      <td className="num muted">{Math.round(Number(item.data_completeness))}%</td>
                      <td className="actions-cell">
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => setSelected(item)}
                        >
                          <Info size={14} /> Details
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
