import { useCallback, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  ExternalLink,
  Pencil,
  RefreshCw,
  SearchX,
  Trash2,
} from "lucide-react";

import DeleteProductDialog from "../components/DeleteProductDialog";
import ProductForm from "../components/ProductForm";
import ProductThumb from "../components/ProductThumb";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import { resolveMediaUrl } from "../services/api";
import { platformService, productService } from "../services/productService";
import {
  EMPTY,
  formatDateTime,
  formatNumber,
  formatPercent,
  formatRating,
  formatRupiah,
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
  const product = useApi(() => productService.get(productId), productId);
  const platforms = useApi(() => platformService.list(), "platforms");
  const categories = useApi(() => productService.categories(), "categories");

  const [editing, setEditing] = useState(false);
  const [deleting, setDeleting] = useState(false);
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

  async function handleSave(payload) {
    await productService.update(p.id, payload);
    setEditing(false);
    setToast({ type: "success", message: "Product updated." });
    product.reload();
    categories.reload();
  }

  async function handleDelete() {
    await productService.remove(p.id);
    navigate("/products", {
      state: { toast: { type: "success", message: `"${p.product_name}" deleted.` } },
    });
  }

  const rows = [
    ["Marketplace", textOrDash(p.platform_name)],
    ["Category", textOrDash(p.category)],
    ["Brand", textOrDash(p.brand)],
    ["Price", formatRupiah(p.current_price)],
    ["Commission rate", formatPercent(p.commission_rate)],
    ["Rating", formatRating(p.rating)],
    ["Total sold", formatNumber(p.total_sold)],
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
            <p>
              <span className={`platform-tag platform-${p.platform_id}`}>{p.platform_name}</span>
              <span className="source-tag">Manually entered</span>
            </p>
          </div>
        </div>
        <div className="header-actions">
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

      <section className="panel">
        <h3>Description / notes</h3>
        <p className={p.description ? "pre-wrap" : "muted"}>{p.description || "Not provided."}</p>
      </section>

      <p className="muted small">
        These values were entered manually and are not live marketplace data.
        Price history and trends arrive in a later phase.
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
