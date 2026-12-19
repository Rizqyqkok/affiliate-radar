"""Commission & Revenue Projection Analyzer (Modul E).

Formula: Revenue = Clicks × (CVR / 100) × AOV × (Commission / 100).
Always returned with an explicit disclaimer that values are projections.
"""
from decimal import Decimal, ROUND_HALF_UP


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def estimate_revenue(
    *,
    clicks: int,
    conversion_rate_pct: Decimal,
    aov: Decimal,
    commission_rate_pct: Decimal,
) -> dict:
    cvr = conversion_rate_pct / Decimal("100")
    comm = commission_rate_pct / Decimal("100")

    orders = Decimal(clicks) * cvr
    gmv = orders * aov
    estimated_commission = gmv * comm
    epc = estimated_commission / Decimal(clicks) if clicks > 0 else Decimal("0.00")

    # Helpful sensitivity scenarios (0.5x, 1x, 1.5x CVR)
    scenarios = []
    for label, mult in (("Konservatif (0.5× CVR)", Decimal("0.5")), ("Target (1× CVR)", Decimal("1.0")), ("Optimis (1.5× CVR)", Decimal("1.5"))):
        sc_cvr = min(Decimal("100"), conversion_rate_pct * mult)
        sc_orders = Decimal(clicks) * (sc_cvr / Decimal("100"))
        sc_gmv = sc_orders * aov
        sc_rev = sc_gmv * comm
        scenarios.append(
            {
                "label": label,
                "conversion_rate_pct": _money(sc_cvr),
                "estimated_orders": _money(sc_orders),
                "estimated_gmv": _money(sc_gmv),
                "estimated_commission": _money(sc_rev),
            }
        )

    return {
        "clicks": clicks,
        "conversion_rate_pct": _money(conversion_rate_pct),
        "aov": _money(aov),
        "commission_rate_pct": commission_rate_pct,
        "estimated_orders": _money(orders),
        "estimated_gmv": _money(gmv),
        "estimated_commission": _money(estimated_commission),
        "earnings_per_click": _money(epc),
        "scenarios": scenarios,
        "is_projection": True,
        "disclaimer": (
            "Ini adalah proyeksi/estimasi berdasarkan input Anda, bukan jaminan "
            "penghasilan. Conversion rate dan komisi aktual bergantung pada performa "
            "akun, campaign, kategori, serta ketentuan marketplace."
        ),
    }
