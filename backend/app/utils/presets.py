"""Curated preset categories tailored to the user's affiliate niche.

Niche: Daily OOTD Wanita Indonesia — Hijab Friendly & Modern.
Kept separate from saved DB categories (`GET /api/products/categories`) so
analytics and existing filters remain grounded in real saved products.
"""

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
