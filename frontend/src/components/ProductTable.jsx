import { Link } from "react-router-dom";
import { Eye, Pencil, Trash2 } from "lucide-react";

import ProductThumb from "./ProductThumb";
import {
  formatDate,
  formatNumber,
  formatPercent,
  formatRating,
  formatRupiah,
  textOrDash,
} from "../utils/format";

/** Table on desktop; each row turns into a card on mobile (see CSS). */
export default function ProductTable({ products, onEdit, onDelete }) {
  return (
    <div className="table-wrap">
      <table className="product-table">
        <thead>
          <tr>
            <th scope="col"><span className="sr-only">Image</span></th>
            <th scope="col">Product</th>
            <th scope="col">Marketplace</th>
            <th scope="col">Category</th>
            <th scope="col" className="num">Price</th>
            <th scope="col" className="num">Commission</th>
            <th scope="col" className="num">Sold</th>
            <th scope="col" className="num">Rating</th>
            <th scope="col">Added</th>
            <th scope="col" className="actions-col">Actions</th>
          </tr>
        </thead>
        <tbody>
          {products.map((p) => (
            <tr key={p.id}>
              <td className="thumb-cell">
                <ProductThumb src={p.image_url} alt={p.product_name} />
              </td>
              <td data-label="Product" className="name-cell">
                <div className="name-line">
                  <Link to={`/products/${p.id}`}>{p.product_name}</Link>
                  {p.is_demo && <span className="demo-pill">DEMO</span>}
                </div>
                {p.brand && <small className="muted">{p.brand}</small>}
              </td>
              <td data-label="Marketplace">
                <span className={`platform-tag platform-${p.platform_id}`}>
                  {textOrDash(p.platform_name)}
                </span>
              </td>
              <td data-label="Category">{textOrDash(p.category)}</td>
              <td data-label="Price" className="num">
                {formatRupiah(p.current_price)}
                {p.discount_rate !== null && Number(p.discount_rate) > 0 && (
                  <span className="discount-pill">-{Number(p.discount_rate)}%</span>
                )}
              </td>
              <td data-label="Commission" className="num">{formatPercent(p.commission_rate)}</td>
              <td data-label="Sold" className="num">{formatNumber(p.total_sold)}</td>
              <td data-label="Rating" className="num">{formatRating(p.rating)}</td>
              <td data-label="Added">{formatDate(p.created_at)}</td>
              <td className="actions-cell">
                <Link
                  to={`/products/${p.id}`}
                  className="icon-btn"
                  aria-label={`View ${p.product_name}`}
                  title="View"
                >
                  <Eye size={16} />
                </Link>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => onEdit(p)}
                  aria-label={`Edit ${p.product_name}`}
                  title="Edit"
                >
                  <Pencil size={16} />
                </button>
                <button
                  type="button"
                  className="icon-btn icon-btn-danger"
                  onClick={() => onDelete(p)}
                  aria-label={`Delete ${p.product_name}`}
                  title="Delete"
                >
                  <Trash2 size={16} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
