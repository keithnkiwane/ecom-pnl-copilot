"""Checks on the full 12-month synthetic dataset: reconciliation and that the seeded problems are really there and get flagged."""
import json

import pandas as pd
import pytest

from pnl import datagen, engine


def test_independent_recompute_of_net_profit(full_model):
    d = full_model.d
    it, o = d["order_items"], d["orders"]
    inwin = o[o.order_date.str[:7].isin(full_model.months)].order_id
    it = it[it.order_id.isin(inwin)]
    rf = d["refunds"][d["refunds"].refund_date.str[:7].isin(full_model.months)]
    gross = (it.qty * it.unit_price).sum()
    rev = gross - it.line_discount.sum() + o[o.order_id.isin(inwin)].shipping_charged.sum() - rf.amount.sum()
    cogs = (it.qty * it.unit_cogs).sum() - rf.cogs_recovered.sum()
    costs = it.carrier_cost.sum() + rf.return_shipping.sum() + it.fulfil_cost.sum() + it.payment_fee.sum() + d["tpl_fixed"].amount.sum()
    profit = rev - cogs - costs - d["ad_spend"].spend.sum() - d["expenses"].amount.sum()
    assert full_model.pnl.net_profit.sum() == pytest.approx(profit, abs=0.5)


def test_pnl_identities_hold_every_month(full_model):
    p = full_model.pnl
    assert (p.net_revenue - (p.gross_sales - p.discounts - p.returns + p.shipping_income)).abs().max() < 1e-6
    assert (p.net_profit - (p.contribution - p.marketing - p.opex)).abs().max() < 1e-6
    assert (p.contribution - (p.gross_profit - p.shipping_costs - p.fulfilment - p.payment_fees)).abs().max() < 1e-6
    assert len(p) == 12


def test_sku_and_channel_views_reconcile(full_model):
    P = full_model.pnl
    for t in (full_model.sku, full_model.channel):
        got = t.groupby("month").contribution.sum()
        want = P.contribution + P.fulfil_fixed
        assert (got - want).abs().max() < 1e-6
    assert (full_model.channel.groupby("month").marketing.sum() - P.marketing).abs().max() < 1e-6


def test_bridge_is_exact_for_every_month(full_model):
    P = full_model.pnl
    for i, m in enumerate(full_model.months[1:], start=1):
        assert sum(b["effect"] for b in full_model.bridge(m)) == pytest.approx(P.net_profit.iloc[i] - P.net_profit.iloc[i - 1], abs=1e-6)


def test_seed_meta_cac_rises(full_model):
    c = full_model.channel[full_model.channel.channel == "Meta"].set_index("month").cac
    assert c.iloc[-3:].mean() > 1.4 * c.iloc[:3].mean()
    g = full_model.channel[full_model.channel.channel == "Google"].set_index("month").cac
    assert g.iloc[-3:].mean() < 1.15 * g.iloc[:3].mean()


def test_seed_one_sku_loses_money_after_returns(full_model):
    s = full_model.window(full_model.sku, full_model.months, "sku").set_index("sku")
    assert list(s[s.contribution < 0].index) == ["MUGSET"]
    assert s.loc["MUGSET", "return_rate"] > 0.25


def test_seed_cost_creep_and_refund_spike(full_model):
    P = full_model.pnl
    assert P.ship_per_order.iloc[-2] > 1.08 * P.ship_per_order.iloc[:3].mean()
    assert P.fee_rate.iloc[-2] > 1.05 * P.fee_rate.iloc[:3].mean()
    assert P.refund_rate.idxmax() == "2026-09"
    assert P.refund_rate["2026-09"] > 1.5 * P.refund_rate.drop("2026-09").median()


def test_alerts_flag_the_seeded_problems(full_model):
    ids = {m: {a["id"] for a in full_model.alerts(m)} for m in full_model.months}
    assert "refund_spike" in ids["2026-09"]
    assert "cac_meta" in ids["2026-10"] and "ship_creep" in ids["2026-10"] and "fee_creep" in ids["2026-10"]
    assert "discount_heavy" in ids["2026-11"]
    assert not any(i.startswith("cac_google") for s in ids.values() for i in s)


def test_datagen_is_deterministic_and_seed_sensitive():
    a, b, c = datagen.generate(7, 0.05), datagen.generate(7, 0.05), datagen.generate(8, 0.05)
    pd.testing.assert_frame_equal(a["orders"], b["orders"])
    pd.testing.assert_frame_equal(a["order_items"], b["order_items"])
    assert not a["orders"].equals(c["orders"])


def test_synthetic_label_written(tmp_path):
    datagen.write(tmp_path, scale=0.05)
    meta = json.loads((tmp_path / "meta.json").read_text())
    assert meta["synthetic"] is True and "SYNTHETIC" in meta["note"]
