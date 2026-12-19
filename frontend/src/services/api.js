// Single place for the backend URL and fetch logic.
export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000"
).replace(/\/$/, "");

// Turn relative backend paths (/uploads/..., /static/...) into full URLs.
export function resolveMediaUrl(url) {
  if (!url) return "";
  return url.startsWith("/") ? `${API_BASE_URL}${url}` : url;
}

export class ApiError extends Error {
  constructor(message, status, fieldErrors = {}, detail = null) {
    super(message);
    this.status = status;
    this.fieldErrors = fieldErrors; // { product_name: "...", ... }
    this.detail = detail;
  }
}

// FastAPI 422 list OR structured 409 object ({ message, field }) -> { field: message }
function parseFieldErrors(detail) {
  const errors = {};
  if (Array.isArray(detail)) {
    for (const item of detail) {
      const loc = item.loc || [];
      const field = loc[0] === "body" ? loc[1] : loc[loc.length - 1];
      const key = field || "_form";
      if (!errors[key]) errors[key] = item.msg?.replace(/^Value error, /, "");
    }
    return errors;
  }
  if (detail && typeof detail === "object" && detail.field && detail.message) {
    errors[detail.field] = detail.message;
  }
  return errors;
}

export async function request(path, { method = "GET", body, params } = {}) {
  let url = `${API_BASE_URL}${path}`;
  if (params) {
    const query = new URLSearchParams();
    for (const [key, value] of Object.entries(params)) {
      if (value !== undefined && value !== null && value !== "") {
        query.set(key, value);
      }
    }
    const qs = query.toString();
    if (qs) url += `?${qs}`;
  }

  const isFormData = body instanceof FormData;
  let response;
  try {
    response = await fetch(url, {
      method,
      headers:
        body && !isFormData ? { "Content-Type": "application/json" } : undefined,
      body: body ? (isFormData ? body : JSON.stringify(body)) : undefined,
    });
  } catch {
    throw new ApiError(
      "Cannot reach the backend. Is the API server running?",
      0,
    );
  }

  if (response.status === 204) return null;

  const data = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = data?.detail;
    const fieldErrors = parseFieldErrors(detail);
    const message =
      typeof detail === "string"
        ? detail
        : detail && typeof detail === "object" && typeof detail.message === "string"
          ? detail.message
          : Object.keys(fieldErrors).length
            ? "Please fix the highlighted fields."
            : `Request failed (${response.status})`;
    throw new ApiError(message, response.status, fieldErrors, detail);
  }

  return data;
}
