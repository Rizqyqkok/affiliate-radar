import { API_BASE_URL, request } from "./api";

export const productService = {
  list: (params) => request("/api/products", { params }),
  categories: () => request("/api/products/categories"),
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

export const platformService = {
  list: () => request("/api/platforms"),
};

export const systemService = {
  health: () => request("/api/health"),
};
