import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  Bookmark,
  BookmarkCheck,
  ExternalLink,
  Lightbulb,
  Pencil,
  RefreshCw,
  SearchX,
  Trash2,
} from "lucide-react";

import CsvImportModal from "../components/CsvImportModal";
import DeleteProductDialog from "../components/DeleteProductDialog";
import ProductForm from "../components/ProductForm";
import ProductHistorySection from "../components/ProductHistorySection";
import ProductThumb from "../components/ProductThumb";
import ScoreBreakdownModal from "../components/ScoreBreakdownModal";
import SnapshotFormModal from "../components/SnapshotFormModal";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import { resolveMediaUrl } from "../services/api";
import {
  analyticsService,
  intelligenceService,
  platformService,
  productService,
  snapshotService,
} from "../services/productService";
import {
  EMPTY,
  formatDateTime,
  formatNumber,
  formatPercent,
  formatRating,
  formatRupiah,
  formatSourceLabel,
  textOrDash,
} from "../utils/format";

function SafeLink({ url, href }) {
  if (!url) return EMPTY;
  return (
    <a href={href || url} target="_blank" rel="noopener noreferrer" className="ext-link">
      {url} <ExternalLink size={14} aria-hidden="true" />
    </a>
  );
}

export default function ProductDetailPage() {
  const { productId } = useParams();
  const navigate = useNavigate();
  const product = useApi(() => productService.get(productId), `prod-${productId}`);
  const history = useApi(() => snapshotService.list(productId), `hist-${productId}`);
  const score = useApi(() => analyticsService.productScore(productId), `score-${productId}`);
  const angles = useApi(() => intelligenceService.contentAngles(productId), `angles-${productId}`);
  const watchlist = useApi(() => intelligenceService.watchlist(), "detail-watchlist");
  const platforms = useApi(() => platformService.list(), "platforms");
  const categories = useApi(() => productService.categories(), "categories");

  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [addingSnapshot, setAddingSnapshot] = useState(false);
  const [importingSnapshots, setImportingSnapshots] = useState(false);
  const [showBreakdown, setShowBreakdown] = useState(false);
  const [toast, setToast] = useState(null);
  const dismissToast = useCallback(() => setToast(null), []);

  const back = (
    <Link to="/products" className="back-link">
      <ArrowLeft size={16} /> Back to products
    </Link>
  );

  if (product.error) {
    const notFound = product.error.status === 404;
    return (
      <>
        {back}
        <div className="panel state-box" role="alert">
          {notFound ? <SearchX size={32} /> : <AlertCircle size={32} />}
          <h3>{notFound ? "Product not found" : "Could not load product"}</h3>
          <p>
            {notFound
              ? "It may have been deleted, or the link is wrong."
              : product.error.message}
          </p>
          {!notFound && (
            <button type="button" className="btn btn-secondary" onClick={product.reload}>
              <RefreshCw size={16} /> Try again
            </button>
          )}
        </div>
      </>
    );
  }

  if (!product.data || String(product.data.id) !== String(productId)) {
    return (
      <>
        {back}
        <div className="panel state-box" role="status">
          <RefreshCw size={28} className="spin" />
          <p>Loading product…</p>
        </div>
      </>
    );
  }

  const p = product.data;
  const watchEntry = (watchlist.data || []).find((w) => w.product_id === p.id);

  async function handleToggleWatch() {
    try {
      if (watchEntry) {
        await intelligenceService.removeWatchlist(watchEntry.id);
        setToast({ type: "success", message: "Removed from watchlist." });
      } else {
        await intelligenceService.addWatchlist({ product_id: p.id });
        setToast({ type: "success", message: "Added to watchlist." });
      }
      watchlist.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    }
  }

  async function handleSave(payload) {
    await productService.update(p.id, payload);
    setEditing(false);
    setToast({ type: "success", message: "Product updated." });
    product.reload();
    history.reload();
    analyticsService.recalculate(p.id).then(score.reload, () => {});
    categories.reload();
  }

  async function handleDelete() {
    await productService.remove(p.id);
    navigate("/products", {
      state: { toast: { type: "success", message: `"${p.product_name}" deleted.` } },
    });
  }

  async function handleAddSnapshot(payload) {
    await snapshotService.create(p.id, payload);
    setAddingSnapshot(false);
    setToast({ type: "success", message: "Snapshot recorded." });
    product.reload();
    history.reload();
    analyticsService.recalculate(p.id).then(score.reload, () => {});
  }

  async function handleDeleteSnapshot(snapshotId) {
    await snapshotService.remove(p.id, snapshotId);
    setToast({ type: "success", message: "Snapshot deleted." });
    history.reload();
    analyticsService.recalculate(p.id).then(score.reload, () => {});
  }

  function handleImported(result) {
    setImportingSnapshots(false);
    const parts = [
      `Imported ${result.created} snapshot${result.created === 1 ? "" : "s"}`,
    ];
    if (result.skipped_duplicates) {
      parts.push(`${result.skipped_duplicates} duplicate skipped`);
    }
    if (result.failed) parts.push(`${result.failed} invalid`);
    setToast({ type: "success", message: `${parts.join(", ")}.` });
    product.reload();
    history.reload();
    analyticsService.recalculate(p.id).then(score.reload, () => {});
  }

  const rows = [
    ["Marketplace", textOrDash(p.platform_name)],
    ["Category", textOrDash(p.category)],
    ["Brand", textOrDash(p.brand)],
    ["Price", formatRupiah(p.current_price)],
    ["Discount", formatPercent(p.discount_rate)],
    ["Commission rate", formatPercent(p.commission_rate)],
    ["Rating", formatRating(p.rating)],
    ["Total sold", formatNumber(p.total_sold)],
    ["Data source", formatSourceLabel(p.data_source)],
    ["Marketplace product ID", textOrDash(p.external_id)],
    ["Product URL", <SafeLink key="u" url={p.product_url} />],
    ["Image URL", <SafeLink key="i" url={p.image_url} href={resolveMediaUrl(p.image_url)} />],
    ["Added", formatDateTime(p.created_at)],
    ["Last updated", formatDateTime(p.updated_at)],
  ];

  return (
    <>
      {back}

      <header className="topbar detail-header">
        <div className="detail-title">
          <ProductThumb src={p.image_url} alt={p.product_name} size={88} />
          <div>
            <h1>{p.product_name}</h1>
            <p className="tag-row">
              <span className={`platform-tag platform-${p.platform_id}`}>{p.platform_name}</span>
              <span className={`source-pill source-${p.data_source}`}>
                {formatSourceLabel(p.data_source)}
              </span>
              {p.is_demo && <span className="demo-pill">DEMO DATA</span>}
            </p>
          </div>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleToggleWatch}
          >
            {watchEntry ? <BookmarkCheck size={16} /> : <Bookmark size={16} />}
            {watchEntry ? "Watching" : "Watch"}
          </button>
          <button type="button" className="btn btn-secondary" onClick={() => setEditing(true)} disabled={!platforms.data}>
            <Pencil size={16} /> Edit
          </button>
          <button type="button" className="btn btn-danger" onClick={() => setDeleting(true)}>
            <Trash2 size={16} /> Delete
          </button>
        </div>
      </header>

      <section className="panel">
        <h3>Product details</h3>
        <dl className="detail-list">
          {rows.map(([label, value]) => (
            <div key={label}>
              <dt>{label}</dt>
              <dd>{value}</dd>
            </div>
          ))}
        </dl>
      </section>

      {score.data && (
        <section className="panel">
          <div className="section-header">
            <div>
              <h3>Opportunity Score &amp; Trend</h3>
              <p className="muted small">{score.data.breakdown.trend_explanation}</p>
            </div>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => setShowBreakdown(true)}
            >
              View full breakdown
            </button>
          </div>
          <div className="delta-strip">
            <div className="delta-card">
              <span>Opportunity Score</span>
              <strong>{Math.round(Number(score.data.total_score))} / 100</strong>
            </div>
            <div className="delta-card">
              <span>Trend Status</span>
              <strong>
                <span className={`trend-pill trend-${score.data.trend_status}`}>
                  {score.data.trend_status.replace("_", " ")}
                </span>
              </strong>
            </div>
            <div className="delta-card">
              <span>Daily Velocity</span>
              <strong>
                {score.data.daily_sales_velocity !== null
                  ? `${Number(score.data.daily_sales_velocity).toLocaleString("id-ID")} /hari`
                  : EMPTY}
              </strong>
            </div>
            <div className="delta-card">
              <span>Data Completeness</span>
              <strong>{Math.round(Number(score.data.data_completeness))}%</strong>
            </div>
          </div>
        </section>
      )}

      <ProductHistorySection
        history={history.data}
        loading={history.loading}
        error={history.error}
        onReload={history.reload}
        onAddClick={() => setAddingSnapshot(true)}
        onImportClick={() => setImportingSnapshots(true)}
        onDeleteSnapshot={handleDeleteSnapshot}
      />

      {angles.data?.angles?.length > 0 && (
        <section className="panel">
          <h3>
            <Lightbulb size={18} style={{ verticalAlign: "middle", marginRight: 6, color: "#f97316" }} />
            Recommended Content Angles
          </h3>
          <div className="angle-list">
            {angles.data.angles.map((a, idx) => (
              <div key={idx} className="angle-card">
                <strong>{a.angle}</strong>
                <p style={{ margin: "4px 0" }}>{a.suggestion}</p>
                <small className="muted">Basis: {a.basis}</small>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="panel">
        <h3>Description / notes</h3>
        <p className={p.description ? "pre-wrap" : "muted"}>{p.description || "Not provided."}</p>
      </section>

      <p className="muted small">
        {p.is_demo
          ? "This is labelled demo/sample data for testing, not live marketplace data."
          : "Product values and snapshots are recorded from user-provided observations until an authorized marketplace API is connected."}
      </p>

      {editing && (
        <ProductForm
          product={p}
          platforms={platforms.data || []}
          categories={categories.data || []}
          onSubmit={handleSave}
          onClose={() => setEditing(false)}
        />
      )}
      {addingSnapshot && (
        <SnapshotFormModal
          product={p}
          onSubmit={handleAddSnapshot}
          onClose={() => setAddingSnapshot(false)}
        />
      )}
      {importingSnapshots && (
        <CsvImportModal
          defaultTab="snapshots"
          onImported={handleImported}
          onClose={() => setImportingSnapshots(false)}
        />
      )}
      {showBreakdown && score.data && (
        <ScoreBreakdownModal
          item={score.data}
          onClose={() => setShowBreakdown(false)}
        />
      )}
      {deleting && (
        <DeleteProductDialog
          product={p}
          onCancel={() => setDeleting(false)}
          onConfirm={handleDelete}
        />
      )}
      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
