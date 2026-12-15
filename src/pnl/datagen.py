"""Synthetic data generator for a fictional DTC coffee-gear brand.

ALL DATA IS SYNTHETIC. "Tidewell Coffee Co." does not exist; no real customer, order or cost is represented.

Seeded problems a founder would want caught (see README):
  1. Meta Ads CAC rises steadily from mid-year while spend scales.
  2. The stoneware mug set has a negative contribution margin once returns are counted.
  3. Carrier cost per order creeps up from July; the payment processor rate steps up in October.
  4. Refund spike in September: a defective kettle lot plus a late-delivery window (orders 18 Aug - 8 Sep).
  5. Black Friday month (November) discounting drags margin.
"""
from __future__ import annotations

import argparse
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

BRAND = "Tidewell Coffee Co."
WINDOW = [str(pd.Period("2025-12", "M") + i) for i in range(12)]  # reporting window Dec 2025 .. Nov 2026
WARMUP = "2025-11"  # orders only, so Dec refunds have parents
DATA_END = date(2026, 11, 30)

# sku, name, price, unit cogs, base carrier cost (first unit), base return rate
PRODUCTS = [
    ("KETTLE", "Gooseneck Kettle", 79.0, 27.0, 8.5, 0.06),
    ("GRINDER", "Burr Grinder", 119.0, 44.0, 9.5, 0.08),
    ("POUROVER", "Pour-Over Set", 54.0, 16.5, 6.0, 0.05),
    ("MUGSET", "Stoneware Mug Set", 48.0, 21.5, 10.5, 0.32),
    ("BEANS", "Single-Origin Beans", 18.0, 6.0, 4.0, 0.015),
    ("FILTERS", "Paper Filter Pack", 12.0, 2.8, 3.0, 0.01),
    ("SCALE", "Brew Scale", 39.0, 14.0, 5.0, 0.07),
    ("STARTKIT", "Starter Kit", 149.0, 55.0, 11.0, 0.05),
]
SKUS = [p[0] for p in PRODUCTS]
CH_WEIGHTS = {
    "Meta": [0.14, 0.10, 0.12, 0.08, 0.20, 0.10, 0.06, 0.20],
    "Google": [0.18, 0.14, 0.14, 0.05, 0.22, 0.10, 0.09, 0.08],
    "TikTok": [0.06, 0.03, 0.10, 0.30, 0.18, 0.12, 0.05, 0.16],
    "Organic": [0.12, 0.08, 0.12, 0.08, 0.28, 0.14, 0.08, 0.10],
    "Email": [0.06, 0.04, 0.08, 0.08, 0.40, 0.22, 0.06, 0.06],
}
SPEND = {
    "Meta": [12000, 11500, 11800, 13000, 14500, 16500, 19000, 22000, 25000, 27500, 29000, 34000],
    "Google": [9000, 8500, 8500, 9000, 9200, 9500, 9600, 9800, 10000, 10200, 10500, 13000],
    "TikTok": [2500, 2500, 3000, 3500, 4000, 4500, 5000, 5500, 6000, 6500, 7000, 8000],
}
CAC = {  # new customers = spend / CAC (before noise)
    "Meta": [31, 31.5, 31, 32, 33, 35, 39, 43, 48, 52, 55, 57],
    "Google": [28, 28.5, 28, 28.5, 29, 28.5, 29, 29.5, 29, 30, 30.5, 29],
    "TikTok": [24, 24, 23, 24, 25, 25, 26, 26, 27, 27, 28, 27],
}
SEASON_ORG = [1.2, 0.9, 0.9, 0.95, 1.0, 1.05, 1.0, 0.95, 1.0, 1.05, 1.1, 1.6]
SEASON_RET = [1.3, 0.9, 0.85, 0.9, 0.95, 1.0, 0.95, 0.9, 0.95, 1.0, 1.1, 1.5]
CARRIER_CREEP = {7: 1.02, 8: 1.04, 9: 1.08, 10: 1.13, 11: 1.18}  # month index in WINDOW -> multiplier
LOT_START, LOT_END = date(2026, 8, 18), date(2026, 9, 8)
REASONS = {"KETTLE": "Changed mind", "GRINDER": "Not as expected", "POUROVER": "Changed mind", "MUGSET": "Arrived broken",
           "BEANS": "Taste preference", "FILTERS": "Wrong size", "SCALE": "Not as expected", "STARTKIT": "Changed mind"}

SOFTWARE = [("Shopify", 399.0), ("Klaviyo", 450.0), ("Gorgias", 300.0), ("Triple Whale", 249.0), ("Okendo", 119.0),
            ("Postscript", 190.0), ("Google Workspace", 144.0), ("Slack + Notion", 96.0)]
PAYROLL = [("Operations manager (contract)", 4500.0), ("Customer support (contract)", 2000.0),
           ("Designer (freelance)", 1500.0), ("Bookkeeper", 500.0)]
OTHER = [("Insurance", 350.0), ("Accounting + legal", 250.0), ("Misc. admin", 300.0)]


def _month_days(period: str):
    p = pd.Period(period, "M")
    return [date(p.year, p.month, d) for d in range(1, p.days_in_month + 1)]


def generate(seed: int = 2026, scale: float = 1.0) -> dict[str, pd.DataFrame]:
    """Return all tables as DataFrames. scale<1 shrinks volumes (used by fast tests)."""
    rng = np.random.default_rng(seed)
    products = pd.DataFrame(PRODUCTS, columns=["sku", "name", "price", "unit_cogs", "carrier_base", "base_return_rate"])
    price = dict(zip(products.sku, products.price))
    cogs = dict(zip(products.sku, products.unit_cogs))
    ship = dict(zip(products.sku, products.carrier_base))
    base_ret = dict(zip(products.sku, products.base_return_rate))

    orders, items, refunds, spend_rows = [], [], [], []
    n_customers = int(6000 * scale)
    oid = 100000
    rid = 5000

    for period in [WARMUP] + WINDOW:
        j = max(WINDOW.index(period), 0) if period != WARMUP else 0
        in_window = period != WARMUP
        # --- demand by channel
        plan = []  # (channel, is_new, count)
        for ch in ("Meta", "Google", "TikTok"):
            sp = SPEND[ch][j] * rng.uniform(0.97, 1.03)
            cac = CAC[ch][j] * rng.uniform(0.97, 1.03)
            plan.append((ch, 1, int(round(sp / cac * scale))))
            if in_window:
                spend_rows.append({"month": period, "channel": ch, "spend": round(sp * scale, 2)})
        plan.append(("Organic", 1, int(round(230 * (1 + 0.02 * j) * SEASON_ORG[j] * rng.uniform(0.95, 1.05) * scale))))
        n_ret = int(round(n_customers * 0.04 * SEASON_RET[j]))
        plan.append(("Email", 0, int(round(n_ret * 0.7))))
        plan.append(("Organic", 0, n_ret - int(round(n_ret * 0.7))))

        days = _month_days(period)
        dw = np.ones(len(days))
        if period == "2026-11":
            for k, d in enumerate(days):
                if d.day >= 24:
                    dw[k] = 3.0
        dw = dw / dw.sum()

        for ch, is_new, count in plan:
            w = np.array(CH_WEIGHTS[ch]) / sum(CH_WEIGHTS[ch])
            for _ in range(count):
                oid += 1
                if is_new:
                    n_customers += 1
                    cid = n_customers
                else:
                    cid = int(rng.integers(1, max(n_customers - 1, 2)))
                od = days[int(rng.choice(len(days), p=dw))]
                n_items = int(rng.choice([1, 2, 3], p=[0.70, 0.24, 0.06]))
                picks = rng.choice(len(SKUS), size=n_items, replace=False, p=w)
                # discount
                p_code, pcts, pp, code = 0.22, [0.10, 0.15], [0.6, 0.4], "SAVE"
                if period == "2026-11":
                    p_code, pcts, pp, code = 0.78, [0.20, 0.25, 0.30], [0.30, 0.45, 0.25], "BFCM"
                elif period == "2025-12":
                    p_code, pcts, pp, code = 0.40, [0.15, 0.20], [0.6, 0.4], "HOLIDAY"
                elif ch == "Meta" and is_new:
                    p_code = 0.45
                pct = float(rng.choice(pcts, p=pp)) if rng.random() < p_code else 0.0
                lines = []
                for k in picks:
                    sku = SKUS[int(k)]
                    qty = 2 if (sku in ("BEANS", "FILTERS") and rng.random() < 0.25) else 1
                    gross = price[sku] * qty
                    disc = round(gross * pct, 2)
                    lines.append({"sku": sku, "qty": qty, "gross": gross, "disc": disc, "net": gross - disc})
                subtotal = sum(l["net"] for l in lines)
                ship_charged = 6.95 if subtotal < 60 else 0.0
                # carrier cost (creeps from Jul)
                wts = [ship[l["sku"]] * (1 + 0.3 * (l["qty"] - 1)) for l in lines]
                mult = CARRIER_CREEP.get(j, 1.0) if in_window else 1.0
                carrier = (max(wts) + 0.4 * (sum(wts) - max(wts))) * mult * float(rng.lognormal(0, 0.06))
                units = sum(l["qty"] for l in lines)
                fulfil = 2.75 + 0.65 * (units - 1) + 0.90
                rate = 0.0315 if (in_window and j >= 10) else 0.029
                fee = rate * (subtotal + ship_charged) + 0.30
                orders.append({"order_id": oid, "order_date": od.isoformat(), "customer_id": cid, "is_new_customer": is_new,
                               "channel": ch, "discount_code": f"{code}{int(pct*100)}" if pct else "", "shipping_charged": ship_charged})
                for l, wv in zip(lines, wts):
                    sku = l["sku"]
                    items.append({"order_id": oid, "sku": sku, "qty": l["qty"], "unit_price": price[sku], "unit_cogs": cogs[sku],
                                  "line_discount": l["disc"], "carrier_cost": round(carrier * wv / sum(wts), 2),
                                  "fulfil_cost": round(fulfil * l["qty"] / units, 2),
                                  "payment_fee": round(fee * l["net"] / subtotal, 2)})
                    # refunds
                    p = base_ret[sku]
                    reason, restock = REASONS[sku], sku != "MUGSET"
                    if LOT_START <= od <= LOT_END:
                        if sku == "KETTLE":
                            p, reason, restock = 0.42, "Defective unit (lot K-0826)", False
                        else:
                            p, reason = min(p * 1.8, 0.5), "Late delivery"
                    if rng.random() < p:
                        rd = od + timedelta(days=int(rng.integers(6, 31)))
                        if rd <= DATA_END:
                            rid += 1
                            refunds.append({"refund_id": rid, "order_id": oid, "sku": sku, "qty": l["qty"],
                                            "refund_date": rd.isoformat(), "amount": round(l["net"], 2), "reason": reason,
                                            "restockable": int(restock),
                                            "cogs_recovered": round(cogs[sku] * l["qty"], 2) if restock else 0.0,
                                            "return_shipping": 6.50 if restock else 0.0})

    ad = pd.DataFrame(spend_rows)
    exp_rows, tpl_rows = [], []
    for i, m in enumerate(WINDOW):
        for v, a in SOFTWARE:
            amt = a + (25 * i if v == "Klaviyo" else 0)
            exp_rows.append({"month": m, "category": "Software", "vendor": v, "amount": round(amt * scale, 2)})
        for v, a in PAYROLL:
            exp_rows.append({"month": m, "category": "Payroll", "vendor": v, "amount": round(a * scale, 2)})
        for v, a in OTHER:
            exp_rows.append({"month": m, "category": "Other", "vendor": v, "amount": round(a * scale, 2)})
        storage = 1800 + 60 * i + (900 if m == "2026-11" else 0)
        tpl_rows.append({"month": m, "line": "3PL storage", "amount": round(storage * scale, 2)})
        if i in (0, 5, 9):
            tpl_rows.append({"month": m, "line": "3PL inbound receiving", "amount": round(350 * scale, 2)})
    return {"products": products, "orders": pd.DataFrame(orders), "order_items": pd.DataFrame(items),
            "refunds": pd.DataFrame(refunds), "ad_spend": ad, "expenses": pd.DataFrame(exp_rows),
            "tpl_fixed": pd.DataFrame(tpl_rows)}


def write(out: Path, seed: int = 2026, scale: float = 1.0) -> dict[str, pd.DataFrame]:
    out.mkdir(parents=True, exist_ok=True)
    tables = generate(seed, scale)
    for k, df in tables.items():
        df.to_csv(out / f"{k}.csv", index=False)
    (out / "meta.json").write_text(json.dumps({"brand": BRAND, "synthetic": True, "seed": seed, "scale": scale,
                                               "window": WINDOW, "note": "ALL DATA IS SYNTHETIC"}, indent=2))
    return tables


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Generate synthetic Tidewell data (all synthetic).")
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args()
    t = write(Path(a.out), a.seed, a.scale)
    print({k: len(v) for k, v in t.items()})
