import { Link } from "react-router-dom";
import { Activity, Database, Flame, History, RefreshCw, ShoppingBag, TrendingUp } from "lucide-react";

import ProductThumb from "../components/ProductThumb";
import { useApi } from "../hooks/useApi";
import { analyticsService, platformService, systemService } from "../services/productService";
import { formatPercent, formatRupiah } from "../utils/format";

export default function DashboardPage() {
  const health = useApi(() => systemService.health(), "health");
  const platforms = useApi(() => platformService.list(), "platforms");
  const summary = useApi(() => systemService.summary(), "dashboard-summary");
  const topOpps = useApi(
    () => analyticsService.opportunities({ page: 1, page_size: 5 }),
    "dashboard-top-opps",
  );

  const loading = health.loading || platforms.loading || summary.loading;
  const status = health.error ? "disconnected" : health.data?.status || "checking...";
  const platformList = platforms.data || [];
  const stats = summary.data;

  function refresh() {
    health.reload();
    platforms.reload();
    summary.reload();
    topOpps.reload();
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Dashboard</h1>
          <p>Affiliate Product Intelligence Platform · Shopee &amp; TikTok Shop</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={refresh} disabled={loading}>
          <RefreshCw size={16} className={loading ? "spin" : ""} /> Refresh
        </button>
      </header>

      <section className="welcome">
        <h2>Welcome to Affiliate Radar</h2>
        <p>Track products, capture historical snapshots, score opportunities, and plan affiliate campaigns.</p>
        <p className="note">
          All metrics come strictly from your local database. Demo products are
          clearly badged and separated from real tracked data.
        </p>
      </section>

      <section className="stats">
        <Link to="/products" className="stat-card stat-link">
          <ShoppingBag />
          <p>Tracked Products</p>
          <h2>{stats ? stats.total_products : "—"}</h2>
          {stats && (
            <small className="muted">
              {stats.real_products} real · {stats.demo_products} demo
            </small>
          )}
        </Link>
        <Link to="/trending" className="stat-card stat-link">
          <TrendingUp />
          <p>Trending / Emerging</p>
          <h2>{stats ? stats.trending_products : "—"}</h2>
          {stats && (
            <small className="muted">
              {stats.total_snapshots} snapshots ({stats.products_with_history} with 2+ pts)
            </small>
          )}
        </Link>
        <Link to="/opportunities" className="stat-card stat-link">
          <Flame />
          <p>Hot Opportunities</p>
          <h2>{stats ? stats.hot_opportunities : "—"}</h2>
          <small className="muted">Score ≥ 70 / 100</small>
        </Link>
        <div className="stat-card">
          <Database />
          <p>Marketplaces</p>
          <h2>{platformList.length}</h2>
        </div>
        <div className="stat-card">
          <Activity />
          <p>Backend Status</p>
          <h2 className={status === "healthy" ? "online" : "offline"}>{status}</h2>
        </div>
      </section>

      <section className="panel">
        <div className="section-header">
          <div>
            <h3>Top Product Opportunities</h3>
            <p className="muted small">Ranked by explainable 0–100 opportunity score.</p>
          </div>
          <Link to="/opportunities" className="btn btn-secondary btn-sm">
            View all
          </Link>
        </div>

        {topOpps.data?.items?.length ? (
          topOpps.data.items.map((item) => (
            <div className="platform" key={item.product_id}>
              <ProductThumb src={item.image_url} alt={item.product_name} size={42} />
              <div style={{ flex: 1, minWidth: 0 }}>
                <div className="name-line">
                  <Link to={`/products/${item.product_id}`}>
                    <strong>{item.product_name}</strong>
                  </Link>
                  {item.is_demo && <span className="demo-pill">DEMO</span>}
                </div>
                <small className="muted">
                  {item.platform_name} · {formatRupiah(item.current_price)} · Komisi {formatPercent(item.commission_rate)}
                </small>
              </div>
              <span className={`trend-pill trend-${item.trend_status}`}>
                {item.trend_status.replace("_", " ")}
              </span>
              <span className="score-badge">
                {Math.round(Number(item.total_score))}/100
              </span>
            </div>
          ))
        ) : (
          <p className="muted">
            <History size={15} style={{ verticalAlign: "middle", marginRight: 6 }} />
            No scored products yet. Add products to see ranked opportunities.
          </p>
        )}
      </section>

      <section className="panel">
        <h3>Registered Marketplaces</h3>
        {platformList.length ? (
          platformList.map((platform) => (
            <div className="platform" key={platform.id}>
              <ShoppingBag size={20} />
              <span>{platform.name}</span>
              <span className="badge">Registered</span>
            </div>
          ))
        ) : (
          <p className="muted">No marketplace data available.</p>
        )}
      </section>
    </>
  );
}
