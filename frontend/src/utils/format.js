// Display helpers. Unknown values show a dash — never a made-up number.
export const EMPTY = "—";

const rupiah = new Intl.NumberFormat("id-ID", {
  style: "currency",
  currency: "IDR",
  minimumFractionDigits: 0,
  maximumFractionDigits: 2,
});

const number = new Intl.NumberFormat("id-ID");

const dateTime = new Intl.DateTimeFormat("id-ID", {
  day: "2-digit",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

const dateOnly = new Intl.DateTimeFormat("id-ID", {
  day: "2-digit",
  month: "short",
  year: "numeric",
});

const shortDateTime = new Intl.DateTimeFormat("id-ID", {
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

const SOURCE_LABELS = {
  manual: "Manual",
  csv_import: "CSV Import",
  demo: "Demo / Sample",
  shopee_api: "Shopee API",
  tiktok_api: "TikTok API",
  apify: "Apify",
  muse_agent: "Muse Agent",
};

const isMissing = (v) => v === null || v === undefined || v === "";

export function formatRupiah(value) {
  return isMissing(value) ? EMPTY : rupiah.format(Number(value));
}

export function formatPercent(value) {
  return isMissing(value) ? EMPTY : `${Number(value).toLocaleString("id-ID")}%`;
}

export function formatRating(value) {
  return isMissing(value) ? EMPTY : `${Number(value).toFixed(1)} / 5`;
}

export function formatNumber(value) {
  return isMissing(value) ? EMPTY : number.format(Number(value));
}

export function formatSignedRupiah(delta) {
  if (isMissing(delta)) return EMPTY;
  const n = Number(delta);
  if (n === 0) return "Rp 0";
  return `${n > 0 ? "+" : "-"}${rupiah.format(Math.abs(n))}`;
}

export function formatSignedNumber(delta) {
  if (isMissing(delta)) return EMPTY;
  const n = Number(delta);
  if (n === 0) return "0";
  return `${n > 0 ? "+" : ""}${number.format(n)}`;
}

export function formatSignedPercent(delta) {
  if (isMissing(delta)) return EMPTY;
  const n = Number(delta);
  if (n === 0) return "0%";
  const formatted = Math.abs(n).toLocaleString("id-ID", { maximumFractionDigits: 2 });
  return `${n > 0 ? "+" : "-"}${formatted}%`;
}

export function formatSignedRating(delta) {
  if (isMissing(delta)) return EMPTY;
  const n = Number(delta);
  if (n === 0) return "0.0";
  return `${n > 0 ? "+" : ""}${n.toFixed(2)}`;
}

export function formatSourceLabel(source) {
  if (!source) return EMPTY;
  return SOURCE_LABELS[source] || source;
}

// Datetimes come from MySQL NOW() on this machine (local time, no timezone).
function parseDate(value) {
  return isMissing(value) ? null : new Date(value);
}

export function formatDate(value) {
  const d = parseDate(value);
  return d ? dateOnly.format(d) : EMPTY;
}

export function formatDateTime(value) {
  const d = parseDate(value);
  return d ? dateTime.format(d) : EMPTY;
}

export function formatShortDateTime(value) {
  const d = parseDate(value);
  return d ? shortDateTime.format(d) : EMPTY;
}

export function textOrDash(value) {
  return isMissing(value) ? EMPTY : value;
}

/** Local YYYY-MM-DDTHH:MM value for <input type="datetime-local">. */
export function toLocalDateTimeInput(date = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return (
    `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}` +
    `T${pad(date.getHours())}:${pad(date.getMinutes())}`
  );
}
