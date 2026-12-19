"""Explainable Product Opportunity Scoring Engine (Modul B).

Every indicator is scored 0–100 individually and returned with its raw value,
weight %, contribution, and human-readable explanation. Missing inputs stay
NULL (never fabricated as 0) and `data_completeness` tells the user how much
of the 100% weight is backed by real recorded data.
"""
from dataclasses import dataclass
from decimal import Decimal
import math
from typing import Sequence

from app.analyzers.trend_detector import TrendResult, detect_trend
from app.models.product import Product
from app.models.product_snapshot import ProductSnapshot

DEFAULT_WEIGHTS = {
    "sales_velocity": Decimal("25.00"),
    "demand": Decimal("20.00"),
    "commission": Decimal("20.00"),
    "trend_growth": Decimal("15.00"),
    "competition": Decimal("10.00"),
    "quality": Decimal("10.00"),
}


@dataclass(frozen=True)
class ScoreOutput:
    sales_velocity_score: Decimal | None
    demand_score: Decimal | None
    commission_score: Decimal | None
    trend_score: Decimal | None
    competition_score: Decimal | None
    quality_score: Decimal | None
    total_score: Decimal
    data_completeness: Decimal
    trend: TrendResult
    competitor_count: int
    breakdown: dict


def _dec2(value: float) -> Decimal:
    clamped = max(0.0, min(100.0, value))
    return Decimal(f"{clamped:.2f}")


def _score_sales_velocity(daily_velocity: Decimal | None) -> tuple[Decimal | None, str]:
    if daily_velocity is None:
        return None, "Belum tersedia (butuh ≥ 2 snapshot total terjual)."
    v = float(daily_velocity)
    if v <= 0:
        return Decimal("0.00"), "Tidak ada pertumbuhan penjualan harian (≤ 0 unit/hari)."
    # Smooth log scale: 5/day ~ 43, 20/day ~ 68, 50/day ~ 86, 100+/day = 100
    score = min(100.0, (math.log1p(v) / math.log1p(100.0)) * 100.0)
    return _dec2(score), f"Kecepatan penjualan {daily_velocity} unit/hari."


def _score_demand(total_sold: int | None) -> tuple[Decimal | None, str]:
    if total_sold is None:
        return None, "Total terjual belum diisi."
    if total_sold <= 0:
        return Decimal("0.00"), "Total terjual 0."
    # Log scale: 50 ~ 42, 500 ~ 67, 5.000 ~ 92, 10.000+ = 100
    score = min(100.0, (math.log1p(total_sold) / math.log1p(10_000.0)) * 100.0)
    return _dec2(score), f"Total terjual tercatat {total_sold:,} unit."


def _score_commission(commission_rate: Decimal | None) -> tuple[Decimal | None, str]:
    if commission_rate is None:
        return None, "Persentase komisi belum diisi."
    c = float(commission_rate)
    if c <= 0:
        return Decimal("0.00"), "Komisi 0%."
    # 5% -> 40, 10% -> 75, 15%+ -> 100
    if c <= 5.0:
        score = (c / 5.0) * 40.0
    elif c <= 10.0:
        score = 40.0 + ((c - 5.0) / 5.0) * 35.0
    else:
        score = min(100.0, 75.0 + ((c - 10.0) / 5.0) * 25.0)
    return _dec2(score), f"Komisi affiliate {float(commission_rate):g}%."


def _score_trend(trend: TrendResult) -> tuple[Decimal | None, str]:
    mapping = {
        "trending": Decimal("92.00"),
        "emerging": Decimal("82.00"),
        "stable": Decimal("55.00"),
        "saturated": Decimal("35.00"),
        "declining": Decimal("15.00"),
    }
    if trend.status == "insufficient_data":
        return None, trend.explanation
    score = mapping[trend.status]
    if trend.sales_growth_pct is not None and trend.status in ("trending", "emerging"):
        bonus = max(-5.0, min(8.0, float(trend.sales_growth_pct) / 15.0))
        score = _dec2(float(score) + bonus)
    return score, trend.explanation


def _score_competition(competitor_count: int, category: str | None) -> tuple[Decimal, str]:
    """INVERTED score: fewer competing products tracked in the same category = higher opportunity."""
    if competitor_count == 0:
        score = 95.0
    elif competitor_count <= 2:
        score = 82.0
    elif competitor_count <= 5:
        score = 64.0
    elif competitor_count <= 10:
        score = 42.0
    else:
        score = max(15.0, 40.0 - (competitor_count - 10) * 2.5)
    cat_label = f'kategori "{category}"' if category else "tanpa kategori"
    return (
        _dec2(score),
        f"{competitor_count} produk lain di {cat_label} (terbalik: saingan lebih sedikit = skor lebih tinggi).",
    )


def _score_quality(rating: Decimal | None) -> tuple[Decimal | None, str]:
    if rating is None:
        return None, "Rating produk belum diisi."
    r = float(rating)
    if r >= 4.9:
        score = 100.0
    elif r >= 4.7:
        score = 88.0 + ((r - 4.7) / 0.2) * 12.0
    elif r >= 4.5:
        score = 76.0 + ((r - 4.5) / 0.2) * 12.0
    elif r >= 4.0:
        score = 52.0 + ((r - 4.0) / 0.5) * 24.0
    elif r >= 3.0:
        score = 20.0 + ((r - 3.0) / 1.0) * 32.0
    else:
        score = max(0.0, (r / 3.0) * 20.0)
    return _dec2(score), f"Rating produk {r:.2f} / 5.00."


def calculate_product_score(
    product: Product,
    snapshots: Sequence[ProductSnapshot],
    *,
    competitor_count: int = 0,
    weights: dict[str, Decimal] | None = None,
) -> ScoreOutput:
    w = weights or DEFAULT_WEIGHTS
    trend = detect_trend(snapshots, competitor_count=competitor_count)

    sv_score, sv_note = _score_sales_velocity(trend.daily_sales_velocity)
    dm_score, dm_note = _score_demand(product.total_sold)
    cm_score, cm_note = _score_commission(product.commission_rate)
    tr_score, tr_note = _score_trend(trend)
    cp_score, cp_note = _score_competition(competitor_count, product.category)
    ql_score, ql_note = _score_quality(product.rating)

    factors = [
        ("sales_velocity", "Sales Velocity", sv_score, w["sales_velocity"], sv_note),
        ("demand", "Demand / Popularity", dm_score, w["demand"], dm_note),
        ("commission", "Affiliate Commission", cm_score, w["commission"], cm_note),
        ("trend_growth", "Trend Growth", tr_score, w["trend_growth"], tr_note),
        ("competition", "Competition (Inverted)", cp_score, w["competition"], cp_note),
        ("quality", "Product Quality", ql_score, w["quality"], ql_note),
    ]

    available_weight = sum(weight for _, _, sc, weight, _ in factors if sc is not None)
    total_weight = sum(weight for _, _, _, weight, _ in factors)

    if available_weight > 0:
        weighted_sum = sum(
            sc * weight for _, _, sc, weight, _ in factors if sc is not None
        )
        total_score = _dec2(float(weighted_sum / available_weight))
        completeness = _dec2(float((available_weight / total_weight) * Decimal("100")))
    else:
        total_score = Decimal("0.00")
        completeness = Decimal("0.00")

    factor_rows = []
    missing_labels = []
    for key, label, sc, weight, note in factors:
        if sc is None:
            missing_labels.append(label)
            effective_weight = Decimal("0.00")
            contribution = None
        else:
            effective_weight = (
                (weight / available_weight) * Decimal("100")
                if available_weight > 0
                else Decimal("0.00")
            )
            contribution = float(sc * effective_weight / Decimal("100"))
        factor_rows.append(
            {
                "key": key,
                "label": label,
                "score": float(sc) if sc is not None else None,
                "configured_weight": float(weight),
                "effective_weight": round(float(effective_weight), 2),
                "contribution": round(contribution, 2) if contribution is not None else None,
                "available": sc is not None,
                "note": note,
            }
        )

    breakdown = {
        "factors": factor_rows,
        "missing_indicators": missing_labels,
        "data_completeness_pct": float(completeness),
        "trend_explanation": trend.explanation,
        "snapshot_count": len(snapshots),
        "is_demo": bool(product.is_demo),
    }

    return ScoreOutput(
        sales_velocity_score=sv_score,
        demand_score=dm_score,
        commission_score=cm_score,
        trend_score=tr_score,
        competition_score=cp_score,
        quality_score=ql_score,
        total_score=total_score,
        data_completeness=completeness,
        trend=trend,
        competitor_count=competitor_count,
        breakdown=breakdown,
    )
