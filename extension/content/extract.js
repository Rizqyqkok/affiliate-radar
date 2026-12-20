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
    const m = String(text).match(/Rp\s*([0-9][0-9.,]*)/i);
    if (!m) return "";
    const digits = m[1].replace(/[^0-9.,]/g, "");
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
    const labeled = String(text).match(
      /(?:rating|penilaian|nilai)[^0-9]{0,12}([0-4][.,]\d|5[.,]0)/i
    );
    const outOfFive = String(text).match(/([0-4][.,]\d|5[.,]0)\s*(?:\/\s*5|dari\s*5)/i);
    const plain = String(text).match(/\b([3-4][.,]\d|5[.,]0)\b/);
    const m = labeled || outOfFive || plain;
    if (!m) return "";
    const val = parseFloat(m[1].replace(",", "."));
    return val >= 0 && val <= 5 ? val.toFixed(1) : "";
  }

  function parseCommission(text) {
    if (!text) return { value: "", raw: "" };
    const m = String(text).match(
      /(?:komisi|commission|comm|rate)[^0-9%]{0,20}(\d{1,2}(?:[.,]\d{1,2})?)\s*%/i
    );
    if (!m) return { value: "", raw: "" };
    const val = parseFloat(m[1].replace(",", "."));
    return val >= 0 && val <= 100
      ? { value: String(val), raw: m[0] }
      : { value: "", raw: "" };
  }

  function parseDiscount(text, stripCommissionRaw = "") {
    if (!text) return "";
    // Remove commission phrase first so "Komisi 11%" is never misread as a discount.
    let sanitized = String(text);
    if (stripCommissionRaw) {
      sanitized = sanitized.replace(stripCommissionRaw, " ");
    }
    const explicit = sanitized.match(
      /(?:diskon|discount|hemat|off)\s*[:\-]?\s*(\d{1,2})\s*%|(\d{1,2})\s*%\s*off/i
    );
    const minus = sanitized.match(/(?:^|\s)-\s*(\d{1,2})\s*%/);
    const val = Number(explicit?.[1] || explicit?.[2] || minus?.[1] || 0);
    return val > 0 && val <= 99 ? String(val) : "";
  }

  function extractRatingFromNode(root) {
    // 1. Explicit rating/star class elements
    const ratingEls = root.querySelectorAll(
      '[class*="rating" i], [class*="star" i], [aria-label*="rating" i], [aria-label*="bintang" i]'
    );
    for (const el of ratingEls) {
      const candidate = parseRating(
        el.getAttribute("aria-label") || el.innerText || ""
      );
      if (candidate) return candidate;
    }
    // 2. Sibling text right next to a star SVG icon (common on Shopee Affiliate Center)
    const svgs = root.querySelectorAll("svg");
    for (const svg of svgs) {
      const parentText = cleanText(svg.parentElement?.innerText || "");
      if (parentText.length > 0 && parentText.length <= 16) {
        const candidate = parseRating(parentText);
        if (candidate) return candidate;
      }
    }
    return "";
  }

  function extractLabeledField(root, labelPatterns) {
    // Looks for label -> value pairs in detail specs (e.g. "Merek: NJW" or two adjacent cells).
    const nodes = root.querySelectorAll("dt, th, label, div, span");
    for (const el of nodes) {
      if (el.children.length > 2) continue;
      const txt = cleanText(el.innerText || "");
      if (!txt || txt.length > 30) continue;
      if (labelPatterns.some((re) => re.test(txt))) {
        const next = el.nextElementSibling;
        if (next) {
          const val = cleanText(next.innerText || "");
          if (val && val !== "-" && val.length <= 100) return val;
        }
      }
    }
    return "";
  }

  const EXCLUDE_CAT = [
    /\bjas\s+hujan\b/,
    /\brain\s*coat\b/,
    /\bnota\s+live\b/,
    /\betalase\s+live\b/,
    /\bbayi\b/,
    /\banak\b/,
    /\btumbler\b/,
    /\bdetergen\b/,
    /\bcooler\b/,
    /\brinso\b/,
    /\bface\s*wash\b/,
    /\bserum\b/,
    /\bsunscreen\b/,
    /\blip\s*tint\b/,
    /\brak\s+troli\b/,
    /\bmug\b/,
    /\bwater\s+bottle\b/,
    /\bcelana\s+pendek\b/,
    /\bshort\s+pants\b/,
    /\bkolor\b/,
    /\bboxer\b/,
  ];

  const CAT_RULES = [
    ["Mukena Modern", [/\bmukena\b/, /\btelekung\b/]],
    ["Baju Lebaran", [/\blebaran\b/, /\bhari\s+raya\b/, /\bidul\s+fitri\b/, /\beid\b/]],
    ["Hijab Daily", [/\bhijab\b/, /\bpashmina\b/, /\bpasmina\b/, /\bsegi\s*empat\b/, /\bvoal\b/, /\bkhimar\b/, /\bbergo\b/, /\bkerudung\b/, /\bjilbab\b/, /\bciput\b/]],
    ["Setelan / One Set", [/\bone\s*set\b/, /\bsetelan\b/, /\bco[\s-]?ord\b/, /\bset\s+dress\b/]],
    ["Knitwear & Cardigan", [/\bknit\w*\b/, /\bcardigan\b/, /\bsweater\b/, /\brajut\b/]],
    ["Outer & Blazer", [/\bblazer\b/, /\bouter\w*\b/, /\blong\s+vest\b/, /\bkimono\b/, /\btrench\b/, /\bjaket\b/]],
    ["Tunik & Long Top", [/\btunik\b/, /\blong\s+top\b/, /\blongline\b/]],
    ["Gamis & Dress", [/\bgamis\b/, /\babaya\b/, /\bkaftan\b/, /\bdres{1,2}\b/, /\bgaun\b/, /\bmaxi\b/]],
    ["Kemeja & Blouse", [/\bkemeja\b/, /\bblouse\b/, /\bshirt\b/, /\batasan\b/]],
    ["Celana Kulot & Loose", [/\bkulot\b/, /\bwide[\s-]?leg\b/, /\bloose\s+pants\b/, /\btrousers\b/, /\bhigh[\s-]?waist\b/, /\bcelana\b/]],
    ["Rok Panjang", [/\brok\b/, /\bplisket\b/, /\bskirt\b/]],
    ["Tas Daily", [/\btote\s*bag\b/, /\bshoulder\s*bag\b/, /\bsling\s*bag\b/, /\btas\b/, /\bhandbag\b/]],
    ["Sepatu & Sandal", [/\bsepatu\b/, /\bsandal\b/, /\bloafers\b/, /\bflat\s*shoes\b/, /\bmules\b/, /\bsneakers\b/]],
    ["Aksesoris Hijab", [/\bbross?\b/, /\bpeniti\b/, /\bmagnet\s+hijab\b/, /\bscrunchie\b/, /\bikat\s+pinggang\b/, /\bbelt\b/]],
    ["Kacamata & Jam Tangan", [/\bkacamata\b/, /\bsunglasses\b/, /\bjam\s+tangan\b/, /\bsmart\s*watch\b/]],
    ["Basic Inner", [/\bmanset\b/, /\binner\b/, /\blegging\b/, /\bdalaman\b/]],
    ["Office Look", [/\bkantor\b/, /\boffice\b/, /\bkerja\b/]],
    ["Sportswear Hijab", [/\bsport\w*\b/, /\bolahraga\b/, /\bgym\b/, /\brunning\b/]],
  ];

  function guessCategory(name) {
    if (!name) return "";
    const low = name.toLowerCase();
    if (EXCLUDE_CAT.some((re) => re.test(low))) return "";
    for (const [cat, pats] of CAT_RULES) {
      if (pats.some((re) => re.test(low))) return cat;
    }
    return "";
  }

  function normalizeHref(href) {
    try {
      const u = new URL(href, location.origin);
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
        const stripped = cardText.split(/Rp\s*\d/i)[0].trim();
        title = cleanProductName(stripped || cardText);
      }
      if (!title || title.length < 3) continue;

      const price = parseRupiah(cardText);
      const sold = parseSold(cardText);
      const comm = parseCommission(cardText);
      const discount = parseDiscount(cardText, comm.raw);
      const rating = extractRatingFromNode(card);

      seen.add(fullUrl);
      items.push({
        product_name: title,
        platform,
        external_id: extractExternalId(fullUrl),
        brand: "",
        category: guessCategory(title),
        product_url: fullUrl,
        image_url: bestImageUrl(card),
        current_price: price,
        discount_rate: discount,
        commission_rate: comm.value,
        rating,
        total_sold: sold,
      });

      if (items.length >= 60) break;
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
    const comm = parseCommission(bodyText);
    const discount = parseDiscount(bodyText, comm.raw);
    const rating = ld.rating
      ? String(ld.rating).replace(",", ".")
      : extractRatingFromNode(document.body) || parseRating(bodyText);

    const brand =
      ld.brand ||
      extractLabeledField(document.body, [/^merek$/i, /^brand$/i]);

    const canonical = normalizeHref(
      document.querySelector('link[rel="canonical"]')?.getAttribute("href") || pageUrl
    );

    if (!name) return [];
    return [
      {
        product_name: name,
        platform,
        external_id: extractExternalId(canonical),
        brand,
        category: guessCategory(name),
        product_url: canonical,
        image_url: /^https?:\/\//i.test(img) ? img : "",
        current_price: price,
        discount_rate: discount,
        commission_rate: comm.value,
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
