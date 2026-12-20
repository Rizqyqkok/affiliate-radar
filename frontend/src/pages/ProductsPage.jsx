import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router-dom";
import { AlertCircle, BookmarkPlus, PackageOpen, Plus, RefreshCw, Sparkles, Upload } from "lucide-react";

import BookmarkletCard from "../components/BookmarkletCard";
import CsvImportModal from "../components/CsvImportModal";
import DeleteProductDialog from "../components/DeleteProductDialog";
import Modal from "../components/Modal";
import Pagination from "../components/Pagination";
import ProductFilters from "../components/ProductFilters";
import ProductForm from "../components/ProductForm";
import ProductTable from "../components/ProductTable";
import SnapshotFormModal from "../components/SnapshotFormModal";
import Toast from "../components/Toast";
import { useApi } from "../hooks/useApi";
import {
  analyticsService,
  platformService,
  productService,
  snapshotService,
} from "../services/productService";
import { DEFAULT_SORT, SORT_OPTIONS } from "../utils/sortOptions";

const VALID_DEMO_FILTERS = new Set(["all", "real", "demo"]);

/** Filters live in the URL (?page=2&search=...) so Back/refresh keep them. */
function readQuery(params) {
  const sort = params.get("sort");
  const demo = params.get("demo_filter");
  return {
    page: Math.max(1, Number(params.get("page")) || 1),
    page_size: Number(params.get("page_size")) || 10,
    search: params.get("search") || "",
    platform_id: params.get("platform_id") || "",
    category: params.get("category") || "",
    min_price: params.get("min_price") || "",
    max_price: params.get("max_price") || "",
    min_commission: params.get("min_commission") || "",
    min_rating: params.get("min_rating") || "",
    min_sold: params.get("min_sold") || "",
    demo_filter: VALID_DEMO_FILTERS.has(demo) ? demo : "all",
    sort: SORT_OPTIONS.some((o) => o.value === sort) ? sort : DEFAULT_SORT,
  };
}

export default function ProductsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const location = useLocation();
  const query = useMemo(() => readQuery(searchParams), [searchParams]);

  const [formState, setFormState] = useState(null); // {product?: object, prefill?: object}
  const [quickSnapshot, setQuickSnapshot] = useState(null); // {product, prefill}
  const [bookmarkletOpen, setBookmarkletOpen] = useState(false);
  const [importOpen, setImportOpen] = useState(false);
  const [categorizing, setCategorizing] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [toast, setToast] = useState(location.state?.toast || null);
  const dismissToast = useCallback(() => setToast(null), []);
  const quickAddHandledRef = useRef("");

  // A toast passed via navigation (e.g. after deleting on the detail page)
  // is shown once; drop it from history so a refresh doesn't repeat it.
  useEffect(() => {
    if (location.state?.toast) {
      navigate(location.pathname + location.search, { replace: true, state: null });
    }
  }, [location, navigate]);

  const [sortBy, sortOrder] = query.sort.split(":");
  const listKey = JSON.stringify(query);
  const products = useApi(
    () =>
      productService.list({
        page: query.page,
        page_size: query.page_size,
        search: query.search,
        platform_id: query.platform_id,
        category: query.category,
        min_price: query.min_price,
        max_price: query.max_price,
        min_commission: query.min_commission,
        min_rating: query.min_rating,
        min_sold: query.min_sold,
        demo_filter: query.demo_filter,
        sort_by: sortBy,
        sort_order: sortOrder,
      }),
    listKey,
  );
  const platforms = useApi(() => platformService.list(), "platforms");
  const categories = useApi(() => productService.categories(), "categories");
  const presetCategories = useApi(
    () => productService.presetCategories(),
    "preset-categories",
  );
  const filterCategories = useMemo(() => {
    const saved = categories.data || [];
    const presets = presetCategories.data || [];
    const seen = new Set();
    const out = [];
    for (const c of [...saved, ...presets]) {
      const k = c.toLowerCase();
      if (!seen.has(k)) {
        seen.add(k);
        out.push(c);
      }
    }
    return out;
  }, [categories.data, presetCategories.data]);

  // Handle 1-click Quick-Fill Bookmarklet query (?quick_add=1&url=...&name=...).
  const quickAddFlag = searchParams.get("quick_add");
  const rawSearch = searchParams.toString();
  useEffect(() => {
    if (quickAddFlag !== "1" || !platforms.data) return;
    if (quickAddHandledRef.current === rawSearch) return;
    quickAddHandledRef.current = rawSearch;

    const sp = new URLSearchParams(rawSearch);
    const url = (sp.get("url") || "").trim();
    const platName = (sp.get("platform") || "").trim().toLowerCase();
    const matchedPlat = platforms.data.find(
      (p) => p.name.toLowerCase() === platName,
    );

    const prefill = {
      product_name: sp.get("name") || "",
      platform_id: matchedPlat ? matchedPlat.id : "",
      brand: sp.get("brand") || "",
      product_url: url,
      image_url: sp.get("image") || "",
      current_price: sp.get("price") || "",
      rating: sp.get("rating") || "",
      total_sold: sp.get("sold") || "",
    };

    // Strip quick_add params from the URL so refreshing doesn't reopen the modal.
    const clean = new URLSearchParams(rawSearch);
    for (const k of ["quick_add", "url", "platform", "name", "brand", "image", "price", "rating", "sold"]) {
      clean.delete(k);
    }
    setSearchParams(clean, { replace: true });

    let cancelled = false;
    const lookupPromise = url
      ? productService.lookupUrl(url).catch(() => null)
      : Promise.resolve(null);

    lookupPromise.then((existing) => {
      if (cancelled) return;
      if (existing) {
        setQuickSnapshot({
          product: existing,
          prefill: {
            price: prefill.current_price,
            total_sold: prefill.total_sold,
            rating: prefill.rating,
          },
        });
      } else {
        setFormState({ prefill });
      }
    });

    return () => {
      cancelled = true;
    };
  }, [quickAddFlag, rawSearch, platforms.data, setSearchParams]);

  function updateQuery(patch, { resetPage = true } = {}) {
    const next = { ...query, ...patch };
    if (resetPage && !("page" in patch)) next.page = 1;
    const params = {};
    if (next.page > 1) params.page = String(next.page);
    if (next.page_size !== 10) params.page_size = String(next.page_size);
    for (const key of [
      "search",
      "platform_id",
      "category",
      "min_price",
      "max_price",
      "min_commission",
      "min_rating",
      "min_sold",
    ]) {
      if (next[key]) params[key] = next[key];
    }
    if (next.demo_filter && next.demo_filter !== "all") {
      params.demo_filter = next.demo_filter;
    }
    if (next.sort !== DEFAULT_SORT) params.sort = next.sort;
    setSearchParams(params);
  }

  async function handleSave(payload) {
    if (formState.product) {
      await productService.update(formState.product.id, payload);
      setToast({ type: "success", message: "Product updated." });
    } else {
      const created = await productService.create(payload);
      setToast({ type: "success", message: `"${created.product_name}" added.` });
    }
    setFormState(null);
    products.reload();
    categories.reload();
  }

  async function handleQuickSnapshotSave(payload) {
    const target = quickSnapshot.product;
    await snapshotService.create(target.id, payload);
    analyticsService.recalculate(target.id).catch(() => {});
    setQuickSnapshot(null);
    setToast({
      type: "success",
      message: `Snapshot recorded for "${target.product_name}".`,
    });
    products.reload();
  }

  function handleImported(result, tab) {
    setImportOpen(false);
    const noun = tab === "snapshots" ? "snapshot" : "product";
    const parts = [
      `Imported ${result.created} ${noun}${result.created === 1 ? "" : "s"}`,
    ];
    if (result.skipped_duplicates) {
      parts.push(`${result.skipped_duplicates} duplicate skipped`);
    }
    if (result.failed) parts.push(`${result.failed} invalid`);
    setToast({ type: "success", message: `${parts.join(", ")}.` });
    products.reload();
    categories.reload();
  }

  async function handleAutoCategorize() {
    setCategorizing(true);
    try {
      const res = await productService.autoCategorize();
      setToast({
        type: "success",
        message: `Auto-kategori selesai: ${res.updated} produk diisi, ${res.skipped} dilewati (tidak cocok / non-OOTD).`,
      });
      products.reload();
      categories.reload();
    } catch (err) {
      setToast({ type: "error", message: err.message });
    } finally {
      setCategorizing(false);
    }
  }

  async function handleDelete(product) {
    await productService.remove(product.id);
    setDeleteTarget(null);
    setToast({ type: "success", message: `"${product.product_name}" deleted.` });
    categories.reload();
    const lastOnPage = products.data?.items.length === 1 && query.page > 1;
    if (lastOnPage) updateQuery({ page: query.page - 1 });
    else products.reload();
  }

  const data = products.data;
  const hasFilters = Boolean(
    query.search ||
      query.platform_id ||
      query.category ||
      query.min_price ||
      query.max_price ||
      query.min_commission ||
      query.min_rating ||
      query.min_sold ||
      query.demo_filter !== "all",
  );
  const firstLoad = products.loading && !data;

  return (
    <>
      <header className="topbar">
        <div>
          <h1>Products</h1>
          <p>Products you saved for affiliate research.</p>
        </div>
        <div className="header-actions">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={handleAutoCategorize}
            disabled={categorizing || !platforms.data}
            title="Isi otomatis kategori produk yang masih kosong berdasarkan nama produk"
          >
            <Sparkles size={16} /> {categorizing ? "Mengisi..." : "Auto Kategori"}
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setBookmarkletOpen(true)}
            title="Pasang tombol Quick-Fill 1 klik di browser"
          >
            <BookmarkPlus size={16} /> Quick-Fill
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => setImportOpen(true)}
            disabled={!platforms.data}
          >
            <Upload size={16} /> Import CSV
          </button>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => setFormState({})}
            disabled={!platforms.data}
          >
            <Plus size={16} /> Add Product
          </button>
        </div>
      </header>

      <section className="panel">
        <ProductFilters
          platforms={platforms.data || []}
          categories={filterCategories}
          values={query}
          onChange={(patch) => updateQuery(patch)}
          onReset={() => setSearchParams({})}
        />

        <div className={`results ${products.loading && data ? "is-reloading" : ""}`} aria-busy={products.loading}>
          {products.error ? (
            <div className="state-box state-error" role="alert">
              <AlertCircle size={28} />
              <h3>Could not load products</h3>
              <p>{products.error.message}</p>
              <button type="button" className="btn btn-secondary" onClick={products.reload}>
                <RefreshCw size={16} /> Try again
              </button>
            </div>
          ) : firstLoad ? (
            <div className="state-box" role="status">
              <RefreshCw size={28} className="spin" />
              <p>Loading products…</p>
            </div>
          ) : data.items.length === 0 ? (
            <div className="state-box">
              <PackageOpen size={32} />
              {hasFilters ? (
                <>
                  <h3>No products match your filters</h3>
                  <button type="button" className="btn btn-secondary" onClick={() => setSearchParams({})}>
                    Clear filters
                  </button>
                </>
              ) : (
                <>
                  <h3>No products yet</h3>
                  <p>Add the first product you want to research, or import a CSV file.</p>
                  <div className="state-actions">
                    <button type="button" className="btn btn-primary" onClick={() => setFormState({})}>
                      <Plus size={16} /> Add Product
                    </button>
                    <button type="button" className="btn btn-secondary" onClick={() => setImportOpen(true)}>
                      <Upload size={16} /> Import CSV
                    </button>
                  </div>
                </>
              )}
            </div>
          ) : (
            <>
              <ProductTable
                products={data.items}
                onEdit={(product) => setFormState({ product })}
                onDelete={setDeleteTarget}
              />
              <Pagination
                page={data.page}
                pageSize={data.page_size}
                total={data.total}
                totalPages={data.total_pages}
                onPageChange={(page) => updateQuery({ page })}
                onPageSizeChange={(page_size) => updateQuery({ page_size })}
              />
            </>
          )}
        </div>
      </section>

      {formState && (
        <ProductForm
          product={formState.product}
          prefill={formState.prefill}
          platforms={platforms.data || []}
          categories={categories.data || []}
          onSubmit={handleSave}
          onClose={() => setFormState(null)}
        />
      )}

      {quickSnapshot && (
        <SnapshotFormModal
          product={quickSnapshot.product}
          prefill={quickSnapshot.prefill}
          onSubmit={handleQuickSnapshotSave}
          onClose={() => setQuickSnapshot(null)}
        />
      )}

      {bookmarkletOpen && (
        <Modal title="Quick-Fill Bookmarklet" onClose={() => setBookmarkletOpen(false)} size="md">
          <div className="modal-body">
            <BookmarkletCard />
          </div>
          <div className="modal-footer">
            <button type="button" className="btn btn-primary" onClick={() => setBookmarkletOpen(false)}>
              Selesai
            </button>
          </div>
        </Modal>
      )}

      {importOpen && (
        <CsvImportModal
          onImported={handleImported}
          onClose={() => setImportOpen(false)}
        />
      )}

      {deleteTarget && (
        <DeleteProductDialog
          product={deleteTarget}
          onCancel={() => setDeleteTarget(null)}
          onConfirm={handleDelete}
        />
      )}

      <Toast toast={toast} onDismiss={dismissToast} />
    </>
  );
}
