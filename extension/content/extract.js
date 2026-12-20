/**
 * Affiliate Radar — Single-page, user-initiated DOM extractor.
 *
 * Reads ONLY visible rendered text and public JSON-LD / OpenGraph metadata on
 * the current browser tab when the user clicks "Capture This Page".
 * Never reads cookies, localStorage tokens, or private API endpoints.
 */
(() => {
  const host = location.hostname.toLowerCase();
  const pageUrl = location.href;

  function detectPlatform(h) {
    if (h.includes("shopee")) return "Shopee";
    if (h.includes("tiktok") || h.includes("tokopedia")) return "TikTok Shop";
    return "";
  }

  function cleanText(raw) {
    return (raw || "").replace(/\s+/g, " ").trim();
  }

  function cleanProductName(raw) {
    return cleanText(raw)
      .replace(/\s*[|\-–]\s*(Shopee Indonesia|Shopee|TikTok Shop|Tokopedia).*$/i, "")
      .replace(/^Jual\s+/i, "")
      .slice(0, 450);
  }

  function parseRupiah(text) {
    if (!text) return "";
    // Prefer the first explicit Rp price (ignore ranges by taking min/first).
    const m = String(text).match(/Rp\s*([0-9][0-9.,]*)/i);
    if (!m) return "";
    const digits = m[1].replace(/[^0-9.,]/g, "");
    // Handle Indonesian thousands separators ("149.000") vs decimals ("149.000,50")
    if (/^\d{1,3}(\.\d{3})+(,\d{1,2})?$/.test(digits)) {
      return digits.replace(/\./g, "").replace(",", ".");
    }
    if (/^\d{1,3}(,\d{3})+(\.\d{1,2})?$/.test(digits)) {
      return digits.replace(/,/g, "");
    }
    return digits.replace(/\./g, "").replace(",", ".");
  }

  function parseSold(text) {
    if (!text) return "";
    const m = String(text).match(
      /([0-9]+(?:[.,][0-9]+)?)\s*(rb|k|jt|m)?\+?\s*(?:terjual|sold)/i
    );
    if (!m) return "";
    let n = parseFloat(m[1].replace(",", "."));
    if (Number.isNaN(n) || n < 0) return "";
    const unit = (m[2] || "").toLowerCase();
    if (unit === "rb" || unit === "k") n *= 1000;
    else if (unit === "jt" || unit === "m") n *= 1000000;
    return String(Math.round(n));
  }

  function parseRating(text) {
    if (!text) return "";
    const m = String(text).match(/([0-4][.,]\d|5[.,]0)\s*(?:\/\s*5|dari\s*5)?/);
    if (!m) return "";
    const val = parseFloat(m[1].replace(",", "."));
    return val >= 0 && val <= 5 ? val.toFixed(1) : "";
  }

  function parseDiscount(text) {
    if (!text) return "";
    const m = String(text).match(/(?:-|\b)(\d{1,2})\s*%/);
    if (!m) return "";
    const val = Number(m[1]);
    return val > 0 && val <= 99 ? String(val) : "";
  }

  function parseCommission(text) {
    if (!text) return "";
    // Matches "Komisi 12%", "Commission 8.5%", "Komisi hingga 15%", "Rate: 10%"
    const m = String(text).match(
      /(?:komisi|commission|comm|rate)[^0-9%]{0,20}(\d{1,2}(?:[.,]\d{1,2})?)\s*%/i
    );
    if (!m) return "";
    const val = parseFloat(m[1].replace(",", "."));
    return val >= 0 && val <= 100 ? String(val) : "";
  }

  function normalizeHref(href) {
    try {
      const u = new URL(href, location.origin);
      // Drop Shopee/TikTok tracking params so duplicate detection is clean.
      if (
        u.hostname.includes("shopee") ||
        u.hostname.includes("tiktok") ||
        u.hostname.includes("tokopedia")
      ) {
        u.search = "";
      }
      u.hash = "";
      return u.toString();
    } catch {
      return "";
    }
  }

  function bestImageUrl(root) {
    const imgs = root.querySelectorAll("img");
    for (const img of imgs) {
      const src =
        img.currentSrc ||
        img.getAttribute("src") ||
        img.getAttribute("data-src") ||
        "";
      if (!/^https?:\/\//i.test(src)) continue;
      // Skip tiny icons / badges / sprites.
      const rect = img.getBoundingClientRect();
      if (rect.width > 0 && rect.width < 45 && rect.height > 0 && rect.height < 45) {
        continue;
      }
      if (/badge|icon|logo|flag|sprite|avatar/i.test(src)) continue;
      return src;
    }
    return "";
  }

  function meta(selector) {
    const el = document.querySelector(selector);
    return el ? el.getAttribute("content") || "" : "";
  }

  function extractJsonLdProduct() {
    const scripts = document.querySelectorAll('script[type="application/ld+json"]');
    for (const script of scripts) {
      try {
        const parsed = JSON.parse(script.textContent || "{}");
        const list = Array.isArray(parsed) ? parsed : [parsed];
        for (const item of list) {
          if (!item || item["@type"] !== "Product") continue;
          const offers = Array.isArray(item.offers) ? item.offers[0] : item.offers;
          const img = Array.isArray(item.image) ? item.image[0] : item.image;
          return {
            product_name: cleanProductName(item.name || ""),
            brand:
              typeof item.brand === "string"
                ? cleanText(item.brand)
                : cleanText(item.brand?.name || ""),
            image_url: typeof img === "string" && /^https?:\/\//i.test(img) ? img : "",
            current_price:
              offers && (offers.price || offers.lowPrice)
                ? String(offers.price || offers.lowPrice).replace(/[^0-9.]/g, "")
                : "",
            rating: item.aggregateRating?.ratingValue
              ? String(item.aggregateRating.ratingValue)
              : "",
          };
        }
      } catch {
        // Ignore malformed JSON-LD blocks
      }
    }
    return null;
  }

  function isProductLink(href, platform) {
    if (!href) return false;
    if (platform === "Shopee") {
      return (
        /-i\.\d+\.\d+/i.test(href) ||
        /\/product\/\d+\/\d+/i.test(href) ||
        /\/offer\/product_offer\/\d+/i.test(href)
      );
    }
    if (platform === "TikTok Shop") {
      return (
        /\/product\/\d+/i.test(href) ||
        /\/shop\/p\//i.test(href) ||
        /\/pdp\//i.test(href) ||
        /tokopedia\.com\/[^/]+\/[^/?]+/i.test(href)
      );
    }
    return false;
  }

  function extractExternalId(url) {
    const m1 = url.match(/-i\.(\d+)\.(\d+)/i);
    if (m1) return m1[2];
    const m2 = url.match(/\/product\/\d+\/(\d+)/i);
    if (m2) return m2[1];
    const m3 = url.match(/\/offer\/product_offer\/(\d+)/i);
    if (m3) return m3[1];
    const m4 = url.match(/\/product\/(\d+)/i);
    if (m4) return m4[1];
    return "";
  }

  function findCardContainer(anchor) {
    // Walk up a few levels until we find a card that contains a price (Rp) or stops before getting huge.
    let node = anchor;
    for (let depth = 0; depth < 4 && node.parentElement; depth++) {
      const txt = node.innerText || "";
      if (txt.includes("Rp") && txt.length < 700) {
        return node;
      }
      if (node.parentElement.querySelectorAll("a").length > 8) break;
      node = node.parentElement;
    }
    return anchor;
  }

  function extractListingCards(platform) {
    const anchors = Array.from(document.querySelectorAll("a[href]"));
    const seen = new Set();
    const items = [];

    for (const a of anchors) {
      const rawHref = a.getAttribute("href") || "";
      if (!isProductLink(rawHref, platform)) continue;

      const fullUrl = normalizeHref(rawHref);
      if (!fullUrl || seen.has(fullUrl)) continue;

      const card = findCardContainer(a);
      const cardText = cleanText(card.innerText || a.innerText || "");
      if (cardText.length < 4) continue;

      // Pick the best candidate for product name inside the card.
      let title = "";
      const titleEl = card.querySelector(
        '[data-sqe="name"], h2, h3, [class*="name" i], [class*="title" i]'
      );
      if (titleEl && cleanText(titleEl.innerText).length >= 5) {
        title = cleanProductName(titleEl.innerText);
      }
      if (!title) {
        const imgWithAlt = card.querySelector("img[alt]");
        if (imgWithAlt && cleanText(imgWithAlt.getAttribute("alt")).length >= 6) {
          title = cleanProductName(imgWithAlt.getAttribute("alt"));
        }
      }
      if (!title) {
        // Strip price/sold fragments from card text as fallback
        const stripped = cardText.split(/Rp\s*\d/i)[0].trim();
        title = cleanProductName(stripped || cardText);
      }
      if (!title || title.length < 3) continue;

      const price = parseRupiah(cardText);
      const sold = parseSold(cardText);
      const commission = parseCommission(cardText);
      // Avoid confusing commission % with discount %
      const discount = commission ? "" : parseDiscount(cardText);
      const ratingEl = card.querySelector('[class*="rating" i], [class*="star" i]');
      const rating = parseRating(ratingEl ? ratingEl.innerText : "");

      seen.add(fullUrl);
      items.push({
        product_name: title,
        platform,
        external_id: extractExternalId(fullUrl),
        brand: "",
        product_url: fullUrl,
        image_url: bestImageUrl(card),
        current_price: price,
        discount_rate: discount,
        commission_rate: commission,
        rating,
        total_sold: sold,
      });

      if (items.length >= 60) break; // Safe cap per single-page click
    }

    return items;
  }

  function extractDetailPage(platform) {
    const ld = extractJsonLdProduct() || {};
    const bodyText = (document.body?.innerText || "").slice(0, 15000);

    let name =
      ld.product_name ||
      cleanProductName(meta('meta[property="og:title"]')) ||
      cleanProductName(document.querySelector("h1")?.innerText || "") ||
      cleanProductName(document.title || "");

    const img =
      ld.image_url ||
      meta('meta[property="og:image"]') ||
      bestImageUrl(document.querySelector("main") || document.body);

    const price =
      ld.current_price ||
      meta('meta[property="product:price:amount"]').replace(/[^0-9.]/g, "") ||
      parseRupiah(bodyText);

    const sold = parseSold(bodyText);
    const commission = parseCommission(bodyText);
    const discount = parseDiscount(bodyText);
    const rating = ld.rating
      ? String(ld.rating).replace(",", ".")
      : parseRating(bodyText);

    const canonical = normalizeHref(
      document.querySelector('link[rel="canonical"]')?.getAttribute("href") || pageUrl
    );

    if (!name) return [];
    return [
      {
        product_name: name,
        platform,
        external_id: extractExternalId(canonical),
        brand: ld.brand || "",
        product_url: canonical,
        image_url: /^https?:\/\//i.test(img) ? img : "",
        current_price: price,
        discount_rate: discount,
        commission_rate: commission,
        rating,
        total_sold: sold,
      },
    ];
  }

  const platform = detectPlatform(host);
  const isDetail = isProductLink(location.pathname, platform);

  let items = [];
  let mode = "detail";

  if (isDetail) {
    items = extractDetailPage(platform);
    mode = "detail";
  } else {
    items = extractListingCards(platform);
    mode = items.length > 0 ? "listing" : "detail";
    if (items.length === 0) {
      items = extractDetailPage(platform);
    }
  }

  return {
    pageUrl,
    platform,
    mode,
    items,
  };
})();
