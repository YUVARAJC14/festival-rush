import os
import time

import numpy as np
import pandas as pd

from db import get_conn

t0 = time.time()
rng = np.random.default_rng(7)  # fixed seed = reproducible data

DATA_START, DATA_END = "2025-01-01", "2026-06-30"
N_ORDERS = 900_000
DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

# ---------------------------------------------------------------- load dimensions
conn = get_conn()
customers = pd.read_sql("SELECT customer_id, city_id, signup_date FROM customers", conn)
stores = pd.read_sql("SELECT store_id, city_id FROM stores", conn)
riders = pd.read_sql("SELECT rider_id, city_id FROM riders", conn)
cities = pd.read_sql("SELECT city_id, tier FROM cities", conn)
promos = pd.read_sql(
    "SELECT promo_id, code, discount_pct, start_date, end_date FROM promotions ORDER BY promo_id",
    conn,
)
products = pd.read_sql(
    """SELECT p.product_id, p.name, p.price, c.name AS category
       FROM products p JOIN categories c ON c.category_id = p.category_id""",
    conn,
)
products["price"] = products["price"].astype(float)
print(f"Loaded dimensions ({time.time() - t0:.0f}s)")

# ---------------------------------------------------------------- daily demand
all_days = pd.date_range(DATA_START, DATA_END, freq="D")
n_days = len(all_days)

weekday_factor = np.array([0.90, 0.90, 0.92, 0.95, 1.05, 1.20, 1.15])  # Mon..Sun
growth = np.linspace(0.75, 1.25, n_days)  # the business grows over time

FESTIVALS = [  # (name, start, end, demand multiplier)
    ("Pongal 2025", "2025-01-10", "2025-01-15", 2.2),
    ("Tamil New Year 2025", "2025-04-12", "2025-04-14", 1.5),
    ("Diwali 2025", "2025-10-14", "2025-10-20", 2.5),
    ("New Year 2026", "2025-12-29", "2025-12-31", 1.6),
    ("Pongal 2026", "2026-01-10", "2026-01-15", 2.4),
    ("Tamil New Year 2026", "2026-04-12", "2026-04-14", 1.5),
]
festival_mult = np.ones(n_days)
is_festival_day = np.zeros(n_days, dtype=bool)
for name, start, end, mult in FESTIVALS:
    mask = (all_days >= start) & (all_days <= end)
    festival_mult[mask] = mult
    is_festival_day[mask] = True

monsoon_mult = np.where((all_days >= "2025-11-10") & (all_days <= "2025-12-10"), 0.85, 1.0)

weights = weekday_factor[all_days.weekday.to_numpy()] * growth * festival_mult * monsoon_mult
daily_counts = rng.multinomial(N_ORDERS, weights / weights.sum())
day_idx = np.repeat(np.arange(n_days), daily_counts)  # for each order, which day
N = len(day_idx)

# ---------------------------------------------------------------- time of day
hour_w = np.zeros(24)
hour_w[6:24] = [1, 2, 3, 3, 3, 4, 5, 5, 4, 3, 3, 4, 5, 7, 8, 8, 6, 3]  # hours 6..23
hours = rng.choice(24, size=N, p=hour_w / hour_w.sum())
seconds_in_day = hours * 3600 + rng.integers(0, 60, N) * 60 + rng.integers(0, 60, N)
order_ts = all_days.to_numpy()[day_idx] + seconds_in_day.astype("timedelta64[s]")

# ---------------------------------------------------------------- customers
customers["signup_date"] = pd.to_datetime(customers["signup_date"])
cust = customers.sort_values("signup_date").reset_index(drop=True)
activity = rng.lognormal(mean=0.0, sigma=1.0, size=len(cust))  # heavy vs light users
cumw = np.cumsum(activity)
eligible = np.searchsorted(cust["signup_date"].to_numpy(), all_days.to_numpy(), side="right")
assert eligible.min() > 0
limit = cumw[eligible[day_idx] - 1]            # total weight of customers allowed that day
cidx = np.searchsorted(cumw, rng.random(N) * limit, side="right")
order_customer = cust["customer_id"].to_numpy()[cidx]
order_city = cust["city_id"].to_numpy()[cidx]

# ---------------------------------------------------------------- store and rider
store_id = np.zeros(N, dtype=np.int64)
rider_id = np.zeros(N, dtype=np.int64)
for city_id, grp in stores.groupby("city_id"):
    mask = order_city == city_id
    sw = rng.lognormal(0, 0.4, len(grp))       # some stores are busier than others
    store_id[mask] = rng.choice(grp["store_id"].to_numpy(), size=mask.sum(), p=sw / sw.sum())
for city_id, grp in riders.groupby("city_id"):
    mask = order_city == city_id
    rider_id[mask] = rng.choice(grp["rider_id"].to_numpy(), size=mask.sum())

# ---------------------------------------------------------------- status and delivery time
cancelled = rng.random(N) < 0.045
status = np.where(cancelled, "cancelled", "delivered")

tier_base = {"Tier 1": 26, "Tier 2": 21, "Tier 3": 18}
city_base = np.zeros(cities["city_id"].max() + 1)
for r in cities.itertuples():
    city_base[r.city_id] = tier_base[r.tier]
delivery = city_base[order_city] + rng.gamma(3.0, 2.5, N) + 6 * is_festival_day[day_idx]
slow = rng.random(N) < 0.04                    # a few genuinely slow deliveries
delivery = delivery + slow * rng.uniform(15, 40, N)
delivery = np.clip(np.round(delivery), 8, 120)

# ---------------------------------------------------------------- promotions
PROMO_USE = {"WELCOME10": 0.10, "PONGAL20": 0.35, "SUMMER15": 0.20, "FLASH30": 0.40,
             "DIWALI25": 0.35, "RAIN10": 0.12, "NEWYEAR15": 0.25, "PONGAL25": 0.35}
order_date = all_days.to_numpy()[day_idx]
promo = np.full(N, np.nan)
for p in promos.itertuples():
    in_window = (order_date >= np.datetime64(p.start_date)) & (order_date <= np.datetime64(p.end_date))
    take = in_window & np.isnan(promo) & (rng.random(N) < PROMO_USE[p.code])
    promo[take] = p.promo_id

# ---------------------------------------------------------------- orders table
orders = pd.DataFrame({
    "customer_id": order_customer,
    "store_id": store_id,
    "rider_id": pd.Series(np.where(cancelled, np.nan, rider_id)).astype("Int64"),
    "promo_id": pd.Series(promo).astype("Int64"),
    "order_ts": order_ts,
    "status": status,
    "delivery_minutes": pd.Series(np.where(cancelled, np.nan, delivery)).astype("Int64"),
    "is_festival": is_festival_day[day_idx],
})
orders = orders.sort_values("order_ts", kind="stable").reset_index(drop=True)
orders.insert(0, "order_id", np.arange(1, N + 1))
print(f"Orders built: {N:,} ({time.time() - t0:.0f}s)")

# ---------------------------------------------------------------- order items
n_items = rng.choice([1, 2, 3, 4, 5, 6], size=N, p=[0.22, 0.28, 0.22, 0.14, 0.09, 0.05])
item_order = np.repeat(orders["order_id"].to_numpy(), n_items)
item_fest = np.repeat(orders["is_festival"].to_numpy(), n_items)

CAT_W = {"Fruits & Vegetables": 3.0, "Dairy & Eggs": 3.0, "Snacks": 2.2, "Beverages": 1.8,
         "Staples": 2.0, "Bakery": 1.5, "Festival Specials": 0.15, "Personal Care": 0.9,
         "Household": 0.9, "Frozen": 0.9}
SIZE_W = {"Small": 0.3, "Regular": 0.5, "Family": 0.2}
size_of = products["name"].str.extract(r"\((\w+)\)")[0]
pn = (products["category"].map(CAT_W) * size_of.map(SIZE_W)).to_numpy() * rng.lognormal(0, 0.5, len(products))
pf = pn.copy()
pf[(products["category"] == "Festival Specials").to_numpy()] *= 40   # festival shopping
pn, pf = pn / pn.sum(), pf / pf.sum()

total_items = int(n_items.sum())
prod_ids = products["product_id"].to_numpy()
item_product = np.where(item_fest,
                        rng.choice(prod_ids, size=total_items, p=pf),
                        rng.choice(prod_ids, size=total_items, p=pn))
qty = rng.choice([1, 2, 3, 4], size=total_items, p=[0.70, 0.22, 0.06, 0.02])

items = pd.DataFrame({"order_id": item_order, "product_id": item_product, "quantity": qty})
items = items.groupby(["order_id", "product_id"], as_index=False)["quantity"].sum()  # merge repeats
items = items.merge(products[["product_id", "price"]], on="product_id").rename(columns={"price": "unit_price"})
items = items.sort_values(["order_id", "product_id"]).reset_index(drop=True)
items.insert(0, "order_item_id", np.arange(1, len(items) + 1))
print(f"Items built: {len(items):,} ({time.time() - t0:.0f}s)")

# ---------------------------------------------------------------- order totals
items["line"] = items["quantity"] * items["unit_price"]
orders["subtotal"] = orders["order_id"].map(items.groupby("order_id")["line"].sum())

promo_arr = orders["promo_id"].fillna(0).astype(int).to_numpy()
disc_lookup = np.zeros(promos["promo_id"].max() + 1)
disc_lookup[promos["promo_id"].to_numpy()] = promos["discount_pct"].to_numpy()
fee = np.where(orders["subtotal"] < 199, 25.0, 0.0)          # delivery fee on small baskets
orders["amount"] = np.round(orders["subtotal"] * (1 - disc_lookup[promo_arr] / 100) + fee, 2)

# ---------------------------------------------------------------- payments (delivered orders only)
paid = orders[orders["status"] == "delivered"].copy()
M = len(paid)
method = rng.choice(["UPI", "card", "cash_on_delivery", "wallet"], size=M, p=[0.62, 0.18, 0.12, 0.08])
dm = paid["delivery_minutes"].astype(float).to_numpy()
lag = np.where(method == "cash_on_delivery", dm, rng.integers(0, 4, M))
payments = pd.DataFrame({
    "order_id": paid["order_id"].to_numpy(),
    "method": method,
    "amount": paid["amount"].to_numpy(),
    "paid_ts": paid["order_ts"].to_numpy() + pd.to_timedelta(lag, unit="m").to_numpy(),
})
payments.insert(0, "payment_id", np.arange(1, M + 1))

# ---------------------------------------------------------------- refunds (late orders refund more)
late = dm > 45
refund_mask = rng.random(M) < (0.015 + 0.08 * late)
r = paid[refund_mask]
r_late = late[refund_mask]
R = len(r)
reason = np.where(r_late & (rng.random(R) < 0.6), "late delivery",
                  rng.choice(["damaged item", "missing item", "wrong item", "quality issue"], size=R))
refunds = pd.DataFrame({
    "order_id": r["order_id"].to_numpy(),
    "amount": np.round(r["amount"].to_numpy() * rng.uniform(0.2, 1.0, R), 2),
    "reason": reason,
    "refund_ts": r["order_ts"].to_numpy() + pd.to_timedelta(rng.integers(60, 72 * 60, R), unit="m").to_numpy(),
})
refunds.insert(0, "refund_id", np.arange(1, R + 1))
print(f"Payments: {M:,}, refunds: {R:,} ({time.time() - t0:.0f}s)")

# ---------------------------------------------------------------- load into PostgreSQL
cur = conn.cursor()
cur.execute("TRUNCATE refunds, payments, order_items, orders RESTART IDENTITY;")


def copy_csv(df, table, columns):
    path = os.path.join(DATA_DIR, f"{table}.csv")
    df[columns].to_csv(path, index=False, header=False)
    with open(path, "r", encoding="utf-8") as f:
        cur.copy_expert(f"COPY {table} ({', '.join(columns)}) FROM STDIN WITH (FORMAT csv)", f)
    print(f"  loaded {len(df):,} rows into {table}")


copy_csv(orders, "orders", ["order_id", "customer_id", "store_id", "rider_id", "promo_id",
                            "order_ts", "status", "delivery_minutes"])
copy_csv(items, "order_items", ["order_item_id", "order_id", "product_id", "quantity", "unit_price"])
copy_csv(payments, "payments", ["payment_id", "order_id", "method", "amount", "paid_ts"])
copy_csv(refunds, "refunds", ["refund_id", "order_id", "amount", "reason", "refund_ts"])

for table, col in [("orders", "order_id"), ("order_items", "order_item_id"),
                   ("payments", "payment_id"), ("refunds", "refund_id")]:
    cur.execute(f"SELECT setval(pg_get_serial_sequence('{table}', '{col}'), (SELECT MAX({col}) FROM {table}))")

conn.commit()
conn.close()
print(f"Done in {time.time() - t0:.0f} seconds.")