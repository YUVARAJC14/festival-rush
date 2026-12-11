import json
from datetime import date

KEY = json.load(open("answer_key/answer_key.json"))
MINE = json.load(open("my_findings.json"))


def d(s):
    return date.fromisoformat(s)


def overlap_score(mine, true):
    mine, true = set(mine), set(true)
    if not mine:
        return 0.0, 0.0
    hit = len(mine & true)
    return hit / len(mine), hit / len(true)   # precision, recall


points = 0
print("=" * 52)

for n, name, field in [(1, "Promo abuse ring", "p1_ring_customer_ids"),
                       (2, "Refund fraud group", "p2_refund_customer_ids")]:
    true = KEY[f"p{n}"]["ring_customer_ids" if n == 1 else "customer_ids"]
    prec, rec = overlap_score(MINE.get(field, []), true)
    ok = prec >= 0.8 and rec >= 0.8
    points += ok
    print(f"{n}. {name}: precision {prec:.0%}, recall {rec:.0%} -> {'FOUND' if ok else 'MISSED'}")

ok = MINE.get("p3_rider_id") == KEY["p3"]["rider_id"]
points += ok
print(f"3. Impossible rider -> {'FOUND' if ok else 'MISSED'}")

ok = (MINE.get("p4_store_id") == KEY["p4"]["store_id"] and
      abs((d(MINE.get("p4_drop_date", "2000-01-01")) - d(KEY["p4"]["drop_date"])).days) <= 10)
points += ok
print(f"4. Store drop (store and date within 10 days) -> {'FOUND' if ok else 'MISSED'}")

try:
    ok = (abs((d(MINE["p5_window_start"]) - d(KEY["p5"]["window_start"])).days) <= 1 and
          abs((d(MINE["p5_window_end"]) - d(KEY["p5"]["window_end"])).days) <= 1)
except KeyError:
    ok = False
points += ok
print(f"5. Data quality window (within 1 day) -> {'FOUND' if ok else 'MISSED'}")

ok = (MINE.get("p6_promo_code") == KEY["p6"]["promo_code"] and
      abs(MINE.get("p6_never_returned_pct", -999) - KEY["p6"]["never_returned_pct"]) <= 10)
points += ok
print(f"6. Festival misread (promo and never-returned % within 10 points) -> {'FOUND' if ok else 'MISSED'}")

print("=" * 52)
print(f"SCORE: {points} / 6")