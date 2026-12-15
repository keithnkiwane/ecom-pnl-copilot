import pandas as pd
import pytest

from pnl import datagen, engine


@pytest.fixture(scope="session")
def full_model(tmp_path_factory):
    out = tmp_path_factory.mktemp("raw")
    datagen.write(out)
    return engine.Model(engine.load(out))


@pytest.fixture()
def tiny():
    """Hand-built two-month dataset; every expected number in test_engine_tiny.py was computed by hand."""
    orders = pd.DataFrame([
        dict(order_id=1, order_date="2026-01-05", customer_id=1, is_new_customer=1, channel="Meta", discount_code="X", shipping_charged=6.95),
        dict(order_id=2, order_date="2026-01-20", customer_id=2, is_new_customer=0, channel="Email", discount_code="", shipping_charged=0.0),
        dict(order_id=3, order_date="2026-02-09", customer_id=3, is_new_customer=1, channel="Meta", discount_code="", shipping_charged=0.0),
    ])
    items = pd.DataFrame([
        dict(order_id=1, sku="A", qty=1, unit_price=40.0, unit_cogs=12.0, line_discount=4.0, carrier_cost=5.0, fulfil_cost=3.0, payment_fee=1.5),
        dict(order_id=2, sku="A", qty=2, unit_price=40.0, unit_cogs=12.0, line_discount=0.0, carrier_cost=7.0, fulfil_cost=4.0, payment_fee=3.0),
        dict(order_id=2, sku="B", qty=1, unit_price=100.0, unit_cogs=30.0, line_discount=10.0, carrier_cost=6.0, fulfil_cost=2.0, payment_fee=2.5),
        dict(order_id=3, sku="B", qty=1, unit_price=100.0, unit_cogs=30.0, line_discount=0.0, carrier_cost=6.5, fulfil_cost=2.5, payment_fee=3.2),
    ])
    refunds = pd.DataFrame([dict(refund_id=1, order_id=1, sku="A", qty=1, refund_date="2026-02-03", amount=36.0, reason="x",
                                 restockable=1, cogs_recovered=12.0, return_shipping=6.5)])
    ad = pd.DataFrame([dict(month="2026-01", channel="Meta", spend=20.0), dict(month="2026-01", channel="Google", spend=10.0),
                       dict(month="2026-02", channel="Meta", spend=25.0), dict(month="2026-02", channel="Google", spend=5.0)])
    ex = pd.DataFrame([dict(month=m, category=c, vendor="v", amount=a) for m in ("2026-01", "2026-02") for c, a in (("Software", 50.0), ("Payroll", 100.0))])
    tpl = pd.DataFrame([dict(month="2026-01", line="storage", amount=8.0), dict(month="2026-02", line="storage", amount=8.0)])
    return engine.Model(dict(products=pd.DataFrame(), orders=orders, order_items=items, refunds=refunds, ad_spend=ad, expenses=ex, tpl_fixed=tpl))
