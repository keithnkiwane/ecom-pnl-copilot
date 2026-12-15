"""Deterministic P&L engine (pandas). Every number the UI or the AI layer shows comes from here.

Definitions (all on the order-date basis, except refunds which land in the month they are issued):
  gross_sales       sum(qty * unit_price)
  discounts         sum(line_discount)
  shipping_income   shipping charged to customers
  returns           refunds issued in the month
  net_revenue       gross_sales - discounts - returns + shipping_income
  cogs              unit_cogs * qty sold, less COGS recovered on restocked returns
  gross_profit      net_revenue - cogs;  gross_margin_pct = gross_profit / net_revenue
  shipping_costs    carrier cost + return labels
  fulfilment        3PL per-order pick/pack/packaging + 3PL fixed (storage, receiving)
  payment_fees      processor fees (not refunded when an order is refunded)
  contribution      gross_profit - shipping_costs - fulfilment - payment_fees
  marketing         ad spend (Meta + Google + TikTok)
  opex              software + payroll + other
  net_profit        contribution - marketing - opex
  CAC               marketing / new customers;  MER = net_revenue / marketing
  ROAS (channel)    (gross_sales - discounts) attributed to the channel / channel spend
"""
from __future__ import annotations

from pathlib import Path
from statistics import median

import numpy as np
import pandas as pd

_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _lab(m: str) -> str:
    return f"{_MON[int(m[5:7]) - 1]} {m[:4]}"


PAID = ["Meta", "Google", "TikTok"]
CHANNELS = ["Meta", "Google", "TikTok", "Organic", "Email"]
TABLES = ["products", "orders", "order_items", "refunds", "ad_spend", "expenses", "tpl_fixed"]


def load(data_dir) -> dict[str, pd.DataFrame]:
    return {t: pd.read_csv(Path(data_dir) / f"{t}.csv", keep_default_na=False) for t in TABLES}


def _lines(d):
    o = d["orders"].copy()
    o["month"] = o.order_date.str[:7]
    it = d["order_items"].merge(o[["order_id", "month", "channel", "is_new_customer", "shipping_charged"]], on="order_id")
    it["gross"] = it.qty * it.unit_price
    it["net_sales"] = it.gross - it.line_discount
    tot = it.groupby("order_id").net_sales.transform("sum")
    it["ship_income"] = np.where(tot > 0, it.shipping_charged * it.net_sales / tot.where(tot > 0, 1), 0.0)
    it["cogs"] = it.qty * it.unit_cogs
    return it, o


def _refunds(d, orders):
    r = d["refunds"].copy()
    if r.empty:
        r["rmonth"], r["channel"] = [], []
        return r
    r["rmonth"] = r.refund_date.str[:7]
    return r.merge(orders[["order_id", "channel"]], on="order_id")


class Model:
    """Computes every table once from raw data."""

    def __init__(self, d: dict[str, pd.DataFrame]):
        self.d = d
        self.months = sorted(d["ad_spend"].month.unique())
        self.lines, self.orders = _lines(d)
        self.refunds = _refunds(d, self.orders)
        self.pnl = self._pnl()
        self.channel = self._group(["channel"])
        self.sku = self._group(["sku"])

    # ---- monthly P&L
    def _pnl(self) -> pd.DataFrame:
        L, R, d = self.lines, self.refunds, self.d
        g = L.groupby("month").agg(orders=("order_id", "nunique"), units=("qty", "sum"), gross_sales=("gross", "sum"),
                                   discounts=("line_discount", "sum"), shipping_income=("ship_income", "sum"), cogs_sold=("cogs", "sum"),
                                   carrier=("carrier_cost", "sum"), fulfil_orders=("fulfil_cost", "sum"), payment_fees=("payment_fee", "sum"))
        r = R.groupby("rmonth").agg(returns=("amount", "sum"), refund_count=("refund_id", "count"),
                                    cogs_recovered=("cogs_recovered", "sum"), return_labels=("return_shipping", "sum"))
        new = self.orders[self.orders.is_new_customer == 1].groupby("month").size().rename("new_customers")
        newp = self.orders[(self.orders.is_new_customer == 1) & self.orders.channel.isin(PAID)].groupby("month").size().rename("new_customers_paid")
        mk = d["ad_spend"].groupby("month").spend.sum().rename("marketing")
        tpl = d["tpl_fixed"].groupby("month").amount.sum().rename("fulfil_fixed")
        ex = d["expenses"].pivot_table(index="month", columns="category", values="amount", aggfunc="sum").reindex(columns=["Software", "Payroll", "Other"], fill_value=0.0).rename(
            columns={"Software": "software", "Payroll": "payroll", "Other": "other_opex"})
        p = pd.concat([g, r.rename_axis("month"), new, newp, mk, tpl, ex], axis=1).reindex(self.months).fillna(0.0)
        p["net_revenue"] = p.gross_sales - p.discounts - p.returns + p.shipping_income
        p["cogs"] = p.cogs_sold - p.cogs_recovered
        p["gross_profit"] = p.net_revenue - p.cogs
        p["shipping_costs"] = p.carrier + p.return_labels
        p["fulfilment"] = p.fulfil_orders + p.fulfil_fixed
        p["contribution"] = p.gross_profit - p.shipping_costs - p.fulfilment - p.payment_fees
        p["opex"] = p.software + p.payroll + p.other_opex
        p["contribution_after_mkt"] = p.contribution - p.marketing
        p["net_profit"] = p.contribution_after_mkt - p.opex
        return self.derive(p)

    @staticmethod
    def derive(p: pd.DataFrame) -> pd.DataFrame:
        p = p.copy()
        sd = lambda a, b: np.where(b != 0, a / np.where(b != 0, b, 1), np.nan)
        net_sales = p.gross_sales - p.discounts
        p["gross_margin_pct"] = sd(p.gross_profit, p.net_revenue)
        p["contribution_pct"] = sd(p.contribution, p.net_revenue)
        p["net_margin_pct"] = sd(p.net_profit, p.net_revenue)
        p["cac"] = sd(p.marketing, p.new_customers)
        p["cac_paid"] = sd(p.marketing, p.new_customers_paid)
        p["mer"] = sd(p.net_revenue, p.marketing)
        p["roas"] = sd(net_sales, p.marketing) if "marketing" in p else np.nan
        p["aov"] = sd(net_sales, p.orders)
        p["discount_rate"] = sd(p.discounts, p.gross_sales)
        p["refund_rate"] = sd(p.returns, net_sales)
        p["ship_per_order"] = sd(p.carrier, p.orders)
        p["fee_rate"] = sd(p.payment_fees, net_sales + p.shipping_income)
        return p

    # ---- channel / SKU contribution (before fixed 3PL, marketing, opex)
    def _group(self, key: list[str]) -> pd.DataFrame:
        L, R = self.lines, self.refunds
        k = key[0]
        g = L.groupby(["month", k]).agg(orders=("order_id", "nunique"), units=("qty", "sum"), gross_sales=("gross", "sum"),
                                        discounts=("line_discount", "sum"), shipping_income=("ship_income", "sum"), cogs_sold=("cogs", "sum"),
                                        carrier=("carrier_cost", "sum"), fulfil_orders=("fulfil_cost", "sum"), payment_fees=("payment_fee", "sum"))
        r = R.groupby(["rmonth", k]).agg(returns=("amount", "sum"), units_returned=("qty", "sum"),
                                         cogs_recovered=("cogs_recovered", "sum"), return_labels=("return_shipping", "sum"))
        r.index.names = ["month", k]
        t = g.join(r, how="outer").fillna(0.0).reset_index()
        t = t[t.month.isin(self.months)].copy()
        t["net_revenue"] = t.gross_sales - t.discounts - t.returns + t.shipping_income
        t["cogs"] = t.cogs_sold - t.cogs_recovered
        t["shipping_costs"] = t.carrier + t.return_labels
        t["contribution"] = t.net_revenue - t.cogs - t.shipping_costs - t.fulfil_orders - t.payment_fees
        if k == "channel":
            new = self.orders[self.orders.is_new_customer == 1].groupby(["month", "channel"]).size().rename("new_customers").reset_index()
            sp = self.d["ad_spend"].rename(columns={"spend": "marketing"})[["month", "channel", "marketing"]]
            t = t.merge(new, on=["month", "channel"], how="left").merge(sp, on=["month", "channel"], how="outer").fillna(0.0)
            t = t[t.month.isin(self.months)].copy()
            for c in ("net_revenue", "cogs", "shipping_costs", "contribution"):
                t[c] = t[c].fillna(0.0)
            t["contribution_after_ads"] = t.contribution - t.marketing
            net_sales = t.gross_sales - t.discounts
            t["cac"] = np.where(t.new_customers > 0, t.marketing / np.where(t.new_customers > 0, t.new_customers, 1), np.nan)
            t["roas"] = np.where(t.marketing > 0, net_sales / np.where(t.marketing > 0, t.marketing, 1), np.nan)
        else:
            t["return_rate"] = np.where(t.units > 0, t.units_returned / np.where(t.units > 0, t.units, 1), np.nan)
            t["contribution_per_unit"] = np.where(t.units > 0, t.contribution / np.where(t.units > 0, t.units, 1), np.nan)
        return t

    def window(self, table: pd.DataFrame, months: list[str], key: str) -> pd.DataFrame:
        """Sum an additive channel/SKU table over several months and recompute ratios."""
        t = table[table.month.isin(months)].drop(columns=["month"]).groupby(key).sum(numeric_only=True).reset_index()
        for c in ("cac", "roas", "return_rate", "contribution_per_unit"):
            if c in t:
                t = t.drop(columns=[c])
        if key == "channel":
            ns = t.gross_sales - t.discounts
            t["cac"] = np.where(t.new_customers > 0, t.marketing / t.new_customers.where(t.new_customers > 0, 1), np.nan)
            t["roas"] = np.where(t.marketing > 0, ns / t.marketing.where(t.marketing > 0, 1), np.nan)
        else:
            t["return_rate"] = np.where(t.units > 0, t.units_returned / t.units.where(t.units > 0, 1), np.nan)
            t["contribution_per_unit"] = np.where(t.units > 0, t.contribution / t.units.where(t.units > 0, 1), np.nan)
        return t

    def total_row(self) -> pd.Series:
        s = self.pnl.sum(numeric_only=True).to_frame().T
        s.index = ["FY"]
        return self.derive(s).iloc[0]

    # ---- month-over-month bridge (exact: items sum to the change in net profit)
    def bridge(self, month: str) -> list[dict]:
        i = self.months.index(month)
        if i == 0:
            raise ValueError("no prior month")
        a, b = self.pnl.iloc[i - 1], self.pnl.iloc[i]
        o0, o1 = a.orders, b.orders
        per = lambda row, v: row[v] / row.orders
        # signed profit contribution of each per-order line
        lines = [("Average order value and mix", "gross_sales", 1), ("Discounts", "discounts", -1), ("Returns and refunds", "returns", -1),
                 ("Shipping income", "shipping_income", 1), ("Product cost (COGS)", "cogs", -1), ("Carrier shipping and labels", "shipping_costs", -1),
                 ("Fulfilment", "fulfilment", -1), ("Payment fees", "payment_fees", -1)]
        cm0 = a.contribution / o0
        out = [{"driver": "Order volume", "effect": float((o1 - o0) * cm0),
                "detail": f"{int(o1 - o0):+d} orders at last month's contribution per order"}]
        for name, col, sign in lines:
            out.append({"driver": name, "effect": float(sign * o1 * (per(b, col) - per(a, col))),
                        "detail": f"per order {per(a, col):.2f} -> {per(b, col):.2f}"})
        out.append({"driver": "Marketing spend", "effect": float(-(b.marketing - a.marketing)), "detail": f"{a.marketing:.0f} -> {b.marketing:.0f}"})
        out.append({"driver": "Operating expenses", "effect": float(-(b.opex - a.opex)), "detail": f"{a.opex:.0f} -> {b.opex:.0f}"})
        return out

    # ---- deterministic alerts
    def alerts(self, month: str) -> list[dict]:
        i = self.months.index(month)
        P, ch, sk = self.pnl, self.channel, self.sku
        row, out = P.loc[month], []
        if i >= 3:
            base = self.months[max(0, i - 6): i - 2] or self.months[:3]
            for c in PAID:
                cur = ch[(ch.month == month) & (ch.channel == c)].iloc[0]
                prev = ch[ch.month.isin(base) & (ch.channel == c)]
                bcac = prev.marketing.sum() / max(prev.new_customers.sum(), 1)
                if bcac and cur.cac > bcac * 1.15:
                    out.append({"id": f"cac_{c.lower()}", "kind": "CAC", "label": f"{c} acquisition cost is rising", "note": "extra acquisition cost this month vs the earlier baseline", "title": f"{c} CAC is up {cur.cac / bcac - 1:.0%}",
                                "detail": f"{c} CAC ${cur.cac:.2f} vs ${bcac:.2f} average over {_lab(base[0])} to {_lab(base[-1])}.",
                                "impact": float((cur.cac - bcac) * cur.new_customers)})
            win = self.months[max(0, i - 2): i + 1]
            s3 = self.window(sk, win, "sku")
            for _, s in s3[s3.contribution < 0].iterrows():
                out.append({"id": f"sku_{s.sku.lower()}", "kind": "SKU", "label": f"{s.sku} loses money after returns", "note": "contribution lost over the trailing window", "title": f"{s.sku} loses money after returns",
                            "detail": f"{s.sku} contribution -${abs(s.contribution):,.0f} over the last {len(win)} months on {int(s.units)} units; return rate {s.return_rate:.0%}.",
                            "impact": float(s.contribution)})
        b0 = P.iloc[:3]
        if i >= 3:
            bs = b0.carrier.sum() / b0.orders.sum()
            if row.ship_per_order > bs * 1.05:
                out.append({"id": "ship_creep", "kind": "Shipping", "label": "Carrier cost per order is creeping up", "note": "extra shipping cost this month vs the first three months", "title": f"Carrier cost per order is up {row.ship_per_order / bs - 1:.0%}",
                            "detail": f"${row.ship_per_order:.2f} per order vs ${bs:.2f} in the first three months.",
                            "impact": float(-(row.ship_per_order - bs) * row.orders)})
            bf = b0.payment_fees.sum() / (b0.gross_sales.sum() - b0.discounts.sum() + b0.shipping_income.sum())
            if row.fee_rate > bf * 1.05:
                out.append({"id": "fee_creep", "kind": "Fees", "label": "Payment fee rate is creeping up", "note": "extra processor fees this month vs the first three months", "title": f"Payment fee rate is up {row.fee_rate / bf - 1:.0%}",
                            "detail": f"{row.fee_rate:.2%} of sales vs {bf:.2%} in the first three months.",
                            "impact": float(-(row.fee_rate - bf) * (row.gross_sales - row.discounts + row.shipping_income))})
        med = float(P.refund_rate.median())
        if row.refund_rate > med * 1.4:
            out.append({"id": "refund_spike", "kind": "Refunds", "label": "Refunds spiked", "note": "refunds above the twelve-month median this month", "title": f"Refunds spiked to {row.refund_rate:.1%} of sales",
                        "detail": f"{row.refund_rate:.1%} vs a 12-month median of {med:.1%}.", "impact": float(-(row.refund_rate - med) * (row.gross_sales - row.discounts))})
        dmed = float(P.discount_rate.median())
        if row.discount_rate > dmed * 1.5:
            out.append({"id": "discount_heavy", "kind": "Discounts", "label": "Discounting is heavy", "note": "extra discounts above the twelve-month median this month", "title": f"Discounts took {row.discount_rate:.1%} of gross sales",
                        "detail": f"{row.discount_rate:.1%} vs a 12-month median of {dmed:.1%}.", "impact": float(-(row.discount_rate - dmed) * row.gross_sales)})
        return sorted(out, key=lambda a: a["impact"])
