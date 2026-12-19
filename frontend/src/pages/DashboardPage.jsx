import { Link } from "react-router-dom";
import { Activity, Database, RefreshCw, ShoppingBag, TrendingUp } from "lucide-react";

import { useApi } from "../hooks/useApi";
import { platformService, productService, systemService } from "../services/productService";

export default function DashboardPage() {
  const health = useApi(() => systemService.health(), "health");
  const platforms = useApi(() => platformService.list(), "platforms");
  const products = useApi(() => productService.list({ page_size: 1 }), "product-count");

  const loading = health.loading || platforms.loading || products.loading;
  const status = health.error ? "disconnected" : health.data?.status || "checking...";
  const platformList = platforms.data || [];

  function refresh() {
    health.reload();
    platforms.reload();
    products.reload();
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Dashboard</h1>
          <p>Affiliate Product Intelligence Platform</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={refresh} disabled={loading}>
          <RefreshCw size={16} className={loading ? "spin" : ""} /> Refresh
        </button>
      </header>

      <section className="welcome">
        <h2>Welcome to Affiliate Radar</h2>
        <p>Discover trending products and find your next affiliate opportunity.</p>
        <p className="note">
          No marketplace data source is connected yet. Product counts only
          include products you added manually.
        </p>
      </section>

      <section className="stats">
        <Link to="/products" className="stat-card stat-link">
          <ShoppingBag />
          <p>Tracked Products</p>
          <h2>{products.data ? products.data.total : "—"}</h2>
        </Link>
        <div className="stat-card">
          <TrendingUp />
          <p>Trending Products</p>
          <h2>—</h2>
          <small className="muted">Needs price/sales history (Phase 3)</small>
        </div>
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
