# Ecom P&L Copilot

A monthly P&L, channel/SKU profitability and "why did profit move?" answers for an ecommerce founder. The numbers come from a **deterministic engine**. The AI layer only **explains** figures the engine computed, and every number in an answer has to cite one.

> **All data is synthetic.** "Tidewell Coffee Co." is a fictional DTC brand. Nothing here is a real business, customer or order.
>
> **Claude integration built in; demo answers generated offline from computed figures.** The live demo's answers come from a deterministic template, not from Claude. The Claude client is written and unit-tested with a fake transport, but it has not been run against the live API (no key was available).

**Live demo:** https://ecom-pnl-copilot-keith-442e.vercel.app · **Code:** https://github.com/keithnkiwane/ecom-pnl-copilot

![Overview](docs/screenshots/01-overview.png)

## The problem

A founder running a Shopify-style store usually sees revenue every day but only learns the real profit weeks after month end, when the bookkeeper's P&L lands. By then the leaks have run for a month: an ad channel getting more expensive, a product that loses money once returns are counted, shipping and processor fees creeping up, a refund spike after one bad batch. Dashboards show revenue and ROAS. They rarely show contribution margin after returns, shipping, 3PL and fees.

## Approach

1. **Numbers are never written by a model.** A pandas engine (`src/pnl/engine.py`) computes the monthly P&L from orders, line items, refunds, ad spend, fees, 3PL and expenses. Definitions are in the module docstring.
2. **The AI explains, and is checked.** The explainer gets only the computed figures as numbered facts (`F1…`). Its answer must cite a fact next to every number. `check_answer` rejects an answer with an uncited or invented number, whoever wrote it (template or Claude).
3. **The demo is static.** `scripts/build_demo.py` exports every table and all 96 preset answers (8 questions x 12 months) to `demo/data.js`. The page is plain HTML, CSS and JS with inline SVG charts, no framework and no npm dependencies.

```
datagen.py  ->  CSV tables  ->  engine.py (P&L, channel, SKU, bridge, alerts)
                                   |                         |
                               explain.py (cited template)   claude.py (Messages API, same facts + same verifier)
                                   |
                         build_demo.py -> demo/data.js -> static pages on Vercel
```

### What the engine produces

Gross sales, discounts, returns, net revenue, COGS, gross margin, shipping and fulfilment, payment fees, contribution margin, marketing, CAC, MER, ROAS, opex and net profit, by month. Plus SKU and channel contribution, and a **month-over-month bridge** that splits the change in net profit into volume, average order value, discounts, returns, COGS, shipping, fulfilment, fees, marketing and opex. The bridge is exact: the pieces add up to the change (tested for every month).

### Problems seeded in the synthetic data (and caught by the engine)

| Problem | Where it shows up |
|---|---|
| Meta CAC rising from mid-year while spend scales | Alerts from Jun; channel view shows Meta losing money after ad spend |
| One SKU (Stoneware Mug Set) loses money once returns are counted | SKU view; "Which SKU should I cut or fix?" |
| Carrier cost per order creeps up from July; processor rate steps up in October | Alerts, "What changed", shipping/fee question |
| Refund spike in September (defective kettle lot plus a late-delivery window) | Net profit falls to about zero in Sep; refund alert |
| Black Friday discounting in November | Discount alert; margin and profit dip |

## Screenshots

| | |
|---|---|
| ![P&L](docs/screenshots/02-pnl-statement.png) | ![Channels and SKUs](docs/screenshots/03-channels-skus.png) |
| ![What changed](docs/screenshots/04-what-changed.png) | ![Ask the P&L](docs/screenshots/05-ask-the-pnl.png) |

## How to run

```bash
pip install -r requirements.txt
export PYTHONPATH=src
python -m pnl.datagen --out data/raw          # synthetic data, deterministic (seed 2026)
python -m pytest -q                            # 24 tests
python -m pnl.cli pnl --month 2026-09          # print a month's P&L
python -m pnl.cli ask --month 2026-09 --q profit            # offline cited answer
ANTHROPIC_API_KEY=... python -m pnl.cli ask --month 2026-09 --q profit --backend claude   # Claude (untested live)
python scripts/build_demo.py && python -m http.server -d demo 8000
```

`ANTHROPIC_MODEL` overrides the default model name in `src/pnl/claude.py`.

## Tests

24 tests: a hand-calculated two-month P&L (every figure worked out by hand), an independent recompute of full-year net profit straight from the CSVs, P&L identities, SKU/channel totals reconciling to the P&L, exact bridge for every month, the seeded problems being present and flagged, deterministic data, the answer verifier, and the Claude request/response handling with a fake transport.

## Limitations (honest list)

- **Synthetic data only.** Realistic in shape, but not calibrated to a real brand. Results say nothing about any real business.
- **The live demo does not call Claude.** Answers are offline templates over computed figures. The Claude client has never hit the real API; its request format follows the public Messages API docs and is tested only against a fake transport. Free-form questions are disabled in the static demo.
- **Cash and timing simplifications.** Refunds are booked in the month they are issued, so the latest month's refunds are still maturing. Payment fees are not returned on refunds. No taxes, no inventory timing (COGS is booked when sold), no multi-currency.
- **Channel view is first-order.** Repeat purchases are not credited back to the channel that acquired the customer, so a channel's contribution after ads understates its lifetime value.
- **SKU and channel contribution excludes fixed 3PL storage, ad spend (for SKUs) and opex.** The totals reconcile to the P&L once fixed 3PL is added back (tested).
- **No real integrations yet.** A production version would read from Shopify, the ad platforms, the 3PL and accounting exports, and would need mapping and data-quality checks for each.

## License

MIT
