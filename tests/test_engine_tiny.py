"""Hand-calculated P&L. If these fail, the money maths is wrong."""
import pytest

approx = lambda v: pytest.approx(v, abs=1e-6)


def test_january_pnl_matches_hand_calculation(tiny):
    j = tiny.pnl.loc["2026-01"]
    assert j.gross_sales == approx(220.0)            # 40 + 2*40 + 100
    assert j.discounts == approx(14.0)               # 4 + 0 + 10
    assert j.shipping_income == approx(6.95)
    assert j.returns == approx(0.0)
    assert j.net_revenue == approx(212.95)           # 220 - 14 + 6.95
    assert j.cogs == approx(66.0)                    # 12 + 24 + 30
    assert j.gross_profit == approx(146.95)
    assert j.shipping_costs == approx(18.0)          # 5 + 7 + 6
    assert j.fulfilment == approx(17.0)              # 3+4+2 per order + 8 fixed
    assert j.payment_fees == approx(7.0)
    assert j.contribution == approx(104.95)          # 146.95 - 18 - 17 - 7
    assert j.marketing == approx(30.0) and j.opex == approx(150.0)
    assert j.net_profit == approx(-75.05)


def test_january_ratios(tiny):
    j = tiny.pnl.loc["2026-01"]
    assert j.new_customers == 1 and j.cac == approx(30.0)
    assert j.mer == approx(212.95 / 30)
    assert j.aov == approx((220 - 14) / 2)
    assert j.gross_margin_pct == approx(146.95 / 212.95)


def test_refund_lands_in_the_month_it_is_issued_and_restock_recovers_cogs(tiny):
    f = tiny.pnl.loc["2026-02"]
    assert f.returns == approx(36.0)
    assert f.net_revenue == approx(100 - 36)         # Feb gross 100, refund 36
    assert f.cogs == approx(30 - 12)                 # sold 30, recovered 12 on the restocked return
    assert f.shipping_costs == approx(6.5 + 6.5)     # carrier + return label
    assert f.contribution == approx(19.3)
    assert f.net_profit == approx(-160.7)


def test_bridge_sums_exactly_to_profit_change(tiny):
    br = tiny.bridge("2026-02")
    assert sum(b["effect"] for b in br) == approx(-160.7 - (-75.05))


def test_sku_and_channel_views_reconcile_to_pnl(tiny):
    for m in tiny.months:
        fixed = tiny.pnl.loc[m, "fulfil_fixed"]
        assert tiny.sku[tiny.sku.month == m].contribution.sum() == approx(tiny.pnl.loc[m, "contribution"] + fixed)
        assert tiny.channel[tiny.channel.month == m].contribution.sum() == approx(tiny.pnl.loc[m, "contribution"] + fixed)
        assert tiny.channel[tiny.channel.month == m].marketing.sum() == approx(tiny.pnl.loc[m, "marketing"])


def test_channel_cac_and_after_ads(tiny):
    m = tiny.channel[(tiny.channel.month == "2026-01") & (tiny.channel.channel == "Meta")].iloc[0]
    assert m.cac == approx(20.0) and m.new_customers == 1
    assert m.contribution_after_ads == approx(m.contribution - 20.0)
