"""CLI: print a month's P&L or ask a preset question.

  python -m pnl.cli pnl --month 2026-09
  python -m pnl.cli ask --month 2026-09 --q profit [--backend claude]
"""
from __future__ import annotations

import argparse

from . import claude, engine, explain


def main(argv=None):
    ap = argparse.ArgumentParser(prog="pnl")
    ap.add_argument("cmd", choices=["pnl", "ask"])
    ap.add_argument("--data", default="data/raw")
    ap.add_argument("--month", default="2026-11")
    ap.add_argument("--q", default="profit", choices=[q for q, _ in explain.QUESTIONS])
    ap.add_argument("--backend", default="template", choices=["template", "claude"])
    a = ap.parse_args(argv)
    m = engine.Model(engine.load(a.data))
    if a.cmd == "pnl":
        r = m.pnl.loc[a.month]
        for k in ["gross_sales", "discounts", "returns", "shipping_income", "net_revenue", "cogs", "gross_profit", "shipping_costs", "fulfilment",
                  "payment_fees", "contribution", "marketing", "opex", "net_profit"]:
            print(f"{k:<18}{r[k]:>14,.0f}")
        print(f"{'CAC':<18}{r.cac:>14,.2f}\n{'MER':<18}{r.mer:>14,.2f}")
        return
    ans = explain.answer(m, a.q, a.month)
    if a.backend == "claude":
        qtext = dict(explain.QUESTIONS)[a.q]
        ans = claude.ask_claude(qtext, ans["facts"])
    print(f"[{ans['source']}] {ans['text']}")


if __name__ == "__main__":
    main()
