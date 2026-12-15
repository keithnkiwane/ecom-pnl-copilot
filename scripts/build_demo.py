"""Export everything the static demo needs to demo/data.js (computed by the engine; nothing is typed in by hand)."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from pnl import datagen, engine, explain  # noqa: E402

AI_LABEL = "Claude integration built in; demo answers generated offline from computed figures."


def clean(o):
    if isinstance(o, float):
        return None if math.isnan(o) or math.isinf(o) else round(o, 4)
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if hasattr(o, "item"):
        return clean(o.item())
    return o


def build(data_dir: Path) -> dict:
    model = engine.Model(engine.load(data_dir))
    pnl_cols = [c for c in model.pnl.columns]
    ch = {m: model.channel[model.channel.month == m].drop(columns=["month"]).to_dict("records") for m in model.months}
    sk = {m: model.sku[model.sku.month == m].drop(columns=["month"]).to_dict("records") for m in model.months}
    return clean({
        "meta": {"brand": datagen.BRAND, "synthetic": True, "ai_label": AI_LABEL, "seed": 2026, "window": model.months,
                 "orders": int(len(model.orders)), "note": "ALL DATA IS SYNTHETIC. Fictional brand."},
        "months": model.months,
        "pnl": {m: model.pnl.loc[m, pnl_cols].to_dict() for m in model.months},
        "fy": model.total_row().to_dict(),
        "channel": ch, "sku": sk,
        "products": model.d["products"].to_dict("records"),
        "bridge": {m: model.bridge(m) for m in model.months[1:]},
        "alerts": {m: model.alerts(m) for m in model.months},
        "questions": [{"id": q, "text": t} for q, t in explain.QUESTIONS],
        "answers": explain.all_answers(model),
    })


if __name__ == "__main__":
    data = build(ROOT / "data" / "raw")
    out = ROOT / "demo" / "data.js"
    out.write_text("window.DATA = " + json.dumps(data, separators=(",", ":")) + ";\n")
    print(f"wrote {out} ({out.stat().st_size / 1024:.0f} KB)")
