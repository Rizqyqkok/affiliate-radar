// Sort choices shown in the Products page. value = "<sort_by>:<sort_order>"
// sort_by must be one of the backend's whitelisted fields.
export const SORT_OPTIONS = [
  { value: "created_at:desc", label: "Newest added" },
  { value: "created_at:asc", label: "Oldest added" },
  { value: "updated_at:desc", label: "Recently updated" },
  { value: "product_name:asc", label: "Name A–Z" },
  { value: "product_name:desc", label: "Name Z–A" },
  { value: "current_price:asc", label: "Price: low to high" },
  { value: "current_price:desc", label: "Price: high to low" },
  { value: "discount_rate:desc", label: "Highest discount" },
  { value: "commission_rate:desc", label: "Highest commission" },
  { value: "rating:desc", label: "Highest rating" },
  { value: "total_sold:desc", label: "Most sold (if known)" },
];

export const DEFAULT_SORT = "created_at:desc";
