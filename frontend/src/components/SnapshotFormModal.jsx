import { useId, useState } from "react";
import { Save } from "lucide-react";

import Modal from "./Modal";
import { toLocalDateTimeInput } from "../utils/format";

const decimalPattern = (places) => new RegExp(`^\\d+(\\.\\d{1,${places}})?$`);

function validate(values) {
  const e = {};
  const hasMetric = [
    values.price,
    values.original_price,
    values.discount_rate,
    values.total_sold,
    values.commission_rate,
    values.rating,
    values.review_count,
  ].some((v) => v.trim() !== "");

  if (!hasMetric) {
    e._form = "Enter at least one metric (price, sold, commission, rating, discount, or reviews).";
  }

  for (const field of ["price", "original_price"]) {
    const v = values[field].trim();
    if (v && !decimalPattern(2).test(v)) {
      e[field] = "Enter a number ≥ 0 with up to 2 decimals.";
    }
  }

  const disc = values.discount_rate.trim();
  if (disc && (!decimalPattern(2).test(disc) || Number(disc) > 100)) {
    e.discount_rate = "Enter a percentage between 0 and 100.";
  }

  const comm = values.commission_rate.trim();
  if (comm && (!decimalPattern(4).test(comm) || Number(comm) > 100)) {
    e.commission_rate = "Enter a percentage between 0 and 100.";
  }

  const rat = values.rating.trim();
  if (rat && (!decimalPattern(2).test(rat) || Number(rat) > 5)) {
    e.rating = "Enter a rating between 0 and 5.";
  }

  for (const field of ["total_sold", "review_count"]) {
    const v = values[field].trim();
    if (v && !/^\d+$/.test(v)) e[field] = "Enter a whole number ≥ 0.";
  }

  return e;
}

/** Modal to record a new timestamped snapshot for a product. */
export default function SnapshotFormModal({ product, prefill, onSubmit, onClose }) {
  const uid = useId();
  const [values, setValues] = useState(() => ({
    captured_at: toLocalDateTimeInput(),
    price: prefill?.price || "",
    original_price: "",
    discount_rate: prefill?.discount_rate || "",
    total_sold: prefill?.total_sold || "",
    commission_rate: prefill?.commission_rate || "",
    rating: prefill?.rating || "",
    review_count: "",
    source: product.is_demo ? "demo" : "manual",
    notes: prefill ? "Quick-Fill observation" : "",
    sync_product: true,
  }));
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);

  const id = (f) => `${uid}-${f}`;

  function set(field, val) {
    setValues((v) => ({ ...v, [field]: val }));
    if (errors[field]) setErrors((e) => ({ ...e, [field]: undefined }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (saving) return;

    const found = validate(values);
    setErrors(found);
    setFormError(found._form || "");
    if (Object.keys(found).length) return;

    const payload = {
      source: values.source,
      sync_product: values.sync_product,
    };
    if (values.captured_at) payload.captured_at = values.captured_at;
    for (const f of ["price", "original_price", "discount_rate", "commission_rate", "rating", "notes"]) {
      if (values[f].trim() !== "") payload[f] = values[f].trim();
    }
    for (const f of ["total_sold", "review_count"]) {
      if (values[f].trim() !== "") payload[f] = Number(values[f].trim());
    }

    setSaving(true);
    try {
      await onSubmit(payload);
    } catch (err) {
      setErrors(err.fieldErrors || {});
      setFormError(err.message || "Could not save snapshot.");
      setSaving(false);
    }
  }

  return (
    <Modal title="Record snapshot" onClose={onClose} size="lg" busy={saving}>
      <form onSubmit={handleSubmit} noValidate>
        <div className="modal-body">
          <p className="form-note">
            {prefill ? (
              <>
                <strong>Product already saved!</strong> Recording a fresh snapshot for{" "}
                <strong>{product.product_name}</strong> so you can track price &amp; sales trends.
              </>
            ) : (
              <>
                Record observed values for <strong>{product.product_name}</strong> at a
                specific date &amp; time. Leave unknown fields blank — they will stay empty
                instead of 0.
              </>
            )}
          </p>
          {formError && <p className="form-error" role="alert">{formError}</p>}

          <div className="form-grid">
            <div className={`form-field ${errors.captured_at ? "has-error" : ""}`}>
              <label htmlFor={id("captured_at")}>Captured at</label>
              <input
                id={id("captured_at")}
                type="datetime-local"
                value={values.captured_at}
                onChange={(e) => set("captured_at", e.target.value)}
                disabled={saving}
                data-autofocus
              />
              {errors.captured_at && <p className="field-error">{errors.captured_at}</p>}
            </div>

            <div className="form-field">
              <label htmlFor={id("source")}>Data source</label>
              <select
                id={id("source")}
                value={values.source}
                onChange={(e) => set("source", e.target.value)}
                disabled={saving}
              >
                <option value="manual">Manual observation</option>
                <option value="csv_import">CSV / Spreadsheet</option>
                <option value="demo">Demo / Sample data</option>
              </select>
            </div>

            <div className={`form-field ${errors.price ? "has-error" : ""}`}>
              <label htmlFor={id("price")}>Price (Rp)</label>
              <input
                id={id("price")}
                inputMode="decimal"
                placeholder="Leave blank if unknown"
                value={values.price}
                onChange={(e) => set("price", e.target.value)}
                disabled={saving}
              />
              {errors.price && <p className="field-error">{errors.price}</p>}
            </div>

            <div className={`form-field ${errors.original_price ? "has-error" : ""}`}>
              <label htmlFor={id("original_price")}>Original price before discount (Rp)</label>
              <input
                id={id("original_price")}
                inputMode="decimal"
                placeholder="Optional"
                value={values.original_price}
                onChange={(e) => set("original_price", e.target.value)}
                disabled={saving}
              />
              {errors.original_price && <p className="field-error">{errors.original_price}</p>}
            </div>

            <div className={`form-field ${errors.discount_rate ? "has-error" : ""}`}>
              <label htmlFor={id("discount_rate")}>Discount (%)</label>
              <input
                id={id("discount_rate")}
                inputMode="decimal"
                placeholder="0 – 100"
                value={values.discount_rate}
                onChange={(e) => set("discount_rate", e.target.value)}
                disabled={saving}
              />
              {errors.discount_rate && <p className="field-error">{errors.discount_rate}</p>}
            </div>

            <div className={`form-field ${errors.total_sold ? "has-error" : ""}`}>
              <label htmlFor={id("total_sold")}>Total sold</label>
              <input
                id={id("total_sold")}
                inputMode="numeric"
                placeholder="Only if reliably observed"
                value={values.total_sold}
                onChange={(e) => set("total_sold", e.target.value)}
                disabled={saving}
              />
              {errors.total_sold && <p className="field-error">{errors.total_sold}</p>}
            </div>

            <div className={`form-field ${errors.commission_rate ? "has-error" : ""}`}>
              <label htmlFor={id("commission_rate")}>Commission (%)</label>
              <input
                id={id("commission_rate")}
                inputMode="decimal"
                placeholder="0 – 100"
                value={values.commission_rate}
                onChange={(e) => set("commission_rate", e.target.value)}
                disabled={saving}
              />
              {errors.commission_rate && <p className="field-error">{errors.commission_rate}</p>}
            </div>

            <div className={`form-field ${errors.rating ? "has-error" : ""}`}>
              <label htmlFor={id("rating")}>Rating</label>
              <input
                id={id("rating")}
                inputMode="decimal"
                placeholder="0 – 5"
                value={values.rating}
                onChange={(e) => set("rating", e.target.value)}
                disabled={saving}
              />
              {errors.rating && <p className="field-error">{errors.rating}</p>}
            </div>

            <div className={`form-field ${errors.review_count ? "has-error" : ""}`}>
              <label htmlFor={id("review_count")}>Review count</label>
              <input
                id={id("review_count")}
                inputMode="numeric"
                placeholder="Optional"
                value={values.review_count}
                onChange={(e) => set("review_count", e.target.value)}
                disabled={saving}
              />
              {errors.review_count && <p className="field-error">{errors.review_count}</p>}
            </div>

            <div className="form-field span-2">
              <label htmlFor={id("notes")}>Notes</label>
              <input
                id={id("notes")}
                placeholder="e.g. Flash sale 12.12, checked on Shopee Affiliate Center"
                value={values.notes}
                onChange={(e) => set("notes", e.target.value)}
                disabled={saving}
              />
            </div>

            <div className="span-2">
              <label className="checkbox-field">
                <input
                  type="checkbox"
                  checked={values.sync_product}
                  onChange={(e) => set("sync_product", e.target.checked)}
                  disabled={saving}
                />
                <span>Also update this product&apos;s current values if this is the newest snapshot</span>
              </label>
            </div>
          </div>
        </div>

        <div className="modal-footer">
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            <Save size={16} />
            {saving ? "Saving..." : "Save snapshot"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
