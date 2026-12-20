const DEFAULT_API = "http://127.0.0.1:8000";

const els = {
  badge: document.getElementById("backend-badge"),
  captureBtn: document.getElementById("capture-btn"),
  defaultsBar: document.getElementById("defaults-bar"),
  defaultCategory: document.getElementById("default-category"),
  presetCategoriesList: document.getElementById("preset-categories"),
  defaultPlatform: document.getElementById("default-platform"),
  msg: document.getElementById("message-box"),
  toolbar: document.getElementById("toolbar"),
  selectAll: document.getElementById("select-all"),
  countLabel: document.getElementById("count-label"),
  modeLabel: document.getElementById("mode-label"),
  list: document.getElementById("items-list"),
  sendBar: document.getElementById("send-bar"),
  sendBtn: document.getElementById("send-btn"),
  apiUrl: document.getElementById("api-url"),
  saveSettings: document.getElementById("save-settings"),
};

let apiBase = DEFAULT_API;
let platforms = [];
let capturedItems = []; // { ...item, selected, existingProduct }

function formatRupiah(val) {
  if (!val) return "—";
  const n = Number(val);
  if (Number.isNaN(n)) return "—";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(n);
}

function showMessage(text, kind = "info") {
  els.msg.textContent = text;
  els.msg.className = `message ${kind}`;
}

function hideMessage() {
  els.msg.className = "message hidden";
}

function updateSelectedCount() {
  const selected = capturedItems.filter((i) => i.selected).length;
  els.countLabel.textContent = `${selected} / ${capturedItems.length} dipilih`;
  els.sendBtn.disabled = selected === 0 || platforms.length === 0;
  els.sendBtn.textContent =
    selected > 0
      ? `Kirim ${selected} Produk ke Affiliate Radar`
      : "Pilih produk dulu";
  els.selectAll.checked =
    capturedItems.length > 0 && selected === capturedItems.length;
}

async function apiFetch(path, options = {}) {
  const res = await fetch(`${apiBase}${path}`, options);
  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = data?.detail;
    const msg =
      typeof detail === "string"
        ? detail
        : detail?.message || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return data;
}

async function checkBackend() {
  els.badge.textContent = "Cek API…";
  els.badge.className = "status-pill checking";
  try {
    await apiFetch("/api/health");
    platforms = (await apiFetch("/api/platforms")) || [];
    els.badge.textContent = "API Online";
    els.badge.className = "status-pill online";

    els.defaultPlatform.innerHTML = "";
    for (const p of platforms) {
      const opt = document.createElement("option");
      opt.value = String(p.id);
      opt.textContent = p.name;
      els.defaultPlatform.appendChild(opt);
    }

    // Populate autocomplete with curated OOTD Hijab Modern presets + saved categories.
    try {
      const [presets, saved] = await Promise.all([
        apiFetch("/api/products/preset-categories").catch(() => []),
        apiFetch("/api/products/categories").catch(() => []),
      ]);
      const seen = new Set();
      els.presetCategoriesList.innerHTML = "";
      for (const c of [...(presets || []), ...(saved || [])]) {
        const key = c.toLowerCase();
        if (seen.has(key)) continue;
        seen.add(key);
        const opt = document.createElement("option");
        opt.value = c;
        els.presetCategoriesList.appendChild(opt);
      }
    } catch {
      // Optional enhancement
    }
    return true;
  } catch {
    platforms = [];
    els.badge.textContent = "API Offline";
    els.badge.className = "status-pill offline";
    showMessage(
      "Backend Affiliate Radar belum menyala di " + apiBase + ". Nyalakan FastAPI dulu.",
      "error"
    );
    return false;
  }
}

function renderItems() {
  els.list.innerHTML = "";
  if (capturedItems.length === 0) {
    els.toolbar.classList.add("hidden");
    els.defaultsBar.classList.add("hidden");
    els.sendBar.classList.add("hidden");
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent =
      "Tidak ada kartu produk yang terbaca di halaman ini. Pastikan halaman sudah selesai dimuat dan Anda sedang di halaman produk / pencarian Shopee atau TikTok Shop.";
    els.list.appendChild(empty);
    return;
  }

  els.toolbar.classList.remove("hidden");
  els.defaultsBar.classList.remove("hidden");
  els.sendBar.classList.remove("hidden");

  capturedItems.forEach((item, idx) => {
    const card = document.createElement("div");
    card.className = "item-card";

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = item.selected;
    cb.addEventListener("change", () => {
      capturedItems[idx].selected = cb.checked;
      updateSelectedCount();
    });

    let thumb;
    if (item.image_url) {
      thumb = document.createElement("img");
      thumb.src = item.image_url;
      thumb.alt = "";
      thumb.className = "thumb";
      thumb.referrerPolicy = "no-referrer";
    } else {
      thumb = document.createElement("div");
      thumb.className = "thumb-placeholder";
      thumb.textContent = "No Img";
    }

    const body = document.createElement("div");
    body.className = "item-body";

    const title = document.createElement("p");
    title.className = "item-title";
    title.textContent = item.product_name;

    const meta = document.createElement("div");
    meta.className = "item-meta";
    const priceStrong = document.createElement("strong");
    priceStrong.textContent = formatRupiah(item.current_price);
    meta.appendChild(priceStrong);
    const extras = [
      item.total_sold ? `Terjual ${Number(item.total_sold).toLocaleString("id-ID")}` : "",
      item.rating ? `★ ${item.rating}` : "",
      item.discount_rate ? `-${item.discount_rate}%` : "",
    ].filter(Boolean);
    if (extras.length) {
      meta.appendChild(document.createTextNode(` · ${extras.join(" · ")}`));
    }

    const badges = document.createElement("div");
    badges.className = "item-badges";

    const pill = document.createElement("span");
    if (item.existingProduct) {
      pill.className = "pill pill-saved";
      pill.textContent = "Tersimpan → Update";
      pill.title = `Sudah ada (#${item.existingProduct.id}). Mengirim akan melengkapi field kosong & menambah snapshot histori.`;
    } else {
      pill.className = "pill pill-new";
      pill.textContent = "Baru";
    }

    const catTag = item.category
      ? document.createElement("span")
      : null;
    if (catTag) {
      catTag.className = "pill pill-cat";
      catTag.textContent = item.category;
    }

    const commWrap = document.createElement("label");
    commWrap.className = "comm-input";
    commWrap.textContent = "Komisi %";
    const commInput = document.createElement("input");
    commInput.type = "number";
    commInput.min = "0";
    commInput.max = "100";
    commInput.step = "0.5";
    commInput.placeholder = "—";
    commInput.value = item.commission_rate || "";
    commInput.addEventListener("input", () => {
      capturedItems[idx].commission_rate = commInput.value.trim();
    });
    commWrap.appendChild(commInput);

    const leftPills = document.createElement("div");
    leftPills.className = "pill-group";
    leftPills.appendChild(pill);
    if (catTag) leftPills.appendChild(catTag);

    badges.appendChild(leftPills);
    badges.appendChild(commWrap);

    body.appendChild(title);
    body.appendChild(meta);
    body.appendChild(badges);

    card.appendChild(cb);
    card.appendChild(thumb);
    card.appendChild(body);
    els.list.appendChild(card);
  });

  updateSelectedCount();
}

async function lookupExisting(items) {
  if (platforms.length === 0) return;
  await Promise.all(
    items.map(async (item) => {
      if (!item.product_url) return;
      try {
        const found = await apiFetch(
          `/api/products/lookup-url?url=${encodeURIComponent(item.product_url)}`
        );
        if (found) item.existingProduct = found;
      } catch {
        // Ignore individual lookup errors
      }
    })
  );
}

async function captureActiveTab() {
  hideMessage();
  els.captureBtn.disabled = true;
  els.captureBtn.textContent = "Membaca halaman…";

  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id || !/^https?:\/\//i.test(tab.url || "")) {
      showMessage(
        "Buka halaman produk atau pencarian Shopee / TikTok Shop terlebih dahulu.",
        "info"
      );
      return;
    }

    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      files: ["content/extract.js"],
    });

    if (!result || !result.items || result.items.length === 0) {
      capturedItems = [];
      renderItems();
      return;
    }

    // Select matching marketplace in dropdown if detected.
    if (result.platform && platforms.length > 0) {
      const matched = platforms.find(
        (p) => p.name.toLowerCase() === result.platform.toLowerCase()
      );
      if (matched) els.defaultPlatform.value = String(matched.id);
    }

    els.modeLabel.textContent =
      result.mode === "listing"
        ? `Daftar (${result.items.length} item)`
        : "Detail Produk";

    capturedItems = result.items.map((it) => ({
      ...it,
      selected: true,
      existingProduct: null,
    }));

    await lookupExisting(capturedItems);
    renderItems();
  } catch (err) {
    showMessage(`Gagal membaca tab: ${err.message}`, "error");
  } finally {
    els.captureBtn.disabled = false;
    els.captureBtn.textContent = "Capture Halaman Ini";
  }
}

async function sendSelected() {
  const chosen = capturedItems.filter((i) => i.selected);
  if (chosen.length === 0) return;

  const platformId = Number(els.defaultPlatform.value);
  const category = els.defaultCategory.value.trim();

  els.sendBtn.disabled = true;
  els.sendBtn.textContent = "Mengirim…";
  hideMessage();

  let created = 0;
  let snapshotted = 0;
  let failed = 0;
  const errors = [];

  for (const item of chosen) {
    try {
      if (item.existingProduct) {
        const existing = item.existingProduct;
        const resolvedCat = category || item.category || "";
        // Fill any missing non-metric metadata on the saved product too.
        const metaPatch = {};
        if (!existing.category && resolvedCat) metaPatch.category = resolvedCat;
        if (!existing.brand && item.brand) metaPatch.brand = item.brand;
        if (!existing.image_url && item.image_url) metaPatch.image_url = item.image_url;
        if (Object.keys(metaPatch).length > 0) {
          await apiFetch(`/api/products/${existing.id}`, {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(metaPatch),
          });
        }

        const snapPayload = {
          source: "manual",
          notes: "Captured via Affiliate Radar Chrome Extension",
          sync_product: true,
        };
        if (item.current_price) snapPayload.price = item.current_price;
        if (item.discount_rate) snapPayload.discount_rate = item.discount_rate;
        if (item.commission_rate) snapPayload.commission_rate = item.commission_rate;
        if (item.rating) snapPayload.rating = item.rating;
        if (item.total_sold) snapPayload.total_sold = Number(item.total_sold);

        const hasMetric = [
          snapPayload.price,
          snapPayload.discount_rate,
          snapPayload.commission_rate,
          snapPayload.rating,
          snapPayload.total_sold,
        ].some((v) => v !== undefined);

        if (hasMetric) {
          await apiFetch(`/api/products/${existing.id}/snapshots`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(snapPayload),
          });
          snapshotted += 1;
        }
      } else {
        const resolvedCat = category || item.category || "";
        const prodPayload = {
          platform_id: platformId,
          product_name: item.product_name,
          data_source: "manual",
        };
        if (item.external_id) prodPayload.external_id = item.external_id;
        if (item.brand) prodPayload.brand = item.brand;
        if (resolvedCat) prodPayload.category = resolvedCat;
        if (item.product_url) prodPayload.product_url = item.product_url;
        if (item.image_url) prodPayload.image_url = item.image_url;
        if (item.current_price) prodPayload.current_price = item.current_price;
        if (item.discount_rate) prodPayload.discount_rate = item.discount_rate;
        if (item.commission_rate) prodPayload.commission_rate = item.commission_rate;
        if (item.rating) prodPayload.rating = item.rating;
        if (item.total_sold) prodPayload.total_sold = Number(item.total_sold);

        const saved = await apiFetch("/api/products", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(prodPayload),
        });
        item.existingProduct = saved;
        created += 1;
      }
      item.selected = false;
    } catch (err) {
      failed += 1;
      errors.push(`${item.product_name.slice(0, 28)}: ${err.message}`);
    }
  }

  renderItems();

  const summaryParts = [];
  if (created > 0) summaryParts.push(`${created} produk baru ditambahkan`);
  if (snapshotted > 0) summaryParts.push(`${snapshotted} snapshot histori dicatat`);
  if (failed > 0) summaryParts.push(`${failed} gagal (${errors[0]})`);

  showMessage(
    summaryParts.length ? summaryParts.join(", ") + "." : "Tidak ada metrik baru untuk disimpan.",
    failed > 0 && created + snapshotted === 0 ? "error" : "ok"
  );
}

els.captureBtn.addEventListener("click", captureActiveTab);
els.sendBtn.addEventListener("click", sendSelected);
els.selectAll.addEventListener("change", () => {
  const checked = els.selectAll.checked;
  capturedItems.forEach((i) => {
    i.selected = checked;
  });
  renderItems();
});

els.saveSettings.addEventListener("click", async () => {
  const next = els.apiUrl.value.trim().replace(/\/$/, "") || DEFAULT_API;
  apiBase = next;
  await chrome.storage.local.set({ apiBase });
  showMessage("URL API disimpan.", "ok");
  await checkBackend();
});

(async () => {
  try {
    const stored = await chrome.storage.local.get("apiBase");
    if (stored?.apiBase) {
      apiBase = stored.apiBase;
      els.apiUrl.value = apiBase;
    }
  } catch {
    // Default URL stays active
  }
  const online = await checkBackend();
  // Automatically capture immediately if the user opened the popup on Shopee/TikTok.
  if (online) {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (/shopee|tiktok|tokopedia/i.test(tab?.url || "")) {
      await captureActiveTab();
    }
  }
})();
