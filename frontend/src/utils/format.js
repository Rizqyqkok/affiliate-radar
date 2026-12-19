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

export function textOrDash(value) {
  return isMissing(value) ? EMPTY : value;
}
