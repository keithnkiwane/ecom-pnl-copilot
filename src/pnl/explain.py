"""Offline explainer: turns computed figures into cited answers.

This is a deterministic TEMPLATE explainer, not a language model. It exists so the static demo can show what a
cited answer looks like without an API key. The Claude-backed path lives in pnl/claude.py and uses the same
facts and the same verifier (check_answer).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .engine import PAID, Model

QUESTIONS = [
    ("profit", "Why did net profit change vs last month?"),
    ("margin", "Why did contribution margin move?"),
    ("sku", "Which SKU should I cut or fix?"),
    ("meta", "Is Meta still worth the spend?"),
    ("refunds", "Are returns and refunds out of control?"),
    ("creep", "Are shipping or payment fees creeping up?"),
    ("scale", "Which paid channel should I scale?"),
    ("fix", "What should I fix first?"),
]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
WORDS = {1: "one", 2: "two", 3: "three"}


def label(m: str) -> str:
    return f"{MON[int(m[5:7]) - 1]} {m[:4]}"


def fmt(kind: str, v: float) -> str:
    if kind == "money":
        return ("-" if round(v) < 0 else "") + f"${abs(v):,.0f}"
    if kind == "money2":
        return ("-" if round(v, 2) < 0 else "") + f"${abs(v):,.2f}"
    if kind == "dmoney":
        return ("+" if v >= 0 else "-") + f"${abs(v):,.0f}"
    if kind == "pct":
        return f"{v * 100:.1f}%"
    if kind == "pct2":
        return f"{v * 100:.2f}%"
    if kind == "pts":
        return ("+" if v >= 0 else "-") + f"{abs(v) * 100:.1f} pts"
    if kind == "x":
        return f"{v:.1f}x"
    if kind == "int":
        return f"{int(round(v)):,}"
    raise ValueError(kind)


class FactSet:
    def __init__(self):
        self.items: list[dict] = []
        self._seen: dict[tuple, int] = {}

    def add(self, name: str, value: float, kind: str) -> str:
        key = (name, kind, round(float(value), 6))
        if key not in self._seen:
            self.items.append({"id": f"F{len(self.items) + 1}", "label": name, "value": float(value), "display": fmt(kind, float(value))})
            self._seen[key] = len(self.items)
        n = self._seen[key]
        return f"{self.items[n - 1]['display']} [F{n}]"


_NUM = re.compile(r"[-+]?\$?\d[\d,]*(?:\.\d+)?(?:%|x| pts)?")
_DATE = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) \d{4}\b")


def _norm(s: str) -> str:
    return s.strip().lstrip("+-")


def check_answer(text: str, facts: list[dict]) -> list[str]:
    """Return a list of problems (empty = every number is a cited, computed figure)."""
    problems = []
    ids = {f["id"]: f for f in facts}
    cited = re.findall(r"\[(F\d+)\]", text)
    if not cited:
        problems.append("no citations")
    for c in cited:
        if c not in ids:
            problems.append(f"unknown citation {c}")
    body = _DATE.sub("", re.sub(r"\[F\d+\]", "", text))
    allowed = {_norm(ids[c]["display"]) for c in cited if c in ids}
    for tok in _NUM.findall(body):
        if _norm(tok) not in allowed:
            problems.append(f"uncited number {tok}")
    return problems


def _sub(model: Model, month: str, n: int) -> list[str]:
    i = model.months.index(month)
    return model.months[max(0, i - n + 1): i + 1]


def answer(model: Model, qid: str, month: str) -> dict:
    P, i = model.pnl, model.months.index(month)
    row = P.loc[month]
    f = FactSet()
    prev = P.iloc[i - 1] if i > 0 else None
    pm = model.months[i - 1] if i > 0 else None
    text = ""

    if qid == "profit":
        if prev is None:
            text = f"{label(month)} is the first month in the window, so there is no prior month to compare. Net profit was {f.add('Net profit', row.net_profit, 'money')}."
        else:
            br = sorted(model.bridge(month), key=lambda b: b["effect"])
            neg = [b for b in br if b["effect"] < 0][:2]
            pos = [b for b in br[::-1] if b["effect"] > 0][:1]
            text = (f"Net profit was {f.add('Net profit ' + label(month), row.net_profit, 'money')} in {label(month)} versus "
                    f"{f.add('Net profit ' + label(pm), prev.net_profit, 'money')} in {label(pm)}, a change of "
                    f"{f.add('Change in net profit', row.net_profit - prev.net_profit, 'dmoney')}. ")
            if neg:
                text += "The biggest drags were:  " + " and ".join(f"{b['driver']} ({f.add(b['driver'] + ' effect', b['effect'], 'dmoney')})" for b in neg) + ". "
            if pos:
                text += f"The biggest help was:  {pos[0]['driver']} ({f.add(pos[0]['driver'] + ' effect', pos[0]['effect'], 'dmoney')}). "
            text += "Each driver is the exact dollar effect on profit, and together they add up to the change."
    elif qid == "margin":
        if prev is None:
            text = f"Contribution margin was {f.add('Contribution margin', row.contribution_pct, 'pct')} in {label(month)}, the first month in the window."
        else:
            cols = [("Discounts", "discounts"), ("Returns", "returns"), ("Product cost", "cogs"), ("Shipping", "shipping_costs"),
                    ("Fulfilment", "fulfilment"), ("Payment fees", "payment_fees")]
            mv = sorted(((n, row[c] / row.gross_sales, prev[c] / prev.gross_sales) for n, c in cols), key=lambda t: -(t[1] - t[2]))
            text = (f"Contribution margin was {f.add('Contribution margin ' + label(month), row.contribution_pct, 'pct')} in {label(month)} versus "
                    f"{f.add('Contribution margin ' + label(pm), prev.contribution_pct, 'pct')} in {label(pm)}, a move of "
                    f"{f.add('Margin change', row.contribution_pct - prev.contribution_pct, 'pts')}. As a share of gross sales, ")
            parts = [f"{n.lower()} went from {f.add(n + ' share ' + label(pm), b, 'pct')} to {f.add(n + ' share ' + label(month), a, 'pct')}" for n, a, b in mv[:2]]
            text += " and ".join(parts) + "."
    elif qid == "sku":
        win = _sub(model, month, 3)
        s = model.window(model.sku, win, "sku").sort_values("contribution")
        w, b = s.iloc[0], s.iloc[-1]
        span = WORDS[len(win)]
        if w.contribution < 0:
            text = (f"{w.sku} is the one to fix or cut. Over the last {span} month{'s' if len(win) > 1 else ''} it sold {f.add(w.sku + ' units', w.units, 'int')} units "
                    f"and its contribution was {f.add(w.sku + ' contribution', w.contribution, 'money')}, because {f.add(w.sku + ' return rate', w.return_rate, 'pct')} "
                    f"of units came back. It earns {f.add(w.sku + ' per unit', w.contribution_per_unit, 'money2')} per unit, against {f.add(b.sku + ' per unit', b.contribution_per_unit, 'money2')} for {b.sku}. "
                    f"A price rise of about {f.add('Break-even price rise', -w.contribution_per_unit, 'money2')} per unit, or fixing breakage, gets it to break-even. "
                    "This view excludes fixed warehouse storage, marketing and operating costs.")
        else:
            text = (f"No SKU loses money in this window. The weakest is {w.sku} at {f.add(w.sku + ' per unit', w.contribution_per_unit, 'money2')} per unit "
                    f"and {f.add(w.sku + ' contribution', w.contribution, 'money')} in total, with a return rate of {f.add(w.sku + ' return rate', w.return_rate, 'pct')}.")
    elif qid == "meta":
        c = model.channel[(model.channel.month == month) & (model.channel.channel == "Meta")].iloc[0]
        base = model.window(model.channel, model.months[:3], "channel").set_index("channel").loc["Meta"]
        if c.contribution_after_ads < 0:
            verdict = "Not at the current CAC."
        else:
            verdict = "Still positive after ad spend, but watch it."
        text = (f"{verdict} In {label(month)} Meta spend was {f.add('Meta spend', c.marketing, 'money')} for a CAC of {f.add('Meta CAC', c.cac, 'money2')}, "
                f"up from {f.add('Meta CAC baseline', base.cac, 'money2')} in the first three months. Meta returned {f.add('Meta ROAS', c.roas, 'x')} on attributed sales, "
                f"and contribution after ad spend was {f.add('Meta contribution after ads', c.contribution_after_ads, 'money')}. "
                f"Across all channels the blended MER was {f.add('Blended MER', row.mer, 'x')}. This is a first-order view; repeat purchases are not credited to Meta.")
    elif qid == "refunds":
        med = float(P.refund_rate.median())
        spike = row.refund_rate > med * 1.4
        rf = model.refunds[model.refunds.rmonth == month].groupby("sku").amount.sum().sort_values(ascending=False)
        top = rf.index[0] if len(rf) else None
        text = (f"{'Yes, this month is a spike. ' if spike else 'No, this month is in the normal range. '}Refunds were {f.add('Refunds', row.returns, 'money')} in {label(month)}, "
                f"{f.add('Refund rate', row.refund_rate, 'pct')} of net sales, against a twelve-month median of {f.add('Median refund rate', med, 'pct')}. ")
        if top:
            text += f"{top} was the largest source at {f.add(top + ' refunds', rf.iloc[0], 'money')}, {f.add(top + ' share of refunds', rf.iloc[0] / rf.sum(), 'pct')} of the month's refunds."
    elif qid == "creep":
        b0 = P.iloc[:3]
        bs = b0.carrier.sum() / b0.orders.sum()
        base_sales = b0.gross_sales.sum() - b0.discounts.sum() + b0.shipping_income.sum()
        bf = b0.payment_fees.sum() / base_sales
        ship_x = (row.ship_per_order - bs) * row.orders
        fee_x = (row.fee_rate - bf) * (row.gross_sales - row.discounts + row.shipping_income)
        if row.ship_per_order < bs * 1.03 and row.fee_rate < bf * 1.03:
            text = (f"No. Carrier cost per order was {f.add('Carrier cost per order', row.ship_per_order, 'money2')} and the payment fee rate "
                    f"{f.add('Payment fee rate', row.fee_rate, 'pct2')}, both within normal range of the first three months ({f.add('Baseline carrier cost per order', bs, 'money2')} and {f.add('Baseline fee rate', bf, 'pct2')}).")
        else:
            text = (f"Yes. Carrier cost per order is {f.add('Carrier cost per order', row.ship_per_order, 'money2')} versus {f.add('Baseline carrier cost per order', bs, 'money2')} in the first three months, "
                    f"about {f.add('Extra carrier cost this month', ship_x, 'money')} extra on {f.add('Orders', row.orders, 'int')} orders. The payment fee rate is {f.add('Payment fee rate', row.fee_rate, 'pct2')} "
                    f"versus {f.add('Baseline fee rate', bf, 'pct2')}, about {f.add('Extra fees this month', fee_x, 'money')} extra. Together that is {f.add('Total creep this month', ship_x + fee_x, 'money')} of contribution gone this month.")
    elif qid == "scale":
        win = _sub(model, month, 3)
        c = model.window(model.channel, win, "channel").set_index("channel").loc[PAID]
        c = c.assign(ret=c.contribution_after_ads / c.marketing).sort_values("ret", ascending=False)
        best, worst = c.index[0], c.index[-1]
        text = (f"Scale {best}. Over the last {WORDS[len(win)]} month{'s' if len(win) > 1 else ''} it returned {f.add(best + ' return per ad dollar', c.loc[best, 'ret'], 'money2')} of contribution after ads for every dollar spent, "
                f"at a CAC of {f.add(best + ' CAC', c.loc[best, 'cac'], 'money2')}. {worst} returned {f.add(worst + ' return per ad dollar', c.loc[worst, 'ret'], 'money2')} at a CAC of {f.add(worst + ' CAC', c.loc[worst, 'cac'], 'money2')}, "
                "so hold or cut it before adding budget. First-order view; excludes repeat purchases.")
    elif qid == "fix":
        al = model.alerts(month)
        if not al:
            text = f"Nothing is flagged in {label(month)}. Net profit was {f.add('Net profit', row.net_profit, 'money')}."
        else:
            top = al[:2]
            text = "Fix first: " + "; then ".join(f"{a['label']} (about {f.add(a['label'] + ' impact', abs(a['impact']), 'money')} {a['note']})" for a in top) + ". Ranked by dollar impact."
    else:
        raise KeyError(qid)
    problems = check_answer(text, f.items)
    assert not problems, (qid, month, problems, text)
    return {"qid": qid, "month": month, "text": text, "facts": f.items, "source": "template", "verified": True}


def all_answers(model: Model) -> dict:
    return {m: {qid: answer(model, qid, m) for qid, _ in QUESTIONS} for m in model.months}
