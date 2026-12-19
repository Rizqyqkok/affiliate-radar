import { useState } from "react";
import { Calculator } from "lucide-react";

import { useApi } from "../hooks/useApi";
import { analyticsService, productService } from "../services/productService";
import { formatNumber, formatPercent, formatRupiah } from "../utils/format";

export default function CommissionAnalyzerPage() {
  const products = useApi(
    () => productService.list({ page_size: 100, sort_by: "commission_rate", sort_order: "desc" }),
    "commission-products",
  );

  const [selectedProductId, setSelectedProductId] = useState("");
  const [clicks, setClicks] = useState("10000");
  const [cvr, setCvr] = useState("2");
  const [aov, setAov] = useState("100000");
  const [commission, setCommission] = useState("10");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [calculating, setCalculating] = useState(false);

  function handleSelectProduct(pid) {
    setSelectedProductId(pid);
    const chosen = (products.data?.items || []).find((p) => String(p.id) === pid);
    if (!chosen) return;
    if (chosen.current_price !== null) setAov(String(Number(chosen.current_price)));
    if (chosen.commission_rate !== null) setCommission(String(Number(chosen.commission_rate)));
  }

  async function handleCalculate(e) {
    e.preventDefault();
    setCalculating(true);
    setError("");
    try {
      const res = await analyticsService.estimateRevenue({
        clicks: Number(clicks) || 0,
        conversion_rate_pct: cvr || "0",
        aov: aov || "0",
        commission_rate_pct: commission || "0",
      });
      setResult(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setCalculating(false);
    }
  }

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Commission &amp; Revenue Analyzer</h1>
          <p>Project potential affiliate earnings using Revenue = Clicks × CVR × AOV × Commission.</p>
        </div>
      </header>

      <section className="panel">
        <form onSubmit={handleCalculate}>
          <div className="form-grid">
            <div className="form-field span-2">
              <label htmlFor="prefill-product">Pre-fill price &amp; commission from a saved product (optional)</label>
              <select
                id="prefill-product"
                value={selectedProductId}
                onChange={(e) => handleSelectProduct(e.target.value)}
              >
                <option value="">Manual input…</option>
                {(products.data?.items || []).map((p) => (
                  <option key={p.id} value={String(p.id)}>
                    {p.product_name} ({p.platform_name}) — {formatRupiah(p.current_price)} · {formatPercent(p.commission_rate)}
                  </option>
                ))}
              </select>
            </div>

            <div className="form-field">
              <label htmlFor="calc-clicks">Affiliate clicks</label>
              <input
                id="calc-clicks"
                type="number"
                min="0"
                value={clicks}
                onChange={(e) => setClicks(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label htmlFor="calc-cvr">Estimated conversion rate (%)</label>
              <input
                id="calc-cvr"
                type="number"
                min="0"
                max="100"
                step="0.1"
                value={cvr}
                onChange={(e) => setCvr(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label htmlFor="calc-aov">Average order value / price (Rp)</label>
              <input
                id="calc-aov"
                type="number"
                min="0"
                value={aov}
                onChange={(e) => setAov(e.target.value)}
              />
            </div>

            <div className="form-field">
              <label htmlFor="calc-comm">Affiliate commission (%)</label>
              <input
                id="calc-comm"
                type="number"
                min="0"
                max="100"
                step="0.1"
                value={commission}
                onChange={(e) => setCommission(e.target.value)}
              />
            </div>
          </div>

          {error && <p className="form-error" role="alert">{error}</p>}

          <div className="calc-actions">
            <button type="submit" className="btn btn-primary" disabled={calculating}>
              <Calculator size={16} />
              {calculating ? "Calculating..." : "Calculate projection"}
            </button>
          </div>
        </form>
      </section>

      {result && (
        <section className="panel">
          <div className="section-header">
            <h3>Projected Earnings</h3>
            <span className="demo-pill">PROJECTION ONLY</span>
          </div>

          <div className="delta-strip">
            <div className="delta-card">
              <span>Estimated Commission</span>
              <strong className="online">{formatRupiah(result.estimated_commission)}</strong>
            </div>
            <div className="delta-card">
              <span>Estimated Orders</span>
              <strong>{formatNumber(result.estimated_orders)}</strong>
            </div>
            <div className="delta-card">
              <span>Estimated GMV</span>
              <strong>{formatRupiah(result.estimated_gmv)}</strong>
            </div>
            <div className="delta-card">
              <span>Earnings / Click (EPC)</span>
              <strong>{formatRupiah(result.earnings_per_click)}</strong>
            </div>
          </div>

          <div className="table-wrap history-table-wrap">
            <table className="history-table">
              <thead>
                <tr>
                  <th scope="col">Scenario</th>
                  <th scope="col" className="num">CVR</th>
                  <th scope="col" className="num">Est. Orders</th>
                  <th scope="col" className="num">Est. GMV</th>
                  <th scope="col" className="num">Est. Commission</th>
                </tr>
              </thead>
              <tbody>
                {result.scenarios.map((sc) => (
                  <tr key={sc.label}>
                    <td><strong>{sc.label}</strong></td>
                    <td className="num">{formatPercent(sc.conversion_rate_pct)}</td>
                    <td className="num">{formatNumber(sc.estimated_orders)}</td>
                    <td className="num">{formatRupiah(sc.estimated_gmv)}</td>
                    <td className="num"><strong>{formatRupiah(sc.estimated_commission)}</strong></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <p className="warn-note" style={{ marginTop: 16 }}>
            {result.disclaimer}
          </p>
        </section>
      )}
    </>
  );
}
