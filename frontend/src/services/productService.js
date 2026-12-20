import { API_BASE_URL, request } from "./api";

export const productService = {
  list: (params) => request("/api/products", { params }),
  categories: () => request("/api/products/categories"),
  presetCategories: () => request("/api/products/preset-categories"),
  autoCategorize: () =>
    request("/api/products/auto-categorize", { method: "POST" }),
  lookupUrl: (url) => request("/api/products/lookup-url", { params: { url } }),
  get: (id) => request(`/api/products/${id}`),
  create: (data) => request("/api/products", { method: "POST", body: data }),
  update: (id, changes) =>
    request(`/api/products/${id}`, { method: "PATCH", body: changes }),
  remove: (id) => request(`/api/products/${id}`, { method: "DELETE" }),
  importCsv: (file, { dryRun = false } = {}) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/api/products/import-csv", {
      method: "POST",
      body: formData,
      params: { dry_run: dryRun ? "true" : "false" },
    });
  },
  uploadImage: (file) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/api/products/upload-image", {
      method: "POST",
      body: formData,
    });
  },
  importTemplateUrl: `${API_BASE_URL}/api/products/import-template`,
};

export const snapshotService = {
  list: (productId, params) =>
    request(`/api/products/${productId}/snapshots`, { params }),
  create: (productId, data) =>
    request(`/api/products/${productId}/snapshots`, {
      method: "POST",
      body: data,
    }),
  remove: (productId, snapshotId) =>
    request(`/api/products/${productId}/snapshots/${snapshotId}`, {
      method: "DELETE",
    }),
  importCsv: (file, { dryRun = false } = {}) => {
    const formData = new FormData();
    formData.append("file", file);
    return request("/api/products/snapshots/import-csv", {
      method: "POST",
      body: formData,
      params: { dry_run: dryRun ? "true" : "false" },
    });
  },
  importTemplateUrl: `${API_BASE_URL}/api/products/snapshots/import-template`,
};

export const platformService = {
  list: () => request("/api/platforms"),
};

export const systemService = {
  health: () => request("/api/health"),
  summary: () => request("/api/dashboard/summary"),
};

export const analyticsService = {
  weights: () => request("/api/analytics/weights"),
  updateWeights: (data) =>
    request("/api/analytics/weights", { method: "PUT", body: data }),
  recalculate: (productId) =>
    request("/api/analytics/recalculate", {
      method: "POST",
      params: productId ? { product_id: productId } : undefined,
    }),
  opportunities: (params) => request("/api/analytics/opportunities", { params }),
  trending: (params) => request("/api/analytics/trending", { params }),
  productScore: (productId) =>
    request(`/api/analytics/products/${productId}/score`),
  estimateRevenue: (data) =>
    request("/api/analytics/revenue-estimate", { method: "POST", body: data }),
};

export const integrationService = {
  status: () => request("/api/integrations/status"),
  sync: (platformKey, payload = {}) =>
    request(`/api/integrations/${platformKey}/sync`, {
      method: "POST",
      body: payload,
    }),
  logs: (limit = 30) => request("/api/integrations/logs", { params: { limit } }),
};

export const intelligenceService = {
  // Cross-platform
  matches: (matchStatus) =>
    request("/api/cross-platform/matches", {
      params: matchStatus ? { match_status: matchStatus } : undefined,
    }),
  scanMatches: (minSimilarity = 45) =>
    request("/api/cross-platform/scan", {
      method: "POST",
      params: { min_similarity: minSimilarity },
    }),
  createManualMatch: (payload) =>
    request("/api/cross-platform/matches", { method: "POST", body: payload }),
  reviewMatch: (id, matchStatus) =>
    request(`/api/cross-platform/matches/${id}`, {
      method: "PATCH",
      body: { match_status: matchStatus },
    }),
  deleteMatch: (id) =>
    request(`/api/cross-platform/matches/${id}`, { method: "DELETE" }),

  // Watchlist
  watchlist: () => request("/api/watchlist"),
  addWatchlist: (payload) =>
    request("/api/watchlist", { method: "POST", body: payload }),
  updateWatchlist: (id, payload) =>
    request(`/api/watchlist/${id}`, { method: "PATCH", body: payload }),
  removeWatchlist: (id) =>
    request(`/api/watchlist/${id}`, { method: "DELETE" }),

  // Alerts
  alerts: (unreadOnly = false) =>
    request("/api/alerts", {
      params: unreadOnly ? { unread_only: "true" } : undefined,
    }),
  checkAlerts: () => request("/api/alerts/check", { method: "POST" }),
  markAlertRead: (id, isRead = true) =>
    request(`/api/alerts/${id}/read`, {
      method: "PATCH",
      params: { is_read: isRead ? "true" : "false" },
    }),
  markAllAlertsRead: () => request("/api/alerts/read-all", { method: "POST" }),
  deleteAlert: (id) => request(`/api/alerts/${id}`, { method: "DELETE" }),

  // Performance
  performance: (platformId) =>
    request("/api/performance", {
      params: platformId ? { platform_id: platformId } : undefined,
    }),
  createPerformance: (payload) =>
    request("/api/performance", { method: "POST", body: payload }),
  deletePerformance: (id) =>
    request(`/api/performance/${id}`, { method: "DELETE" }),
  importPerformanceCsv: (file, { dryRun = false } = {}) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/api/performance/import-csv", {
      method: "POST",
      body: fd,
      params: { dry_run: dryRun ? "true" : "false" },
    });
  },
  performanceTemplateUrl: `${API_BASE_URL}/api/performance/import-template`,

  // Content advisor
  contentAngles: (productId) =>
    request(`/api/products/${productId}/content-angles`),
};
