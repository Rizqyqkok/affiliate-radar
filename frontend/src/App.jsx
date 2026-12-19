import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";

import AlertsPage from "./pages/AlertsPage";
import CommissionAnalyzerPage from "./pages/CommissionAnalyzerPage";
import CrossPlatformPage from "./pages/CrossPlatformPage";
import DashboardPage from "./pages/DashboardPage";
import HotOpportunitiesPage from "./pages/HotOpportunitiesPage";
import PerformancePage from "./pages/PerformancePage";
import ProductDetailPage from "./pages/ProductDetailPage";
import ProductsPage from "./pages/ProductsPage";
import SettingsPage from "./pages/SettingsPage";
import TrendingRadarPage from "./pages/TrendingRadarPage";
import WatchlistPage from "./pages/WatchlistPage";

import "./App.css";

function Layout({ children }) {
  return (
    <div className="app">
      <aside className="sidebar">
        <h2 className="brand">Affiliate Radar</h2>
        <nav aria-label="Main">
          <NavLink to="/" end>Dashboard</NavLink>
          <NavLink to="/products">Products</NavLink>
          <NavLink to="/trending">Trending Radar</NavLink>
          <NavLink to="/opportunities">Hot Opportunities</NavLink>
          <NavLink to="/cross-platform">Cross Platform</NavLink>
          <NavLink to="/commission">Commission Analyzer</NavLink>
          <NavLink to="/watchlist">Watchlist</NavLink>
          <NavLink to="/alerts">Alerts</NavLink>
          <NavLink to="/performance">Performance</NavLink>
          <NavLink to="/settings">Settings</NavLink>
        </nav>
        <div className="sidebar-footer">Version 1.0.0</div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}

function NotFound() {
  return (
    <div className="panel state-box">
      <h3>Page not found</h3>
      <Link to="/" className="btn btn-secondary">Go to dashboard</Link>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/products" element={<ProductsPage />} />
          <Route path="/products/:productId" element={<ProductDetailPage />} />
          <Route path="/trending" element={<TrendingRadarPage />} />
          <Route path="/opportunities" element={<HotOpportunitiesPage />} />
          <Route path="/cross-platform" element={<CrossPlatformPage />} />
          <Route path="/commission" element={<CommissionAnalyzerPage />} />
          <Route path="/watchlist" element={<WatchlistPage />} />
          <Route path="/alerts" element={<AlertsPage />} />
          <Route path="/performance" element={<PerformancePage />} />
          <Route path="/settings" element={<SettingsPage />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
