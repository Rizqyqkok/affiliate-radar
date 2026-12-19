"""Cross-platform product matcher (Modul D: Shopee <-> TikTok Shop).

Uses normalized name tokenization, SequenceMatcher similarity, brand match,
and category match. Always returns a transparent similarity score and reason,
marking uncertain matches as `suggested` for manual confirmation.
"""
from decimal import Decimal
from difflib import SequenceMatcher
import re

from app.models.product import Product

STOP_WORDS = {
    "demo",
    "ori",
    "original",
    "murah",
    "promo",
    "cod",
    "gratis",
    "ongkir",
    "terlaris",
    "viral",
    "dan",
    "untuk",
    "dengan",
    "yang",
    "the",
    "for",
    "with",
}


def normalize_name(name: str) -> str:
    text = re.sub(r"\[demo\]", " ", name, flags=re.IGNORECASE)
    text = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return " ".join(text.split())


def tokenize(name: str) -> set[str]:
    return {
        tok
        for tok in normalize_name(name).split()
        if len(tok) >= 2 and tok not in STOP_WORDS
    }


def compute_match_similarity(a: Product, b: Product) -> tuple[Decimal, str]:
    """Return (similarity_0_to_100, human_explanation)."""
    norm_a = normalize_name(a.product_name)
    norm_b = normalize_name(b.product_name)
    tokens_a = tokenize(a.product_name)
    tokens_b = tokenize(b.product_name)

    seq_ratio = SequenceMatcher(None, norm_a, norm_b).ratio()
    shared = tokens_a & tokens_b
    union = tokens_a | tokens_b
    jaccard = len(shared) / len(union) if union else 0.0

    # Base name similarity (up to 80 pts)
    score = (seq_ratio * 0.45 + jaccard * 0.55) * 80.0
    reasons = []
    if shared:
        reasons.append(f"Kata kunci sama: {', '.join(sorted(shared)[:5])}")

    # Brand bonus (+12 pts)
    if a.brand and b.brand and a.brand.strip().lower() == b.brand.strip().lower():
        score += 12.0
        reasons.append(f"Brand sama ({a.brand})")

    # Category bonus (+8 pts)
    if (
        a.category
        and b.category
        and a.category.strip().lower() == b.category.strip().lower()
    ):
        score += 8.0
        reasons.append(f"Kategori sama ({a.category})")

    clamped = max(0.0, min(100.0, score))
    if not reasons:
        reasons.append(f"Kemiripan teks nama {seq_ratio * 100:.0f}%")
    return Decimal(f"{clamped:.2f}"), "; ".join(reasons)


def build_comparison_note(a: Product, b: Product) -> str:
    """Factual side-by-side insight comparing price & commission between A and B."""
    notes = []
    if a.current_price is not None and b.current_price is not None:
        if a.current_price < b.current_price:
            diff = b.current_price - a.current_price
            notes.append(f"{a.platform_name} lebih murah Rp{diff:,.0f}")
        elif b.current_price < a.current_price:
            diff = a.current_price - b.current_price
            notes.append(f"{b.platform_name} lebih murah Rp{diff:,.0f}")
        else:
            notes.append("Harga sama di kedua platform")

    if a.commission_rate is not None and b.commission_rate is not None:
        if a.commission_rate > b.commission_rate:
            diff = a.commission_rate - b.commission_rate
            notes.append(f"{a.platform_name} unggul komisi +{float(diff):g}%")
        elif b.commission_rate > a.commission_rate:
            diff = b.commission_rate - a.commission_rate
            notes.append(f"{b.platform_name} unggul komisi +{float(diff):g}%")
        else:
            notes.append("Persentase komisi sama")

    return " · ".join(notes) if notes else "Lengkapi harga & komisi di kedua produk untuk perbandingan."
