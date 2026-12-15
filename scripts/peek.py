import sys; sys.path.insert(0,'src')
import pandas as pd
from pnl import engine
pd.set_option('display.width',250); pd.set_option('display.max_columns',40)
m=engine.Model(engine.load('data/raw'))
p=m.pnl
print(p[['orders','gross_sales','discounts','returns','net_revenue','gross_margin_pct','contribution','contribution_pct','marketing','opex','net_profit','cac','mer','ship_per_order','fee_rate','refund_rate','discount_rate']].round(3))
s=m.window(m.sku,m.months,'sku'); print(s[['sku','units','net_revenue','contribution','return_rate','contribution_per_unit']].round(2))
c=m.window(m.channel,m.months,'channel'); print(c[['channel','orders','new_customers','marketing','contribution','contribution_after_ads','cac','roas']].round(2))
for mo in m.months[3:]: print(mo,[ (a['title']) for a in m.alerts(mo)])
