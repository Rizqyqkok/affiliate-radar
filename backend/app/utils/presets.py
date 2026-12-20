"""Curated preset categories & transparent keyword categorizer.

Niche: Daily OOTD Wanita Indonesia — Hijab Friendly & Modern.
Kept separate from saved DB categories (`GET /api/products/categories`) so
analytics and existing filters remain grounded in real saved products.
"""
import re

PRESET_CATEGORIES: tuple[str, ...] = (
    # Hijab
    "Hijab Daily",
    # Atasan
    "Kemeja & Blouse",
    "Tunik & Long Top",
    "Knitwear & Cardigan",
    "Outer & Blazer",
    # Dress & One Set
    "Gamis & Dress",
    "Setelan / One Set",
    # Bawahan
    "Celana Kulot & Loose",
    "Rok Panjang",
    # Pelengkap OOTD
    "Tas Daily",
    "Sepatu & Sandal",
    "Aksesoris Hijab",
    "Kacamata & Jam Tangan",
    # Dalaman
    "Basic Inner",
    # Momen & Aktivitas
    "Office Look",
    "Sportswear Hijab",
    "Baju Lebaran",
    "Mukena Modern",
)

# Products containing these terms are non-fashion / live-checkout placeholders
# and should NOT be forced into an OOTD Hijab category.
_EXCLUDE_PATTERNS = (
    r"\bjas\s+hujan\b",
    r"\brain\s*coat\b",
    r"\bnota\s+live\b",
    r"\betalase\s+live\b",
    r"\bbayi\b",
    r"\banak\b",
    r"\btumbler\b",
    r"\bdetergen\b",
    r"\bcooler\b",
    r"\brinso\b",
    r"\bface\s*wash\b",
    r"\bserum\b",
    r"\bsunscreen\b",
    r"\blip\s*tint\b",
    r"\brak\s+troli\b",
    r"\bmug\b",
    r"\bwater\s+bottle\b",
    r"\bcelana\s+pendek\b",
    r"\bshort\s+pants\b",
    r"\bkolor\b",
    r"\bboxer\b",
)

# Ordered from most specific to most general.
_KEYWORD_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Mukena Modern", (r"\bmukena\b", r"\btelekung\b")),
    ("Baju Lebaran", (r"\blebaran\b", r"\bhari\s+raya\b", r"\bidul\s+fitri\b", r"\beid\b")),
    (
        "Hijab Daily",
        (r"\bhijab\b", r"\bpashmina\b", r"\bpasmina\b", r"\bsegi\s*empat\b", r"\bvoal\b", r"\bkhimar\b", r"\bbergo\b", r"\bkerudung\b", r"\bjilbab\b", r"\bciput\b"),
    ),
    ("Setelan / One Set", (r"\bone\s*set\b", r"\bsetelan\b", r"\bco[\s-]?ord\b", r"\bset\s+dress\b")),
    ("Knitwear & Cardigan", (r"\bknit\w*\b", r"\bcardigan\b", r"\bsweater\b", r"\brajut\b")),
    ("Outer & Blazer", (r"\bblazer\b", r"\bouter\w*\b", r"\blong\s+vest\b", r"\bkimono\b", r"\btrench\b", r"\bjaket\b")),
    ("Tunik & Long Top", (r"\btunik\b", r"\blong\s+top\b", r"\blongline\b")),
    ("Gamis & Dress", (r"\bgamis\b", r"\babaya\b", r"\bkaftan\b", r"\bdres{1,2}\b", r"\bgaun\b", r"\bmaxi\b")),
    ("Kemeja & Blouse", (r"\bkemeja\b", r"\bblouse\b", r"\bshirt\b", r"\batasan\b")),
    ("Celana Kulot & Loose", (r"\bkulot\b", r"\bwide[\s-]?leg\b", r"\bloose\s+pants\b", r"\btrousers\b", r"\bhigh[\s-]?waist\b", r"\bcelana\b")),
    ("Rok Panjang", (r"\brok\b", r"\bplisket\b", r"\bskirt\b")),
    ("Tas Daily", (r"\btote\s*bag\b", r"\bshoulder\s*bag\b", r"\bsling\s*bag\b", r"\btas\b", r"\bhandbag\b")),
    ("Sepatu & Sandal", (r"\bsepatu\b", r"\bsandal\b", r"\bloafers\b", r"\bflat\s*shoes\b", r"\bmules\b", r"\bsneakers\b")),
    ("Aksesoris Hijab", (r"\bbross?\b", r"\bpeniti\b", r"\bmagnet\s+hijab\b", r"\bscrunchie\b", r"\bikat\s+pinggang\b", r"\bbelt\b")),
    ("Kacamata & Jam Tangan", (r"\bkacamata\b", r"\bsunglasses\b", r"\bjam\s+tangan\b", r"\bsmart\s*watch\b")),
    ("Basic Inner", (r"\bmanset\b", r"\binner\b", r"\blegging\b", r"\bdalaman\b")),
    ("Office Look", (r"\bkantor\b", r"\boffice\b", r"\bkerja\b")),
    ("Sportswear Hijab", (r"\bsport\w*\b", r"\bolahraga\b", r"\bgym\b", r"\brunning\b")),
)


def guess_category_from_name(product_name: str | None) -> str | None:
    """Return a matching preset category based on product_name keywords, or None."""
    if not product_name:
        return None
    text = product_name.lower()
    if any(re.search(pat, text) for pat in _EXCLUDE_PATTERNS):
        return None
    for category, patterns in _KEYWORD_RULES:
        if any(re.search(pat, text) for pat in patterns):
            return category
    return None
