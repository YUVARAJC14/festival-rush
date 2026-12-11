import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from db import get_conn

conn = get_conn()
mine = json.load(open("my_findings.json"))

daily = pd.read_sql("SELECT order_ts::date AS day, COUNT(*) AS orders FROM orders GROUP BY 1 ORDER BY 1", conn)
plt.figure(figsize=(11, 4))
plt.plot(pd.to_datetime(daily["day"]), daily["orders"], linewidth=1)
plt.title("Daily orders: festival spikes and the monsoon dip")
plt.ylabel("orders per day")
plt.tight_layout()
plt.savefig("reports/01_daily_orders.png", dpi=150)
plt.close()

sid = int(mine["p4_store_id"])
df = pd.read_sql("""
    SELECT to_char(o.order_ts, 'YYYY-MM') AS month, o.store_id, COUNT(*) AS orders
    FROM orders o
    WHERE o.store_id IN (SELECT store_id FROM stores
                         WHERE city_id = (SELECT city_id FROM stores WHERE store_id = %(s)s))
    GROUP BY 1, 2 ORDER BY 1, 2""", conn, params={"s": sid})
pv = df.pivot(index="month", columns="store_id", values="orders")
ax = pv.plot(figsize=(11, 4), linewidth=1.3)
ax.set_title(f"Monthly orders: store {sid} vs the other stores in its city")
ax.set_ylabel("orders per month")
plt.tight_layout()
plt.savefig("reports/02_store_drop.png", dpi=150)
plt.close()

rr = pd.read_sql("""
    SELECT o.customer_id, 100.0 * COUNT(r.refund_id) / COUNT(*) AS refund_rate
    FROM orders o LEFT JOIN refunds r ON r.order_id = o.order_id
    WHERE o.status = 'delivered'
    GROUP BY 1 HAVING COUNT(*) >= 10""", conn)
plt.figure(figsize=(8, 4))
plt.hist(rr["refund_rate"], bins=40)
plt.title("Refund rate per customer (10+ delivered orders)")
plt.xlabel("% of orders refunded")
plt.ylabel("customers")
plt.tight_layout()
plt.savefig("reports/03_refund_rates.png", dpi=150)
print("Saved 3 charts in reports/")