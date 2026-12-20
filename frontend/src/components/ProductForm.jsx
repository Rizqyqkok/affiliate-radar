import { useId, useMemo, useState } from "react";
import { ImagePlus, Save, Trash2 } from "lucide-react";

import Modal from "./Modal";
import ProductThumb from "./ProductThumb";
import { useApi } from "../hooks/useApi";
import { productService } from "../services/productService";

const FIELDS = [
  "product_name", "platform_id", "product_url", "image_url", "brand",
  "category", "description", "current_price", "discount_rate",
  "commission_rate", "rating", "total_sold", "is_demo",
];

const DECIMAL_FIELDS = ["current_price", "discount_rate", "commission_rate", "rating"];

// API value -> text for the input ("7.5000" -> "7.5", null -> "")
function toFormValues(product) {
  const values = {};
  for (const field of FIELDS) {
    const v = product?.[field];
    if (field === "is_demo") values[field] = Boolean(v);
    else if (v === null || v === undefined) values[field] = "";
    else if (DECIMAL_FIELDS.includes(field)) values[field] = String(Number(v));
    else values[field] = String(v);
  }
  return values;
}

// Text from the input -> value for the API ("" -> null)
function toApiValue(field, val) {
  if (field === "is_demo") return Boolean(val);
  const v = val.trim();
  if (v === "") return null;
  if (field === "platform_id" || field === "total_sold") return Number(v);
  return v; // decimals are sent as strings so nothing is rounded
}

const decimalPattern = (places) => new RegExp(`^\\d+(\\.\\d{1,${places}})?$`);

function validate(values) {
  const e = {};
  const name = values.product_name.trim();
  if (!name) e.product_name = "Product name is required.";
  else if (name.length > 500) e.product_name = "Maximum 500 characters.";

  if (!values.platform_id) e.platform_id = "Choose a marketplace.";

  const productUrl = values.product_url.trim();
  if (productUrl && !/^https?:\/\//i.test(productUrl)) {
    e.product_url = "Must start with http:// or https://";
  }

  const imageUrl = values.image_url.trim();
  if (
    imageUrl &&
    !/^https?:\/\//i.test(imageUrl) &&
    !imageUrl.startsWith("/uploads/products/") &&
    !imageUrl.startsWith("/static/demo/")
  ) {
    e.image_url = "Must start with http://, https://, or be an uploaded image.";
  }
  for (const f of ["brand", "category"]) {
    if (values[f].trim().length > 150) e[f] = "Maximum 150 characters.";
  }

  const price = values.current_price.trim();
  if (price && !decimalPattern(2).test(price))
    e.current_price = "Enter a number ≥ 0 with up to 2 decimals (e.g. 149000).";

  const discount = values.discount_rate.trim();
  if (discount) {
    if (!decimalPattern(2).test(discount) || Number(discount) > 100)
      e.discount_rate = "Enter a percentage between 0 and 100.";
  }

  const commission = values.commission_rate.trim();
  if (commission) {
    if (!decimalPattern(4).test(commission) || Number(commission) > 100)
      e.commission_rate = "Enter a percentage between 0 and 100.";
  }

  const rating = values.rating.trim();
  if (rating) {
    if (!decimalPattern(2).test(rating) || Number(rating) > 5)
      e.rating = "Enter a rating between 0 and 5.";
  }

  const sold = values.total_sold.trim();
  if (sold && !/^\d+$/.test(sold)) e.total_sold = "Enter a whole number ≥ 0.";

  return e;
}

function Field({ id, label, error, hint, required, children }) {
  return (
    <div className={`form-field ${error ? "has-error" : ""}`}>
      <label htmlFor={id}>
        {label} {required && <span className="required" aria-hidden="true">*</span>}
      </label>
      {children}
      {error ? (
        <p className="field-error" id={`${id}-error`} role="alert">{error}</p>
      ) : (
        hint && <p className="field-hint" id={`${id}-hint`}>{hint}</p>
      )}
    </div>
  );
}

/**
 * Add / edit product form (modal).
 * - create: sends every filled field
 * - edit:   sends ONLY the fields that changed (PATCH)
 */
export default function ProductForm({
  product,
  prefill,
  platforms,
  categories = [],
  onSubmit,
  onClose,
}) {
  const isEdit = Boolean(product);
  const uid = useId();
  const [initial] = useState(() => toFormValues(product || prefill));
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState("");
  const [saving, setSaving] = useState(false);
  const [uploadingImage, setUploadingImage] = useState(false);

  const busy = saving || uploadingImage;
  const id = (f) => `${uid}-${f}`;
  const presetRes = useApi(() => productService.presetCategories(), "preset-categories");
  const presetCategories = useMemo(() => presetRes.data || [], [presetRes.data]);
  const allCategories = useMemo(() => {
    const seen = new Set();
    const out = [];
    for (const c of [...presetCategories, ...categories]) {
      const key = c.toLowerCase();
      if (!seen.has(key)) {
        seen.add(key);
        out.push(c);
      }
    }
    return out;
  }, [presetCategories, categories]);

  function set(field, value) {
    setValues((v) => ({ ...v, [field]: value }));
    if (errors[field]) setErrors((e) => ({ ...e, [field]: undefined }));
  }

  async function handleImageUpload(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;

    setUploadingImage(true);
    setErrors((e) => ({ ...e, image_url: undefined }));
    try {
      const { image_url } = await productService.uploadImage(file);
      set("image_url", image_url);
    } catch (err) {
      setErrors((e) => ({ ...e, image_url: err.message || "Image upload failed." }));
    } finally {
      setUploadingImage(false);
    }
  }

  function input(field, props = {}) {
    return {
      id: id(field),
      name: field,
      value: values[field],
      onChange: (e) => set(field, e.target.value),
      "aria-invalid": errors[field] ? "true" : undefined,
      "aria-describedby": errors[field] ? `${id(field)}-error` : `${id(field)}-hint`,
      disabled: busy,
      ...props,
    };
  }

  async function handleSubmit(event) {
    event.preventDefault();
    if (busy) return;

    const found = validate(values);
    setErrors(found);
    setFormError("");
    if (Object.keys(found).length) {
      document.getElementById(id(Object.keys(found)[0]))?.focus();
      return;
    }

    const payload = {};
    for (const field of FIELDS) {
      if (field === "is_demo") {
        if (isEdit && values.is_demo === initial.is_demo) continue;
        if (!isEdit && !values.is_demo) continue;
        payload.is_demo = values.is_demo;
        continue;
      }
      if (isEdit && values[field].trim() === initial[field].trim()) continue;
      const value = toApiValue(field, values[field]);
      if (!isEdit && value === null) continue;
      payload[field] = value;
    }

    if (isEdit && Object.keys(payload).length === 0) {
      setFormError("Nothing changed.");
      return;
    }

    setSaving(true);
    try {
      await onSubmit(payload);
    } catch (err) {
      setErrors(err.fieldErrors || {});
      setFormError(err.message || "Saving failed.");
      setSaving(false);
    }
  }

  const listId = `${uid}-categories`;

  return (
    <Modal
      title={isEdit ? "Edit product" : "Add product"}
      onClose={onClose}
      size="lg"
      busy={busy}
    >
      <form onSubmit={handleSubmit} noValidate>
        <div className="modal-body">
          <p className="form-note">
            {prefill
              ? "Pre-filled from your Quick-Fill bookmarklet. Please verify every value (especially commission %) before saving."
              : "Values are entered manually by you. They are not live marketplace data."}
          </p>
          {formError && <p className="form-error" role="alert">{formError}</p>}

          <div className="form-grid">
            <div className="span-2">
              <Field id={id("product_name")} label="Product name" error={errors.product_name} required>
                <input {...input("product_name", { maxLength: 500, autoComplete: "off" })} />
              </Field>
            </div>

            <Field id={id("platform_id")} label="Marketplace" error={errors.platform_id} required>
              <select {...input("platform_id")}>
                <option value="">Choose marketplace…</option>
                {platforms.map((p) => (
                  <option key={p.id} value={String(p.id)}>{p.name}</option>
                ))}
              </select>
            </Field>

            <Field id={id("category")} label="Category" error={errors.category} hint="Pilih preset OOTD Hijab Modern di bawah atau ketik kategori baru.">
              <input {...input("category", { list: listId, maxLength: 150, autoComplete: "off", placeholder: "e.g. Hijab Daily" })} />
              <datalist id={listId}>
                {allCategories.map((c) => <option key={c} value={c} />)}
              </datalist>
            </Field>

            {presetCategories.length > 0 && (
              <div className="span-2 preset-chips-wrap" aria-label="Quick category presets">
                <span className="muted small">Preset Daily OOTD Hijab Modern:</span>
                <div className="preset-chips">
                  {presetCategories.map((cat) => {
                    const active =
                      values.category.trim().toLowerCase() === cat.toLowerCase();
                    return (
                      <button
                        key={cat}
                        type="button"
                        className={`preset-chip ${active ? "active" : ""}`}
                        onClick={() => set("category", cat)}
                        disabled={busy}
                      >
                        {cat}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <Field id={id("brand")} label="Brand" error={errors.brand}>
              <input {...input("brand", { maxLength: 150 })} />
            </Field>

            <Field id={id("current_price")} label="Price (Rp)" error={errors.current_price} hint="e.g. 149000">
              <input {...input("current_price", { inputMode: "decimal", placeholder: "Not provided" })} />
            </Field>

            <Field id={id("discount_rate")} label="Discount (%)" error={errors.discount_rate} hint="0 – 100 (optional)">
              <input {...input("discount_rate", { inputMode: "decimal", placeholder: "Not provided" })} />
            </Field>

            <Field id={id("commission_rate")} label="Commission (%)" error={errors.commission_rate} hint="0 – 100">
              <input {...input("commission_rate", { inputMode: "decimal", placeholder: "Not provided" })} />
            </Field>

            <Field id={id("rating")} label="Rating" error={errors.rating} hint="0 – 5">
              <input {...input("rating", { inputMode: "decimal", placeholder: "Not provided" })} />
            </Field>

            <Field id={id("total_sold")} label="Total sold" error={errors.total_sold} hint="Only if you know it from a real source.">
              <input {...input("total_sold", { inputMode: "numeric", placeholder: "Unknown" })} />
            </Field>

            <div className="span-2">
              <Field id={id("product_url")} label="Product URL" error={errors.product_url}>
                <input {...input("product_url", { type: "url", placeholder: "https://…" })} />
              </Field>
            </div>

            <div className="span-2">
              <Field
                id={id("image_url")}
                label="Product image"
                error={errors.image_url}
                hint="Upload JPG, PNG, WebP, or GIF (max 3 MB) — or paste an image link."
              >
                <div className="image-picker">
                  <ProductThumb
                    src={values.image_url.trim()}
                    alt={values.product_name || "Product preview"}
                    size={72}
                  />
                  <div className="image-picker-controls">
                    <div className="image-picker-actions">
                      <label htmlFor={`${uid}-image-file`} className={`btn btn-secondary btn-sm ${busy ? "is-disabled" : ""}`}>
                        <ImagePlus size={15} />
                        {uploadingImage ? "Uploading..." : "Upload image"}
                      </label>
                      <input
                        id={`${uid}-image-file`}
                        type="file"
                        accept="image/jpeg,image/png,image/webp,image/gif"
                        className="sr-only"
                        onChange={handleImageUpload}
                        disabled={busy}
                      />
                      {values.image_url && (
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => set("image_url", "")}
                          disabled={busy}
                        >
                          <Trash2 size={14} /> Remove
                        </button>
                      )}
                    </div>
                    <input {...input("image_url", { type: "text", placeholder: "https://… or upload a file above" })} />
                  </div>
                </div>
              </Field>
            </div>

            <div className="span-2">
              <Field id={id("description")} label="Description / notes" error={errors.description}>
                <textarea {...input("description", { rows: 3, maxLength: 5000 })} />
              </Field>
            </div>

            <div className="span-2">
              <label className="checkbox-field">
                <input
                  type="checkbox"
                  checked={values.is_demo}
                  onChange={(e) => set("is_demo", e.target.checked)}
                  disabled={busy}
                />
                <span>Mark as demo / sample product (keeps sample data separated from real tracking)</span>
              </label>
            </div>
          </div>
        </div>

        <div className="modal-footer">
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={busy}>
            Cancel
          </button>
          <button type="submit" className="btn btn-primary" disabled={busy}>
            <Save size={16} />
            {saving ? "Saving..." : isEdit ? "Save changes" : "Add product"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
