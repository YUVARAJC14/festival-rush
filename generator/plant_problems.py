import json
import os
import random
from datetime import date, timedelta

import numpy as np
from faker import Faker
from psycopg2.extras import execute_values

from db import get_conn

KEY_PATH = os.path.join("answer_key", "answer_key.json")
if os.path.exists(KEY_PATH):
    raise SystemExit("Problems are already planted. To start over, run gen_dimensions.py, "
                     "then gen_orders.py, then this script again.")
os.makedirs("answer_key", exist_ok=True)

rng = np.random.default_rng(2026)
random.seed(2026)
Faker.seed(2026)
fake = Faker("en_IN")

conn = get_conn()
cur = conn.cursor()
key = {}


def q(sql, params=None):
    cur.execute(sql, params)
    return cur.fetchall()


def ints(a):
    return [int(x) for x in a]


def recompute_amounts(tbl):
    cur.execute(f"""
        UPDATE payments p
        SET amount = ROUND(s.sub * (1 - COALESCE(pr.discount_pct, 0) / 100.0)
                           + CASE WHEN s.sub < 199 THEN 25 ELSE 0 END, 2)
        FROM (SELECT oi.order_id, SUM(oi.quantity * oi.unit_price) AS sub
              FROM order_items oi JOIN {tbl} t ON t.order_id = oi.order_id
              GROUP BY oi.order_id) s
        JOIN orders o ON o.order_id = s.order_id
        LEFT JOIN promotions pr ON pr.promo_id = o.promo_id
        WHERE p.order_id = s.order_id
    """)


for t in ("order_items", "payments", "refunds"):
    cur.execute(f"CREATE INDEX tmp_ix_{t} ON {t}(order_id)")

promo = dict(q("SELECT code, promo_id FROM promotions"))

# ------------------------------------------------------------------ F
cohort = ints(r[0] for r in q("SELECT DISTINCT customer_id FROM orders WHERE promo_id = %s",
                              (promo["DIWALI25"],)))
base_ids = ints(r[0] for r in q("""
    SELECT DISTINCT customer_id FROM orders
    WHERE order_ts >= '2025-10-10' AND order_ts < '2025-10-22'
      AND (promo_id IS NULL OR promo_id <> %s)""", (promo["DIWALI25"],)))
base_ids = list(set(base_ids) - set(cohort))
gone = ints(rng.choice(cohort, size=int(len(cohort) * 0.65), replace=False))
cur.execute("""CREATE TEMP TABLE tmp_del AS
               SELECT order_id FROM orders
               WHERE customer_id = ANY(%s) AND order_ts >= '2025-10-22'""", (gone,))
for t in ("refunds", "payments", "order_items"):
    cur.execute(f"DELETE FROM {t} x USING tmp_del d WHERE x.order_id = d.order_id")
cur.execute("DELETE FROM orders x USING tmp_del d WHERE x.order_id = d.order_id")


def never_back(ids):
    cur.execute("""SELECT COUNT(DISTINCT customer_id) FROM orders
                   WHERE customer_id = ANY(%s) AND order_ts >= '2025-10-22'""", (ids,))
    return round(100.0 * (1 - cur.fetchone()[0] / len(ids)), 1)


key["p6"] = {"promo_code": "DIWALI25", "cohort_size": len(cohort),
             "never_returned_pct": never_back(cohort),
             "baseline_never_returned_pct": never_back(base_ids)}

# ------------------------------------------------------------------ A
N_RING = 45
ring_rows = [(fake.name(), 1, date(2025, 9, 22) + timedelta(days=int(rng.integers(0, 9))), "referral")
             for _ in range(N_RING)]
ring_ids = ints(r[0] for r in execute_values(
    cur, "INSERT INTO customers (name, city_id, signup_date, channel) VALUES %s RETURNING customer_id",
    ring_rows, fetch=True))
crew = ints(rng.choice([r[0] for r in q("SELECT rider_id FROM riders WHERE city_id = 1")],
                       size=3, replace=False))
cand = [r[0] for r in q("""
    SELECT o.order_id FROM orders o JOIN stores s ON s.store_id = o.store_id
    WHERE s.city_id = 1 AND o.status = 'delivered'
      AND o.order_ts >= '2025-10-05' AND o.order_ts < '2025-12-16'""")]
per = rng.integers(18, 37, size=N_RING)
chosen = ints(rng.choice(cand, size=int(per.sum()), replace=False))
owner = np.repeat(ring_ids, per)
rng.shuffle(owner)
ts_rows = q("SELECT order_id, order_ts FROM orders WHERE order_id = ANY(%s)", (chosen,))
ts_map = dict(ts_rows)
rows = []
for oid, cid in zip(chosen, ints(owner)):
    d = ts_map[oid].replace(hour=0, minute=0, second=0, microsecond=0)
    new_ts = d + timedelta(minutes=int(rng.integers(10, 230)))
    rows.append((oid, cid, promo["RAIN10"], int(rng.choice(crew)), new_ts, int(rng.integers(9, 16))))
cur.execute("""CREATE TEMP TABLE tmp_a (order_id bigint, customer_id int, promo_id int,
               rider_id int, new_ts timestamp, dm int)""")
execute_values(cur, "INSERT INTO tmp_a VALUES %s", rows, page_size=5000)
cur.execute("""UPDATE payments p SET paid_ts = t.new_ts + (p.paid_ts - o.order_ts)
               FROM tmp_a t JOIN orders o ON o.order_id = t.order_id WHERE p.order_id = t.order_id""")
cur.execute("""UPDATE refunds r SET refund_ts = t.new_ts + (r.refund_ts - o.order_ts)
               FROM tmp_a t JOIN orders o ON o.order_id = t.order_id WHERE r.order_id = t.order_id""")
cur.execute("""UPDATE orders o SET customer_id = t.customer_id, promo_id = t.promo_id,
               rider_id = t.rider_id, order_ts = t.new_ts, delivery_minutes = t.dm
               FROM tmp_a t WHERE o.order_id = t.order_id""")
recompute_amounts("tmp_a")
key["p1"] = {"ring_customer_ids": ring_ids, "promo_code": "RAIN10", "shared_rider_ids": crew,
             "orders_moved": len(rows)}

# ------------------------------------------------------------------ B
elig = ints(r[0] for r in q("""SELECT customer_id FROM orders WHERE status = 'delivered'
                               GROUP BY customer_id HAVING COUNT(*) BETWEEN 15 AND 45"""))
grp = ints(rng.choice(elig, size=28, replace=False))
rows = q("""SELECT o.order_id, p.amount, o.order_ts FROM orders o
            JOIN payments p ON p.order_id = o.order_id
            WHERE o.customer_id = ANY(%s) AND o.status = 'delivered'""", (grp,))
cur.execute("""DELETE FROM refunds WHERE order_id IN
               (SELECT order_id FROM orders WHERE customer_id = ANY(%s))""", (grp,))
ref_rows = []
for oid, amt, ts in rows:
    if rng.random() < 0.7:
        ref_rows.append((oid, amt, "missing item" if rng.random() < 0.55 else "damaged item",
                         ts + timedelta(minutes=int(rng.integers(30, 240)))))
execute_values(cur, "INSERT INTO refunds (order_id, amount, reason, refund_ts) VALUES %s", ref_rows)
key["p2"] = {"customer_ids": grp, "refunds_added": len(ref_rows)}

# ------------------------------------------------------------------ D (chosen before C)
sc = int(rng.choice([3, 4]))
sibs = ints(r[0] for r in q("SELECT store_id FROM stores WHERE city_id = %s ORDER BY store_id", (sc,)))
bad_store = int(rng.choice(sibs))
drop_date = date(2026, 1, 25) + timedelta(days=int(rng.integers(0, 32)))

# ------------------------------------------------------------------ C
ghost = int(rng.choice([r[0] for r in q("SELECT rider_id FROM riders WHERE city_id = 7")]))
cand = ints(r[0] for r in q("""
    SELECT o.order_id FROM orders o JOIN stores s ON s.store_id = o.store_id
    WHERE s.city_id <> 7 AND o.status = 'delivered' AND o.store_id <> %s
      AND o.order_ts >= '2026-01-16' AND o.order_ts < '2026-03-31'""", (bad_store,)))
pick = ints(rng.choice(cand, size=500, replace=False))
cur.execute("""UPDATE orders SET rider_id = %s, delivery_minutes = 1 + (order_id %% 4)
               WHERE order_id = ANY(%s)""", (ghost, pick))
key["p3"] = {"rider_id": ghost, "orders_changed": len(pick)}

# ------------------------------------------------------------------ D
others = [s for s in sibs if s != bad_store]
ids = ints(r[0] for r in q("""SELECT order_id FROM orders
                              WHERE store_id = %s AND order_ts >= %s""", (bad_store, drop_date)))
move = [(i, int(rng.choice(others))) for i in ids if rng.random() < 0.65]
cur.execute("CREATE TEMP TABLE tmp_d (order_id bigint, store_id int)")
execute_values(cur, "INSERT INTO tmp_d VALUES %s", move, page_size=5000)
cur.execute("UPDATE orders o SET store_id = t.store_id FROM tmp_d t WHERE o.order_id = t.order_id")
cur.execute("""UPDATE orders SET delivery_minutes = LEAST(delivery_minutes + 14, 120)
               WHERE store_id = %s AND order_ts >= %s AND delivery_minutes IS NOT NULL""",
            (bad_store, drop_date))
key["p4"] = {"store_id": bad_store, "drop_date": str(drop_date), "orders_moved": len(move)}

# ------------------------------------------------------------------ E
w0 = date(2026, 3, 2) + timedelta(days=int(rng.integers(0, 22)))
w1 = w0 + timedelta(days=6)
cur.execute("""UPDATE payments p SET paid_ts = p.paid_ts - INTERVAL '5 hours 30 minutes'
               FROM orders o WHERE o.order_id = p.order_id
                 AND o.order_ts >= %s AND o.order_ts < %s""", (w0, w1 + timedelta(days=1)))
shifted = cur.rowcount
cur.execute("""INSERT INTO payments (order_id, method, amount, paid_ts)
               SELECT p.order_id, p.method, p.amount, p.paid_ts
               FROM payments p JOIN orders o ON o.order_id = p.order_id
               WHERE o.order_ts >= %s AND o.order_ts < %s AND p.payment_id %% 10 < 3""",
            (w0, w1 + timedelta(days=1)))
key["p5"] = {"window_start": str(w0), "window_end": str(w1),
             "payments_shifted": shifted, "payments_duplicated": cur.rowcount}

for t in ("order_items", "payments", "refunds"):
    cur.execute(f"DROP INDEX tmp_ix_{t}")

with open(KEY_PATH, "w") as f:
    json.dump(key, f, indent=2)
conn.commit()
conn.autocommit = True
cur.execute("VACUUM ANALYZE")
conn.close()
print("Planted 6 problems. The answer key is saved. Do not open it yet.")