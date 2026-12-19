import { BrowserRouter, Link, NavLink, Route, Routes } from "react-router-dom";

import DashboardPage from "./pages/DashboardPage";
import ProductDetailPage from "./pages/ProductDetailPage";
import ProductsPage from "./pages/ProductsPage";

import "./App.css";

const FUTURE_SECTIONS = [
  "Trending Radar",
  "Hot Opportunities",
  "Cross Platform",
  "Commission Analyzer",
  "Watchlist",
];

function Layout({ children }) {
  return (
    <div className="app">
      <aside className="sidebar">
        <h2 className="brand">Affiliate Radar</h2>
        <nav aria-label="Main">
          <NavLink to="/" end>Dashboard</NavLink>
          <NavLink to="/products">Products</NavLink>
          {FUTURE_SECTIONS.map((name) => (
            <span key={name} className="nav-disabled" aria-disabled="true" title="Coming in a later phase">
              {name} <small>Soon</small>
            </span>
          ))}
        </nav>
        <div className="sidebar-footer">Version 0.2.0</div>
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
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}
