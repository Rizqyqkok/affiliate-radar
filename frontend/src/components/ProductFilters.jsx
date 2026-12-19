import { useEffect, useRef, useState } from "react";
import { Search, X } from "lucide-react";

import { SORT_OPTIONS } from "../utils/sortOptions";

const SEARCH_DEBOUNCE_MS = 300;

/**
 * Live search (debounced 300ms while typing, or immediate on Enter / clear).
 * Dropdown filters apply immediately.
 */
export default function ProductFilters({ platforms, categories, values, onChange, onReset }) {
  const [searchText, setSearchText] = useState(values.search);
  const [lastSynced, setLastSynced] = useState(values.search);
  const timerRef = useRef(null);

  // Sync input when URL search changes externally (Clear filters, Back/Forward).
  if (values.search !== lastSynced) {
    setLastSynced(values.search);
    setSearchText(values.search);
  }

  useEffect(() => {
    return () => clearTimeout(timerRef.current);
  }, []);

  function commitSearch(rawValue) {
    clearTimeout(timerRef.current);
    const trimmed = rawValue.trim();
    if (trimmed === values.search) return;
    setLastSynced(trimmed);
    onChange({ search: trimmed });
  }

  function handleSearchInput(nextValue) {
    setSearchText(nextValue);
    clearTimeout(timerRef.current);
    if (nextValue === "") {
      commitSearch("");
      return;
    }
    timerRef.current = setTimeout(() => commitSearch(nextValue), SEARCH_DEBOUNCE_MS);
  }

  const hasFilters = values.search || values.platform_id || values.category;

  return (
    <div className="filters">
      <form
        className="search-box"
        role="search"
        onSubmit={(e) => {
          e.preventDefault();
          commitSearch(searchText);
        }}
      >
        <label htmlFor="product-search" className="sr-only">Search products by name</label>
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
        <select value={values.platform_id} onChange={(e) => onChange({ platform_id: e.target.value })}>
          <option value="">All marketplaces</option>
          {platforms.map((p) => (
            <option key={p.id} value={String(p.id)}>{p.name}</option>
          ))}
        </select>
      </label>

      <label className="filter-field">
        <span>Category</span>
        <select value={values.category} onChange={(e) => onChange({ category: e.target.value })}>
          <option value="">All categories</option>
          {categories.map((c) => (
            <option key={c} value={c}>{c}</option>
          ))}
        </select>
      </label>

      <label className="filter-field">
        <span>Sort by</span>
        <select value={values.sort} onChange={(e) => onChange({ sort: e.target.value })}>
          {SORT_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>{o.label}</option>
          ))}
        </select>
      </label>

      {hasFilters && (
        <button
          type="button"
          className="btn btn-ghost btn-sm reset-btn"
          onClick={() => {
            clearTimeout(timerRef.current);
            onReset();
          }}
        >
          <X size={14} /> Clear filters
        </button>
      )}
    </div>
  );
}
