import { useEffect, useRef, useState } from "react";
import { Search, SlidersHorizontal, X } from "lucide-react";

import { SORT_OPTIONS } from "../utils/sortOptions";

const SEARCH_DEBOUNCE_MS = 300;
const NUMERIC_DEBOUNCE_MS = 350;

const ADVANCED_KEYS = [
  "min_price",
  "max_price",
  "min_commission",
  "min_rating",
  "min_sold",
];

/**
 * Live search (debounced 300ms) + collapsible Modul A range filters
 * (price range, min commission, min rating, min sold, demo/real switch).
 */
export default function ProductFilters({ platforms, categories, values, onChange, onReset }) {
  const [searchText, setSearchText] = useState(values.search);
  const [lastSyncedSearch, setLastSyncedSearch] = useState(values.search);

  const [draftNums, setDraftNums] = useState(() => ({
    min_price: values.min_price,
    max_price: values.max_price,
    min_commission: values.min_commission,
    min_rating: values.min_rating,
    min_sold: values.min_sold,
  }));
  const [lastSyncedNums, setLastSyncedNums] = useState(draftNums);

  const activeAdvancedCount =
    ADVANCED_KEYS.filter((k) => Boolean(values[k])).length +
    (values.demo_filter && values.demo_filter !== "all" ? 1 : 0);

  const [showAdvanced, setShowAdvanced] = useState(activeAdvancedCount > 0);
  const searchTimerRef = useRef(null);
  const numTimerRef = useRef(null);

  if (values.search !== lastSyncedSearch) {
    setLastSyncedSearch(values.search);
    setSearchText(values.search);
  }

  const numsChangedExternally = ADVANCED_KEYS.some(
    (k) => values[k] !== lastSyncedNums[k],
  );
  if (numsChangedExternally) {
    const synced = {
      min_price: values.min_price,
      max_price: values.max_price,
      min_commission: values.min_commission,
      min_rating: values.min_rating,
      min_sold: values.min_sold,
    };
    setLastSyncedNums(synced);
    setDraftNums(synced);
  }

  useEffect(() => {
    return () => {
      clearTimeout(searchTimerRef.current);
      clearTimeout(numTimerRef.current);
    };
  }, []);

  function commitSearch(rawValue) {
    clearTimeout(searchTimerRef.current);
    const trimmed = rawValue.trim();
    if (trimmed === values.search) return;
    setLastSyncedSearch(trimmed);
    onChange({ search: trimmed });
  }

  function handleSearchInput(nextValue) {
    setSearchText(nextValue);
    clearTimeout(searchTimerRef.current);
    if (nextValue === "") {
      commitSearch("");
      return;
    }
    searchTimerRef.current = setTimeout(
      () => commitSearch(nextValue),
      SEARCH_DEBOUNCE_MS,
    );
  }

  function handleNumInput(field, rawValue) {
    const nextDraft = { ...draftNums, [field]: rawValue };
    setDraftNums(nextDraft);
    clearTimeout(numTimerRef.current);
    const commit = () => {
      const cleaned = rawValue.trim();
      if (cleaned !== "" && (Number.isNaN(Number(cleaned)) || Number(cleaned) < 0)) {
        return;
      }
      setLastSyncedNums((prev) => ({ ...prev, [field]: cleaned }));
      onChange({ [field]: cleaned });
    };
    if (rawValue === "") {
      commit();
      return;
    }
    numTimerRef.current = setTimeout(commit, NUMERIC_DEBOUNCE_MS);
  }

  const hasFilters = Boolean(
    values.search ||
      values.platform_id ||
      values.category ||
      activeAdvancedCount > 0,
  );

  return (
    <div className="filters-stack">
      <div className="filters">
        <form
          className="search-box"
          role="search"
          onSubmit={(e) => {
            e.preventDefault();
            commitSearch(searchText);
          }}
        >
          <label htmlFor="product-search" className="sr-only">
            Search products by name
          </label>
          <Search size={16} className="search-icon" aria-hidden="true" />
          <input
            id="product-search"
            type="search"
            placeholder="Search product name…"
            value={searchText}
            onChange={(e) => handleSearchInput(e.target.value)}
          />
        </form>

        <label className="filter-field">
          <span>Marketplace</span>
          <select
            value={values.platform_id}
            onChange={(e) => onChange({ platform_id: e.target.value })}
          >
            <option value="">All marketplaces</option>
            {platforms.map((p) => (
              <option key={p.id} value={String(p.id)}>
                {p.name}
              </option>
            ))}
          </select>
        </label>

        <label className="filter-field">
          <span>Category</span>
          <select
            value={values.category}
            onChange={(e) => onChange({ category: e.target.value })}
          >
            <option value="">All categories</option>
            {categories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </label>

        <label className="filter-field">
          <span>Sort by</span>
          <select
            value={values.sort}
            onChange={(e) => onChange({ sort: e.target.value })}
          >
            {SORT_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </label>

        <button
          type="button"
          className={`btn btn-sm ${showAdvanced || activeAdvancedCount > 0 ? "btn-secondary is-active-filter" : "btn-secondary"}`}
          onClick={() => setShowAdvanced((v) => !v)}
          aria-expanded={showAdvanced}
        >
          <SlidersHorizontal size={14} />
          Filters
          {activeAdvancedCount > 0 && (
            <span className="filter-count">{activeAdvancedCount}</span>
          )}
        </button>

        {hasFilters && (
          <button
            type="button"
            className="btn btn-ghost btn-sm reset-btn"
            onClick={() => {
              clearTimeout(searchTimerRef.current);
              clearTimeout(numTimerRef.current);
              onReset();
            }}
          >
            <X size={14} /> Clear filters
          </button>
        )}
      </div>

      {showAdvanced && (
        <div className="filters-advanced">
          <label className="filter-field">
            <span>Data type</span>
            <select
              value={values.demo_filter}
              onChange={(e) => onChange({ demo_filter: e.target.value })}
            >
              <option value="all">All products</option>
              <option value="real">Real / manual only</option>
              <option value="demo">Demo / sample only</option>
            </select>
          </label>

          <label className="filter-field">
            <span>Min price (Rp)</span>
            <input
              type="number"
              min="0"
              placeholder="e.g. 25000"
              value={draftNums.min_price}
              onChange={(e) => handleNumInput("min_price", e.target.value)}
            />
          </label>

          <label className="filter-field">
            <span>Max price (Rp)</span>
            <input
              type="number"
              min="0"
              placeholder="e.g. 200000"
              value={draftNums.max_price}
              onChange={(e) => handleNumInput("max_price", e.target.value)}
            />
          </label>

          <label className="filter-field">
            <span>Min commission (%)</span>
            <input
              type="number"
              min="0"
              max="100"
              step="0.5"
              placeholder="e.g. 8"
              value={draftNums.min_commission}
              onChange={(e) => handleNumInput("min_commission", e.target.value)}
            />
          </label>

          <label className="filter-field">
            <span>Min rating</span>
            <input
              type="number"
              min="0"
              max="5"
              step="0.1"
              placeholder="e.g. 4.5"
              value={draftNums.min_rating}
              onChange={(e) => handleNumInput("min_rating", e.target.value)}
            />
          </label>

          <label className="filter-field">
            <span>Min sold</span>
            <input
              type="number"
              min="0"
              placeholder="e.g. 100"
              value={draftNums.min_sold}
              onChange={(e) => handleNumInput("min_sold", e.target.value)}
            />
          </label>
        </div>
      )}
    </div>
  );
}
