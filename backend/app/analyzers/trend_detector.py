"""Trend Detection analyzer (Modul C).

Calculates sales velocity and classifies momentum strictly from timestamped
observations (`product_snapshots`). Never infers a trend from a single total
sales number.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Sequence

from app.models.product_snapshot import ProductSnapshot


@dataclass(frozen=True)
class TrendResult:
    status: str  # emerging | trending | stable | saturated | declining | insufficient_data
    daily_sales_velocity: Decimal | None
    sales_growth_pct: Decimal | None
    observation_count: int
    explanation: str


def detect_trend(
    snapshots: Sequence[ProductSnapshot],
    *,
    competitor_count: int = 0,
) -> TrendResult:
    """Analyze chronological snapshots and return factual velocity + trend status."""
    sold_points = [
        (s.captured_at, s.total_sold)
        for s in sorted(snapshots, key=lambda x: (x.captured_at, x.id or 0))
        if s.total_sold is not None
    ]

    if len(sold_points) < 2:
        return TrendResult(
            status="insufficient_data",
            daily_sales_velocity=None,
            sales_growth_pct=None,
            observation_count=len(sold_points),
            explanation=(
                "Butuh minimal 2 snapshot terjual pada waktu berbeda untuk "
                "menghitung kecepatan penjualan dan tren."
            ),
        )

    first_ts, first_sold = sold_points[0]
    last_ts, last_sold = sold_points[-1]
    elapsed_hours = (last_ts - first_ts).total_seconds() / 3600.0
    if elapsed_hours < 1.0:
        return TrendResult(
            status="insufficient_data",
            daily_sales_velocity=None,
            sales_growth_pct=None,
            observation_count=len(sold_points),
            explanation=(
                "Jarak waktu antar snapshot kurang dari 1 jam; tunggu observasi "
                "berikutnya agar estimasi harian akurat."
            ),
        )

    elapsed_days = elapsed_hours / 24.0
    total_delta = last_sold - first_sold
    overall_daily = total_delta / elapsed_days

    # Growth percentage: compare recent segment velocity vs earlier segment when >= 3 points,
    # otherwise compute percentage increase relative to first observed total_sold.
    growth_pct: float | None = None
    if len(sold_points) >= 3:
        mid = len(sold_points) // 2
        early_days = max((sold_points[mid][0] - sold_points[0][0]).total_seconds() / 86400.0, 1 / 24)
        late_days = max((sold_points[-1][0] - sold_points[mid][0]).total_seconds() / 86400.0, 1 / 24)
        early_vel = (sold_points[mid][1] - sold_points[0][1]) / early_days
        late_vel = (sold_points[-1][1] - sold_points[mid][1]) / late_days
        if early_vel > 0:
            growth_pct = ((late_vel - early_vel) / early_vel) * 100.0
        elif late_vel > 0:
            growth_pct = 100.0
        else:
            growth_pct = 0.0
    elif first_sold > 0:
        growth_pct = (total_delta / first_sold) * 100.0

    vel_dec = Decimal(f"{overall_daily:.2f}")
    growth_dec = Decimal(f"{growth_pct:.2f}") if growth_pct is not None else None

    # Classification rules (transparent and deterministic).
    if total_delta < 0 or (growth_pct is not None and growth_pct <= -25.0):
        status = "declining"
        explanation = (
            f"Kecepatan penjualan melemah ({vel_dec} unit/hari, "
            f"perubahan {growth_dec}%)."
        )
    elif overall_daily >= 20.0 or (
        overall_daily >= 5.0 and growth_pct is not None and growth_pct >= 30.0
    ):
        if competitor_count >= 6 and (growth_pct is None or growth_pct < 15.0):
            status = "saturated"
            explanation = (
                f"Penjualan aktif ({vel_dec} unit/hari), namun sudah ada "
                f"{competitor_count} produk pesaing di kategori yang sama."
            )
        else:
            status = "trending"
            explanation = (
                f"Pertumbuhan penjualan kuat: {vel_dec} unit/hari dari "
                f"{len(sold_points)} snapshot."
            )
    elif overall_daily > 0:
        if competitor_count >= 6:
            status = "saturated"
            explanation = (
                f"Pertumbuhan melambat ({vel_dec} unit/hari) dengan "
                f"{competitor_count} pesaing di kategori ini."
            )
        elif competitor_count <= 3 and (growth_pct is None or growth_pct >= 10.0):
            status = "emerging"
            explanation = (
                f"Mulai naik ({vel_dec} unit/hari) dengan persaingan masih "
                f"rendah ({competitor_count} pesaing)."
            )
        else:
            status = "stable"
            explanation = f"Penjualan tumbuh stabil di {vel_dec} unit/hari."
    else:
        status = "saturated" if competitor_count >= 6 else "stable"
        explanation = (
            "Belum ada kenaikan penjualan yang tercatat di rentang snapshot."
        )

    return TrendResult(
        status=status,
        daily_sales_velocity=vel_dec,
        sales_growth_pct=growth_dec,
        observation_count=len(sold_points),
        explanation=explanation,
    )
