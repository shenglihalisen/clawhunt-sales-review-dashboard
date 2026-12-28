#!/usr/bin/env python
"""Generate the synthetic sales dataset for the sales-review-dashboard task package.

Pure Python standard library, fixed seed -> byte-identical CSV on every run.
All money is stored as integer cents.
"""
import csv
import json
import os
import random
from datetime import date, timedelta

SEED = 20261228
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "inputs", "data")

STORES = [
    ("S01", "南门店",  1.30, 3950),
    ("S02", "高新店",  1.05, 3800),
    ("S03", "万象店",  1.15, 4100),
    ("S04", "滨江店",  0.90, 3600),
    ("S05", "大学城店", 0.88, 3200),
    ("S06", "机场店",  0.78, 4500),
]
# 大学城店暑假整体闭店改造：7 月、8 月全部停业
CLOSED = {"S05": {(7), (8)}}

MONTH_SEASON = {1: 1.05, 2: 1.12, 3: 0.95, 4: 0.98, 5: 1.06, 6: 1.00,
                7: 1.02, 8: 0.97, 9: 1.08, 10: 1.04, 11: 0.96, 12: 1.15}
# weekday: date.weekday() 0=Mon .. 6=Sun
WEEKDAY = {0: 0.92, 1: 0.90, 2: 0.93, 3: 0.98, 4: 1.10, 5: 1.22, 6: 1.15}
BASE_DAILY_CENTS = 400000  # weight 1.0 store on an average day: 4,000.00 CNY

CATEGORIES = ["欧包", "吐司", "酥点", "饮品", "礼盒"]
# base mix of categories in an ordinary month (gift only sold in festival months)
BASE_MIX = {"欧包": 0.30, "吐司": 0.20, "酥点": 0.18, "饮品": 0.26, "礼盒": 0.06}
GIFT_MONTHS = {1, 2, 9, 10, 12}
GIFT_MIX = {1: 0.14, 2: 0.12, 9: 0.16, 10: 0.10, 12: 0.13}
SUMMER_DRINK = {6: 0.31, 7: 0.33, 8: 0.32}

SKUS = {
    "欧包": [("B01", "海盐芝士欧包", 0.55), ("B02", "黑麦核桃欧包", 0.45)],
    "吐司": [("T01", "北海道生吐司", 0.60), ("T02", "伯爵红茶吐司", 0.40)],
    "酥点": [("P01", "法式蝴蝶酥", 0.52), ("P02", "咸蛋黄可颂", 0.48)],
    "饮品": [("D01", "冷萃美式", 0.58), ("D02", "茉莉奶绿", 0.42)],
    "礼盒": [("G01", "新年伴手礼盒", 0.60), ("G02", "双节双拼礼盒", 0.40)],
}


def month_mix(month):
    """Return {category: share} summing to 1.0 for the given month."""
    if month in GIFT_MONTHS:
        mix = {"欧包": 0.28, "吐司": 0.17, "酥点": 0.16, "饮品": 0.25, "礼盒": GIFT_MIX[month]}
        if month in SUMMER_DRINK:
            mix["饮品"] = SUMMER_DRINK[month]
    else:
        mix = dict(BASE_MIX)
        mix["礼盒"] = 0.0
        if month in SUMMER_DRINK:
            mix["饮品"] = SUMMER_DRINK[month]
    total = sum(mix.values())
    return {k: v / total for k, v in mix.items()}


def allocate(total, shares):
    """Split integer `total` by fractional shares using the largest-remainder method."""
    keys = list(shares)
    s = sum(shares.values())
    if s <= 0:
        return {k: 0 for k in keys}
    exact = {k: total * shares[k] / s for k in keys}
    floors = {k: int(exact[k] // 1) for k in keys}
    rest = total - sum(floors.values())
    order = sorted(keys, key=lambda k: (exact[k] - floors[k]), reverse=True)
    for k in order[:rest]:
        floors[k] += 1
    return floors


def main():
    os.makedirs(DATA, exist_ok=True)
    rnd = random.Random(SEED)

    daily = []
    monthly_store = {}  # (store_id, month) -> [revenue, units, orders, cost, refunds]
    d = date(2025, 1, 1)
    end = date(2025, 12, 31)
    while d <= end:
        m = d.month
        for sid, name, w, aov in STORES:
            if m in CLOSED.get(sid, set()):
                rev = orders = units = cost = refunds = 0
            else:
                factor = w * MONTH_SEASON[m] * WEEKDAY[d.weekday()] * rnd.uniform(0.92, 1.08)
                peak = 1.10 if (m == 12 and d.day >= 20) else 1.0
                rev = int(round(BASE_DAILY_CENTS * factor * peak))
                aov_day = aov * rnd.uniform(0.94, 1.06)
                orders = max(1, int(round(rev / aov_day)))
                units = max(orders, int(round(orders * rnd.uniform(1.45, 1.75))))
                margin = rnd.uniform(0.60, 0.645)
                cost = int(round(rev * (1 - margin)))
                refunds = 0
                if rnd.random() < 0.35:
                    refunds = rnd.randint(1, max(1, orders // 30))
            daily.append((d.isoformat(), sid, name, orders, units, rev, cost, refunds))
            key = (sid, m)
            acc = monthly_store.setdefault(key, [0, 0, 0, 0, 0])
            acc[0] += rev
            acc[1] += units
            acc[2] += orders
            acc[3] += cost
            acc[4] += refunds
        d += timedelta(days=1)

    # ---- sku monthly: split monthly store revenue into categories then SKUs ----
    sku_rows = []
    for sid, name, w, aov in STORES:
        for m in range(1, 13):
            tot_rev, tot_units, _, _, _ = monthly_store[(sid, m)]
            mix = month_mix(m)
            cat_rev = allocate(tot_rev, mix)
            cat_units = allocate(tot_units, mix)
            for cat in CATEGORIES:
                wts = [sw for _, _, sw in SKUS[cat]]
                jitter = [sw * rnd.uniform(0.90, 1.10) for sw in wts]
                skus = SKUS[cat]
                rev_split = allocate(cat_rev[cat], {skus[i][0]: jitter[i] for i in range(len(skus))})
                unit_split = allocate(cat_units[cat], {skus[i][0]: jitter[i] for i in range(len(skus))})
                for sku_id, sku_name, _ in skus:
                    sku_rows.append((f"2025-{m:02d}", sid, sku_id, sku_name, cat,
                                     unit_split[sku_id], rev_split[sku_id]))

    # ---- category monthly: aggregate SKU rows (exact by construction) ----
    cat_rows = {}
    for month, sid, sku_id, sku_name, cat, units, rev in sku_rows:
        k = (month, sid, cat)
        a = cat_rows.setdefault(k, [0, 0])
        a[0] += units
        a[1] += rev

    # ---- targets: annual revenue target per store (some met, some missed) ----
    targets = {}
    tgt_factor = {"S01": 1.03, "S02": 0.97, "S03": 1.01, "S04": 1.06, "S05": 0.93, "S06": 1.02}
    for sid, name, w, aov in STORES:
        annual = sum(monthly_store[(sid, m)][0] for m in range(1, 13))
        targets[sid] = int(round(annual * tgt_factor[sid] / 10000.0)) * 10000  # round to 100 CNY

    # ---- write files ----
    def w(name, header, rows):
        with open(os.path.join(DATA, name), "w", newline="", encoding="utf-8") as f:
            wr = csv.writer(f, lineterminator="\n")
            wr.writerow(header)
            wr.writerows(rows)

    w("sales_daily.csv", ["date", "store_id", "store", "orders", "units", "revenue_cents", "cost_cents", "refunds"], daily)
    w("category_monthly.csv", ["month", "store_id", "category", "units", "revenue_cents"],
      [(m, sid, cat, cat_rows[(m, sid, cat)][0], cat_rows[(m, sid, cat)][1])
       for (m, sid, cat) in sorted(cat_rows)])
    w("sku_monthly.csv", ["month", "store_id", "sku_id", "sku", "category", "units", "revenue_cents"], sku_rows)
    with open(os.path.join(DATA, "targets_2025.json"), "w", encoding="utf-8") as f:
        json.dump({"currency": "CNY", "unit": "cents", "stores": [
            {"store_id": sid, "store": name, "target_revenue_cents": targets[sid]} for sid, name, _, _ in STORES
        ]}, f, ensure_ascii=False, indent=2)
        f.write("\n")

    total_rev = sum(r[5] for r in daily)
    print("daily rows", len(daily), "category rows", len(cat_rows), "sku rows", len(sku_rows))
    print("total revenue CNY %.2f" % (total_rev / 100))
    print("targets", targets)


if __name__ == "__main__":
    main()
