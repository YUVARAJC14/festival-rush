import random
from datetime import date, timedelta

import numpy as np
from faker import Faker
from psycopg2.extras import execute_values

from db import get_conn

SEED = 42  # same seed = same data every time (reproducible)
random.seed(SEED)
np.random.seed(SEED)
Faker.seed(SEED)
fake = Faker("en_IN")

DATA_START = date(2025, 1, 1)
DATA_END = date(2026, 6, 30)


def random_date(start, end):
    return start + timedelta(days=random.randint(0, (end - start).days))


# (name, tier, number of stores, share of customers)
CITIES = [
    ("Chennai", "Tier 1", 8, 0.35),
    ("Coimbatore", "Tier 2", 5, 0.18),
    ("Madurai", "Tier 2", 4, 0.13),
    ("Trichy", "Tier 2", 4, 0.11),
    ("Salem", "Tier 2", 3, 0.08),
    ("Tirunelveli", "Tier 3", 2, 0.05),
    ("Erode", "Tier 3", 2, 0.05),
    ("Vellore", "Tier 3", 2, 0.05),
]

AREAS = ["Central", "North", "South", "East", "West",
         "Market Road", "Bus Stand", "Railway Colony"]

# category -> list of (product, base price in rupees)
CATALOG = {
    "Fruits & Vegetables": [("Tomato", 40), ("Onion", 35), ("Potato", 38),
                            ("Banana", 50), ("Apple", 180), ("Coconut", 30)],
    "Dairy & Eggs": [("Milk", 28), ("Curd", 35), ("Paneer", 90),
                     ("Butter", 55), ("Eggs", 70), ("Ghee", 120)],
    "Snacks": [("Murukku", 45), ("Banana Chips", 60), ("Mixture", 50),
               ("Potato Chips", 20), ("Biscuits", 30), ("Peanut Chikki", 35)],
    "Beverages": [("Filter Coffee", 110), ("Tea Powder", 90), ("Soda", 25),
                  ("Fruit Juice", 60), ("Buttermilk", 20), ("Energy Drink", 85)],
    "Staples": [("Ponni Rice", 60), ("Toor Dal", 140), ("Sunflower Oil", 150),
                ("Sugar", 45), ("Salt", 20), ("Idli Batter", 55)],
    "Bakery": [("Bread", 40), ("Bun", 25), ("Rusk", 45),
               ("Cake Slice", 60), ("Puff", 30), ("Cookies", 50)],
    "Festival Specials": [("Mysore Pak", 180), ("Adhirasam", 150), ("Laddu", 160),
                          ("Pongal Pack", 220), ("Diwali Sweet Box", 350),
                          ("Murukku Gift Pack", 200)],
    "Personal Care": [("Soap", 35), ("Shampoo", 110), ("Toothpaste", 80),
                      ("Face Wash", 120), ("Hair Oil", 95), ("Deodorant", 150)],
    "Household": [("Detergent", 90), ("Dish Wash", 70), ("Floor Cleaner", 110),
                  ("Garbage Bags", 60), ("Tissue", 45), ("Candles", 30)],
    "Frozen": [("Frozen Peas", 80), ("Ice Cream", 120), ("Parotta", 90),
               ("Frozen Fries", 130), ("Chicken Nuggets", 220), ("Frozen Idli", 100)],
}
SIZES = [("Small", 0.6), ("Regular", 1.0), ("Family", 1.8)]

# (code, discount %, start, end)
PROMOTIONS = [
    ("WELCOME10", 10, date(2025, 1, 1), date(2026, 6, 30)),
    ("PONGAL20", 20, date(2025, 1, 8), date(2025, 1, 16)),
    ("SUMMER15", 15, date(2025, 4, 1), date(2025, 5, 31)),
    ("FLASH30", 30, date(2025, 6, 1), date(2025, 6, 3)),
    ("DIWALI25", 25, date(2025, 10, 10), date(2025, 10, 21)),
    ("RAIN10", 10, date(2025, 10, 1), date(2025, 12, 15)),
    ("NEWYEAR15", 15, date(2025, 12, 28), date(2026, 1, 2)),
    ("PONGAL25", 25, date(2026, 1, 8), date(2026, 1, 16)),
]

N_CUSTOMERS = 60_000
RIDERS_PER_STORE = 8

conn = get_conn()
cur = conn.cursor()

# Start clean so the script can be re-run safely.
cur.execute("""
    TRUNCATE cities, stores, customers, categories, products,
             riders, promotions, orders, order_items, payments, refunds
    RESTART IDENTITY CASCADE;
""")

# --- cities ---
execute_values(cur, "INSERT INTO cities (name, tier) VALUES %s",
               [(c[0], c[1]) for c in CITIES])

# --- stores ---
stores = []
for city_id, (name, tier, n_stores, _) in enumerate(CITIES, start=1):
    for area in random.sample(AREAS, n_stores):
        stores.append((city_id, f"{name} {area}",
                       random_date(date(2022, 1, 1), date(2024, 12, 31))))
execute_values(cur, "INSERT INTO stores (city_id, name, opened_date) VALUES %s", stores)

# --- categories and products ---
execute_values(cur, "INSERT INTO categories (name) VALUES %s",
               [(c,) for c in CATALOG])
products = []
for category_id, (cat, items) in enumerate(CATALOG.items(), start=1):
    for item, base in items:
        for size, factor in SIZES:
            products.append((category_id, f"{item} ({size})",
                             round(base * factor)))
execute_values(cur, "INSERT INTO products (category_id, name, price) VALUES %s", products)

# --- riders: a fixed number per store, in the store's city ---
riders = []
for city_id, _, n_stores, _ in [(i + 1, *c[1:]) for i, c in enumerate(CITIES)]:
    for _ in range(n_stores * RIDERS_PER_STORE):
        riders.append((city_id, fake.name(),
                       random_date(date(2022, 1, 1), date(2024, 12, 31))))
execute_values(cur, "INSERT INTO riders (city_id, name, joined_date) VALUES %s", riders)

# --- promotions ---
execute_values(cur, "INSERT INTO promotions (code, discount_pct, start_date, end_date) VALUES %s",
               PROMOTIONS)

# --- customers ---
city_ids = list(range(1, len(CITIES) + 1))
city_weights = [c[3] for c in CITIES]
chosen_cities = np.random.choice(city_ids, size=N_CUSTOMERS, p=city_weights)
channels = np.random.choice(["app", "web", "referral", "ads"], size=N_CUSTOMERS,
                            p=[0.55, 0.20, 0.15, 0.10])
customers = [
    (fake.name(), int(chosen_cities[i]),
     random_date(date(2023, 1, 1), DATA_END), str(channels[i]))
    for i in range(N_CUSTOMERS)
]
execute_values(cur, "INSERT INTO customers (name, city_id, signup_date, channel) VALUES %s",
               customers, page_size=5000)

conn.commit()
conn.close()
print("Done: company dimensions generated.")