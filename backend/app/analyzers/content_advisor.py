"""Data-grounded Content Angle Advisor.

Generates practical affiliate content angles strictly from observed product
attributes, snapshots, scores, and cross-platform comparisons. Never invents
claims that aren't backed by stored fields.
"""
from decimal import Decimal

from app.models import Product, ProductScore


def generate_content_angles(
    product: Product,
    *,
    score: ProductScore | None = None,
    cross_platform_note: str | None = None,
) -> list[dict]:
    angles: list[dict] = []

    if product.discount_rate is not None and product.discount_rate >= Decimal("10"):
        angles.append(
            {
                "angle": "Hook Diskon / Harga Hemat",
                "suggestion": (
                    f'Buka video dengan sorotan diskon {float(product.discount_rate):g}% '
                    f'(harga tercatat Rp{product.current_price:,.0f}).'
                    if product.current_price is not None
                    else f'Sorot potongan harga {float(product.discount_rate):g}% di 3 detik pertama.'
                ),
                "basis": f"Diskon tercatat: {float(product.discount_rate):g}%",
            }
        )

    if score is not None and score.trend_status in ("trending", "emerging"):
        vel = (
            f"+{score.daily_sales_velocity} unit/hari"
            if score.daily_sales_velocity is not None
            else "tren naik"
        )
        angles.append(
            {
                "angle": "Hook Momentum & Social Proof",
                "suggestion": (
                    f'Angkat angle "lagi ramai dicari / mulai naik" lalu demo manfaat '
                    f'utama {product.product_name} dalam 15–30 detik.'
                ),
                "basis": f"Status tren: {score.trend_status} ({vel})",
            }
        )

    if product.rating is not None and product.rating >= Decimal("4.7"):
        angles.append(
            {
                "angle": "Review Jujur & Bukti Kualitas",
                "suggestion": (
                    "Tunjukkan unboxing/uji fungsi langsung untuk memperkuat kepercayaan "
                    "penonton pada produk berating tinggi."
                ),
                "basis": f"Rating tercatat: {float(product.rating):.2f} / 5",
            }
        )

    if product.commission_rate is not None and product.commission_rate >= Decimal("10"):
        angles.append(
            {
                "angle": "Prioritas Konten Multi-Format",
                "suggestion": (
                    "Dengan komisi relatif tinggi, layak dibuatkan 2–3 variasi hook "
                    "(problem-solution, perbandingan, dan Q&A komentar)."
                ),
                "basis": f"Komisi tercatat: {float(product.commission_rate):g}%",
            }
        )

    if cross_platform_note:
        angles.append(
            {
                "angle": "Perbandingan Lintas Marketplace",
                "suggestion": (
                    "Pilih platform dengan kombinasi harga & komisi terbaik untuk CTA "
                    "keranjang kuning / link affiliate."
                ),
                "basis": cross_platform_note,
            }
        )

    if not angles:
        angles.append(
            {
                "angle": "Demo Problem → Solution",
                "suggestion": (
                    f"Tunjukkan masalah sehari-hari yang diselesaikan oleh {product.product_name}. "
                    "Lengkapi harga, diskon, komisi, dan minimal 2 snapshot untuk rekomendasi yang lebih spesifik."
                ),
                "basis": "Data metrik masih minimal (belum ada diskon/tren/rating tinggi tercatat)",
            }
        )

    return angles
