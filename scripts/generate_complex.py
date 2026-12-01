"""Complex source files — landing CSVs + calendar-bucket defects, 2023 to today.

Writes, per business date, to the landing folder (or any folder you pass):
  {sales,inventory,item_master,store_master}_YYYYMMDD.csv

Every value depends only on the date and fixed ids: random draws come from
``random.Random(seed)`` seeded with the date ordinal and the store, and stock levels are a
closed-form function of the date (no replay from an anchor day). So one day, five days or
the whole history give byte-identical files, and a day costs the same to generate whether
it is 2023-01-01 or today. The daily DAG (``generate_landing_day``) and the history writer
(``generate_history.py``) both call ``generate_pipeline_days``.

Transaction defects are deterministic from the calendar date alone
(``date.toordinal() % 5`` exclusive buckets); any five consecutive days contain every bucket.

  0 outliers | 1 null ITEM_ID | 2 neg qty | 3 orphan | 4 dup line

SCD events (DIM_ITEM, DIM_LOCN, hierarchy renames, SCD1 descriptions, member changes) and the
trading story live in ``report_profile.py``. The original evidence events are kept: store 1008
moves Spokane -> Portland from ``SCD2_FROM`` (2026-11-13), item 100011 description changes from
2026-11-14.

Run from the project folder:
    python scripts\\generate_complex.py          (the five evidence days 10-14 Nov 2026)
    python scripts\\generate_history.py          (every day from 2023-01-01, see that file)
"""
from __future__ import annotations

import csv
import random
import zlib
from datetime import date, datetime, timezone
from pathlib import Path

import report_profile as profile

ROOT = Path(__file__).resolve().parent.parent
LANDING_DIR = ROOT / "data" / "landing"
STORE_DIR = ROOT / "data" / "store"
DEFECT_LOG_PATH = STORE_DIR / "defect_log.txt"
SCD2_FROM = date(2026, 11, 13)
SCD1_FROM = date(2026, 11, 14)

PIPELINE_DATES = [date(2026, 11, d) for d in (10, 11, 12, 13, 14)]
# Base per-store txn counts cycle 12,14,16,18,20 (sum 400 per day before the story factors).
TXNS_PATTERN = (12, 14, 16, 18, 20)
REGULAR_ITEMS = 199
STOCKED_PER_STORE = 80
MEMBERS = 6000
MEMBER_SHARE = 0.78
TAX_RATE = 0.08

DEPARTMENTS = [
    ("D01", "Grocery", "FOOD", [
        ("C10", "Dairy", [("SC101", "Milk"), ("SC102", "Eggs"), ("SC103", "Cheese")]),
        ("C20", "Bakery", [("SC201", "Bread"), ("SC202", "Pastry")]),
        ("C25", "Produce", [("SC251", "Fruit"), ("SC252", "Vegetables")]),
    ]),
    ("D02", "General Merchandise", "NON_FOOD", [
        ("C30", "Electronics Accessories", [("SC301", "Batteries"), ("SC302", "Cables")]),
        ("C40", "Household", [("SC401", "Paper Goods"), ("SC402", "Cleaning")]),
        ("C50", "Apparel", [("SC501", "Basics"), ("SC502", "Socks")]),
    ]),
    ("D03", "Fresh", "PERISHABLE", [
        ("C60", "Meat", [("SC601", "Beef"), ("SC602", "Chicken")]),
        ("C70", "Seafood", [("SC701", "Fish"), ("SC702", "Shellfish")]),
    ]),
    ("D04", "Beverages", "FOOD", [
        ("C80", "Soft Drinks", [("SC801", "Soda"), ("SC802", "Water")]),
        ("C85", "Coffee & Tea", [("SC851", "Coffee"), ("SC852", "Tea")]),
    ]),
    ("D05", "Health & Beauty", "NON_FOOD", [
        ("C90", "Personal Care", [("SC901", "Oral Care"), ("SC902", "Hair Care")]),
        ("C95", "Vitamins", [("SC951", "Multivitamins")]),
    ]),
    ("D06", "Frozen", "FOOD", [
        ("C15", "Frozen Meals", [("SC151", "Pizza"), ("SC152", "Ready Meals")]),
        ("C16", "Ice Cream", [("SC161", "Ice Cream")]),
    ]),
]
D05_NEW = ("Health & Wellness", "Health & Wellness department")
PRICE_BANDS = {"D01": (2.0, 9.0), "D02": (4.0, 45.0), "D03": (6.0, 28.0),
               "D04": (1.5, 14.0), "D05": (3.0, 30.0), "D06": (3.0, 16.0)}

BRANDS = ["Kirkland", "Great Value", "Organic Valley", "La Brea", "Duracell",
          "Bounty", "Tide", "Sony", "Apple", "Nike", "FreshCatch", "Ranchers"]
PRODUCT_WORDS = ["Classic", "Family", "Value", "Premium", "Daily", "Select",
                 "Fresh", "Home", "Essential", "Bundle"]

CITIES = [
    ("CT01", "Seattle", "Washington", "98101", "R01", "Puget Sound", "DV1", "Northwest"),
    ("CT02", "Bellevue", "Washington", "98004", "R01", "Puget Sound", "DV1", "Northwest"),
    ("CT03", "Tacoma", "Washington", "98402", "R01", "Puget Sound", "DV1", "Northwest"),
    ("CT04", "Portland", "Oregon", "97201", "R02", "Columbia River", "DV1", "Northwest"),
    ("CT05", "Salem", "Oregon", "97301", "R02", "Columbia River", "DV1", "Northwest"),
    ("CT06", "Eugene", "Oregon", "97401", "R02", "Columbia River", "DV1", "Northwest"),
    ("CT07", "Boise", "Idaho", "83702", "R03", "Snake River", "DV1", "Northwest"),
    ("CT08", "Spokane", "Washington", "99201", "R03", "Snake River", "DV1", "Northwest"),
    ("CT09", "San Francisco", "California", "94102", "R04", "Bay Area", "DV2", "West"),
    ("CT10", "Oakland", "California", "94607", "R04", "Bay Area", "DV2", "West"),
    ("CT11", "San Jose", "California", "95112", "R04", "Bay Area", "DV2", "West"),
    ("CT12", "Los Angeles", "California", "90012", "R05", "South Coast", "DV2", "West"),
    ("CT13", "San Diego", "California", "92101", "R05", "South Coast", "DV2", "West"),
    ("CT14", "Denver", "Colorado", "80202", "R06", "Front Range", "DV3", "Mountain"),
    ("CT15", "Boulder", "Colorado", "80301", "R06", "Front Range", "DV3", "Mountain"),
    ("CT16", "Phoenix", "Arizona", "85004", "R07", "Valley", "DV3", "Mountain"),
    ("CT17", "Tucson", "Arizona", "85701", "R07", "Valley", "DV3", "Mountain"),
    ("CT18", "Chicago", "Illinois", "60601", "R08", "Great Lakes", "DV4", "Midwest"),
    ("CT19", "Milwaukee", "Wisconsin", "53202", "R08", "Great Lakes", "DV4", "Midwest"),
    ("CT20", "Minneapolis", "Minnesota", "55401", "R09", "North Star", "DV4", "Midwest"),
    ("CT21", "Dallas", "Texas", "75201", "R10", "North Texas", "DV5", "South"),
    ("CT22", "Austin", "Texas", "78701", "R10", "North Texas", "DV5", "South"),
    ("CT23", "Houston", "Texas", "77002", "R11", "Gulf", "DV5", "South"),
    ("CT24", "Atlanta", "Georgia", "30303", "R12", "Piedmont", "DV5", "South"),
    ("CT25", "Miami", "Florida", "33130", "R12", "Piedmont", "DV5", "South"),
]
LOCN_TYPES = ["WAREHOUSE", "BUSINESS", "WAREHOUSE", "BUSINESS", "WAREHOUSE"]
CUSTOMER_TYPES = ["GOLD_STAR", "EXECUTIVE", "BUSINESS"]
FIRST_NAMES = ["Ava", "Liam", "Mia", "Noah", "Zoe", "Ethan", "Ivy", "Lucas", "Nora", "Owen",
               "Aria", "Mason", "Leah", "Elijah", "Ruby", "Caleb", "Iris", "Hugo", "Maya", "Felix"]
LAST_NAMES = ["Smith", "Garcia", "Chen", "Patel", "Brown", "Kim", "Lopez", "Nguyen", "Khan", "Silva",
              "Martin", "Rossi", "Haddad", "Okafor", "Novak", "Sato", "Ivanova", "Dubois", "Reyes", "Walsh"]

ITEM_HEADER = ["ITEM_ID", "ITEM_NM", "ITEM_DESC", "BRAND_NM", "ITEM_TYPE",
               "SUBCATEGORY_ID", "SUBCATEGORY_NM", "SUBCATEGORY_DESC",
               "CATEGORY_ID", "CATEGORY_NM", "CATEGORY_DESC",
               "DEPARTMENT_ID", "DEPARTMENT_NM", "DEPARTMENT_DESC", "ACTIVE_FLG",
               "SIZE_NM", "COLOUR_NM"]
STORE_HEADER = ["LOCN_ID", "LOCN_NM", "LOCN_TYPE", "ADDRESS_TXT", "POSTAL_CD",
                "CITY_ID", "CITY_NM", "STATE_PROVINCE_NM", "COUNTRY_NM",
                "REGION_ID", "REGION_NM", "DIVISION_ID", "DIVISION_NM", "ACTIVE_FLG"]
SALES_HEADER = ["TRANSACTION_ID", "LINE_NUM", "SALE_DT", "LOCN_ID", "ITEM_ID",
                "CUSTOMER_ID", "CUSTOMER_NM", "CUSTOMER_TYPE", "EMAIL_TXT", "PHONE_NUM",
                "SOLD_QTY", "UNIT_PRICE_AMT", "DISCOUNT_AMT", "SALES_AMT", "TAX_AMT", "NET_SALES_AMT"]

# Planted orphan ITEM_ID — never appears in item_master (G7).
ORPHAN_ITEM_ID = "199999"
# Store that moves city on/after SCD2_FROM (SCD2 on DIM_LOCN). Brief "district" = CITY_ID.
SCD2_LOCN_ID = "1008"
PREMIUM_ID = "100101"
PREMIUM_STORES = ("1001", "1013")


def _h(text: str) -> int:
    """Stable hash (crc32): the same on every machine and Python version."""
    return zlib.crc32(text.encode("utf-8"))


def _rng(d: date, salt: int) -> random.Random:
    """Draws for one store and day. Only .random() is used, which is stable across versions."""
    return random.Random(d.toordinal() * 1009 + salt)


# ── static masters ─────────────────────────────────────────────────────

def build_items():
    """199 regular items + premium 100101, ordered by ITEM_ID. Returns (static rows, item info)."""
    subcats = [(dept, cat, sub) for dept in DEPARTMENTS for cat in dept[3] for sub in cat[2]]
    info: dict[str, dict] = {}
    num = 1
    for k in range(REGULAR_ITEMS):
        if num == 101:
            num = 102
        (dept_id, dept_nm, item_type, _), (cat_id, cat_nm, _), (sub_id, sub_nm) = subcats[k % len(subcats)]
        item_id = f"{100000 + num}"
        word = PRODUCT_WORDS[num % len(PRODUCT_WORDS)]
        lo, hi = PRICE_BANDS[dept_id]
        price = round(lo + (hi - lo) * ((_h(item_id) % 1000) / 1000) ** 1.5, 2)
        info[item_id] = {
            "num": num, "nm": f"{word} {sub_nm} {num}", "desc": f"{word} {sub_nm}, pack {num % 6 + 1}",
            "brand": BRANDS[num % len(BRANDS)], "type": item_type,
            "sub": (sub_id, sub_nm), "cat": (cat_id, cat_nm), "dept": (dept_id, dept_nm),
            "price": price,
        }
        num += 1
    info[PREMIUM_ID] = {
        "num": 101, "nm": "Premium Home Theater Bundle", "desc": "Premium Home Theater Bundle, 7.1 channel",
        "brand": "Sony", "type": "NON_FOOD", "sub": ("SC302", "Cables"),
        "cat": ("C30", "Electronics Accessories"), "dept": ("D02", "General Merchandise"), "price": 2499.99,
    }
    info["100045"]["price"] = 0.05
    return dict(sorted(info.items()))


def build_stores():
    rows = []
    for i, (city_id, city, state, postal, reg_id, reg_nm, div_id, div_nm) in enumerate(CITIES, start=1):
        rows.append([
            f"{1000 + i}", f"{city} {'North' if i % 2 else 'Central'}", LOCN_TYPES[i % len(LOCN_TYPES)],
            f"{100 + i * 7} Main St", postal,
            city_id, city, state, "United States",
            reg_id, reg_nm, div_id, div_nm, "Y",
        ])
    return rows


def build_stocked_by_store(info: dict, stores: list) -> dict[str, list[str]]:
    """80 items per store from a rotating window, most popular first (pick_item favours the head)."""
    regular = [i for i in info if i != PREMIUM_ID]
    out = {}
    for s_i, store in enumerate(stores):
        locn_id = store[0]
        start = (s_i * 7) % len(regular)
        ids = [regular[(start + k) % len(regular)] for k in range(STOCKED_PER_STORE)]
        ids.sort(key=lambda item_id: _h(f"{item_id}|{locn_id}"))
        if locn_id in PREMIUM_STORES:
            ids.append(PREMIUM_ID)
        out[locn_id] = ids
    return out


def customer(n: int, d: date) -> list[str]:
    first = FIRST_NAMES[n % len(FIRST_NAMES)]
    last = LAST_NAMES[(n // len(FIRST_NAMES)) % len(LAST_NAMES)]
    return [
        f"M{n:06d}", f"{first} {last}",
        profile.customer_type(n, CUSTOMER_TYPES[n % len(CUSTOMER_TYPES)], d),
        profile.customer_email(n, first, last, d), f"555-{n % 10000:04d}",
    ]


# ── per-day masters ────────────────────────────────────────────────────

def item_master_for_day(info: dict, d: date) -> list[list[str]]:
    rows = []
    for item_id, it in info.items():
        sub_id, sub_nm = it["sub"]
        if sub_id == "SC502" and d >= profile.SOCKS_TO_BASICS_ON:
            sub_id, sub_nm = "SC501", "Basics"
        cat_id, cat_nm = it["cat"]
        dept_id, dept_nm = it["dept"]
        dept_desc = f"{dept_nm} department"
        if dept_id == "D05" and d >= profile.D05_RENAMED_ON:
            dept_nm, dept_desc = D05_NEW
        rows.append([
            item_id, it["nm"], profile.item_desc(item_id, it["desc"], d), it["brand"], it["type"],
            sub_id, sub_nm, f"{sub_nm} products",
            cat_id, cat_nm, f"{cat_nm} category",
            dept_id, dept_nm, dept_desc, profile.item_active(item_id, d),
            profile.size(item_id), profile.colour(item_id, d),
        ])
    return rows


def store_master_for_day(stores: list, d: date, *, scd2_from: date | None = None) -> list:
    """Store master as of d: renames, type change, ACTIVE_FLG, and D5 (1008 moves CITY_ID)."""
    start = scd2_from or SCD2_FROM
    rows = []
    for src in stores:
        r = src[:]
        r[1] = profile.locn_name(r[0], r[1], d)
        r[2] = profile.locn_type(r[0], r[2], d)
        r[13] = "Y" if profile.trades(r[0], d) else "N"
        if r[0] == SCD2_LOCN_ID and d >= start:
            # Was Spokane CT08 / R03; move under Portland CT04 / R02 (same division).
            r[1], r[4], r[5], r[6], r[7], r[9], r[10] = (
                "Portland Relocated", "97201", "CT04", "Portland", "Oregon", "R02", "Columbia River")
        r[10] = profile.region_name(r[9], r[10], d)
        rows.append(r)
    return rows


# ── sales and inventory ────────────────────────────────────────────────

def prices_for_day(info: dict, d: date) -> dict:
    """Shelf + promo per item for day d: yearly level, Nov lift, coffee shock, promos."""
    base = profile.price_factor(d)
    even_week = d.isocalendar()[1] % 2 == 0
    out = {}
    for item_id, it in info.items():
        if item_id in profile.PROTECTED_ITEMS:
            out[item_id] = (it["price"], None, it["type"], it["dept"][0], it["cat"][0])
            continue
        num = it["num"]
        shelf = round(it["price"] * base * profile.category_price_factor(it["cat"][0], d), 2)
        promo = None
        if num % 10 == 0:
            promo = round(shelf * 0.90, 2)
        elif num % 5 == 0 and even_week:
            promo = round(shelf * 0.92, 2)
        elif d.month == 11 and num % 7 == 0:
            promo = round(shelf * 0.88, 2)
        out[item_id] = (shelf, promo, it["type"], it["dept"][0], it["cat"][0])
    return out


def scale(qty: float, factor: float, perishable: bool, rng: random.Random) -> float:
    """Apply a units factor. Weighed items keep 3 decimals; counted items use stochastic
    rounding (so a 0.85 factor really removes 15% of units on average) and stay >= 1."""
    if factor == 1.0:
        return qty
    if perishable:
        return max(0.25, round(qty * factor, 3))
    raw = qty * factor
    whole = int(raw)
    if rng.random() < raw - whole:
        whole += 1
    return float(max(1, whole))


def pick_item(stocked: list[str], rng: random.Random, d: date) -> str:
    """Popular items (head of the list) are picked far more often. A fading item gives way to
    the next sellable item with probability 1 - trend, so its share of lines falls too."""
    n = len(stocked)
    index = int(n * rng.random() ** 1.8)
    for step in range(n):
        item_id = stocked[(index + step) % n]
        if item_id in profile.PLANTED_ONLY or not profile.sellable(item_id, d):
            continue
        trend = profile.item_trend(item_id, d)
        if trend < 1.0 and rng.random() > trend:
            continue
        return item_id
    return stocked[index % n]


def build_sales(d: date, stores, prices, stocked_by_store) -> list[list[str]]:
    rows = []
    date_nodash = d.strftime("%Y%m%d")
    iso = d.isoformat()
    share, rate = profile.discount_rule(d)
    bulk_month = d.month == 11
    for s_i, store in enumerate(stores):
        locn_id = store[0]
        if not profile.trades(locn_id, d):
            continue
        rng = _rng(d, s_i)
        stocked = stocked_by_store[locn_id]
        n_txn = profile.txn_count(TXNS_PATTERN[s_i % len(TXNS_PATTERN)], locn_id, store[9], d, rng.random())
        for txn_n in range(1, n_txn + 1):
            txn_id = f"T{date_nodash}-{locn_id}-{txn_n:04d}"
            if rng.random() < MEMBER_SHARE:
                member = customer(int(MEMBERS * rng.random() ** 1.6) + 1, d)
            else:
                member = ["", "", "", "", ""]
            n_lines = 1 + (txn_n % 3) + (rng.random() < 0.35) + (rng.random() < 0.15)
            for line in range(1, n_lines + 1):
                item_id = pick_item(stocked, rng, d)
                unit_price, promo_price, item_type, dept_id, cat_id = prices[item_id]
                price = promo_price if promo_price is not None else unit_price
                perishable = item_type == "PERISHABLE"
                if perishable:
                    qty = 0.25 + int(rng.random() * 10) * 0.25
                else:
                    qty = 1.0 + int(5 * rng.random() ** 2.2)
                    if bulk_month and rng.random() < 0.08:
                        qty += 2
                if item_id not in profile.PROTECTED_ITEMS:
                    qty = scale(qty, profile.units_factor(dept_id, cat_id, item_id, d), perishable, rng)
                sales_amt = round(qty * price, 2)
                discount = 0.0
                if rng.random() < share:
                    discount = min(round(sales_amt * rate * (0.8 + 0.4 * rng.random()), 2), sales_amt)
                net = round(sales_amt - discount, 2)
                rows.append([
                    txn_id, str(line), iso, locn_id, item_id, *member,
                    f"{qty:.3f}", f"{price:.2f}", f"{discount:.2f}",
                    f"{sales_amt:.2f}", f"{round(net * TAX_RATE, 2):.2f}", f"{net:.2f}",
                ])
    return rows


_STOCK_PARAMS: dict[tuple[str, str], tuple] = {}


def stock_params(item_id: str, locn_id: str) -> tuple:
    """Fixed shape of one item x store stock line: capacity, daily sell-down, delivery cycle."""
    key = (item_id, locn_id)
    if key not in _STOCK_PARAMS:
        h = _h(f"stock|{item_id}|{locn_id}")
        cycle = 4 + h % 7
        _STOCK_PARAMS[key] = (30 + h % 150, 0.4 + (h // 7) % 50 / 10, cycle, (h // 350) % cycle)
    return _STOCK_PARAMS[key]


def build_inventory(d: date, info: dict, stores, prices, stocked_by_store) -> list[list[str]]:
    """Closed-form stock: on hand saw-tooths between deliveries; slow movers keep the same
    on-hand for several days (FCT_INVENTORY soft-close then inserts nothing new)."""
    rows = []
    iso = d.isoformat()
    ordinal = d.toordinal()
    season = profile.MONTH_TRAFFIC[d.month]
    for store in stores:
        locn_id = store[0]
        if not profile.trades(locn_id, d):
            continue
        for k, item_id in enumerate(stocked_by_store[locn_id]):
            cap, rate, cycle, offset = stock_params(item_id, locn_id)
            step = (ordinal + offset) % cycle
            if item_id == PREMIUM_ID:
                on_hand = 4.0
            elif info[item_id]["type"] == "PERISHABLE":
                on_hand = max(0.0, round(cap * season - rate * step, 3))
            else:
                on_hand = float(max(0, round(cap * season) - int(rate * step)))
            reserved = 0.0 if k % 3 else min(on_hand, round(on_hand / 10, 3))
            in_transit = round(rate * cycle, 3) if step == cycle - 1 else 0.0
            unit_price, promo_price = prices[item_id][0], prices[item_id][1]
            rows.append([
                iso, item_id, locn_id,
                f"{on_hand:.3f}", f"{reserved:.3f}", f"{in_transit:.3f}",
                f"{unit_price:.2f}", "" if promo_price is None else f"{promo_price:.2f}",
            ])
    return rows


# ── planted defects ────────────────────────────────────────────────────

def defect_bucket(d: date) -> int:
    """Exclusive defect class for this calendar day (0..4)."""
    return d.toordinal() % 5


def append_defect_log(lines: list[str], *, log_path: Path | None = None) -> Path:
    """Append one timestamped line per defect to data/store/defect_log.txt."""
    path = log_path or DEFECT_LOG_PATH
    if not lines:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(path, "a", encoding="utf-8") as f:
        for line in lines:
            f.write(f"{ts}\t{line}\n")
    return path


def set_sales_line(row, qty=None, discount=None, item_id=None, price=None):
    if item_id is not None:
        row[4] = item_id
    qty = float(row[10]) if qty is None else qty
    price = float(row[11]) if price is None else price
    sales_amt = round(qty * price, 2)
    # Allow negative qty defects: do not clamp discount against a negative sales_amt.
    raw_discount = float(row[12]) if discount is None else discount
    discount = raw_discount if sales_amt < 0 else min(raw_discount, sales_amt)
    net = round(sales_amt - discount, 2)
    row[10], row[11], row[12], row[13] = f"{qty:.3f}", f"{price:.2f}", f"{discount:.2f}", f"{sales_amt:.2f}"
    row[14], row[15] = f"{round(net * TAX_RATE, 2):.2f}", f"{net:.2f}"


def first_row_at(sales, locn_id: str, skip: int = 0):
    seen = 0
    for row in sales:
        if row[3] == locn_id:
            if seen == skip:
                return row
            seen += 1
    raise RuntimeError(f"no sales row {skip} for store {locn_id}")


def add_pipeline_outliers_and_anomalies(d: date, sales, inventory, prices) -> list[str]:
    """Bucket 0 only. Valid outliers must reach Gold; the four anomalies are G12 rejects.
    Every edit is on its own store, so no two edits ever land on the same line."""
    if defect_bucket(d) != 0:
        return []
    # valid outliers
    set_sales_line(first_row_at(sales, "1001", 0), item_id=PREMIUM_ID, qty=1, price=2499.99, discount=0)
    set_sales_line(first_row_at(sales, "1013", 0), item_id=PREMIUM_ID, qty=1, price=2499.99, discount=0)
    set_sales_line(first_row_at(sales, "1003", 0), qty=480)
    set_sales_line(first_row_at(sales, "1003", 1), discount=10_000)
    weighed = [r for r in sales if r[3] == "1004" and prices[r[4]][2] == "PERISHABLE"]
    if weighed:
        set_sales_line(weighed[0], qty=0.005, discount=0)
    inventory[10][3:5] = ["0.000", "0.000"]
    inventory[20][3] = "25000.000"
    inventory[30][4] = inventory[30][3]
    # anomalies (G12)
    set_sales_line(first_row_at(sales, "1001", 5), item_id=PREMIUM_ID, qty=1, price=2_499_990.00, discount=0)
    set_sales_line(first_row_at(sales, "1011", 0), qty=10_000, discount=0)
    cheap = first_row_at(sales, "1002", 2)
    set_sales_line(cheap, price=round(float(cheap[11]) / 100, 2), discount=0)
    inventory[40][3] = "9999999.000"
    return [f"{d.isoformat()} store=1001,1003,1004,1011,1013 bucket=0 outliers/anomalies "
            f"(premium, qty 480, 100% discount, 0.005 kg; A1 price x1000, A2 qty 10000, A3 price /100, A4 on hand)"]


def plant_defects(d: date, sales: list) -> list[str]:
    """One exclusive transaction-defect class from ``defect_bucket(d)``. Mutates sales."""
    b = defect_bucket(d)
    if b == 1:
        r_a, r_b = first_row_at(sales, "1001", 5), first_row_at(sales, "1001", 6)
        r_a[4] = r_b[4] = ""
        return [f"{d.isoformat()} store=1001 bucket=1 D1 null ITEM_ID on {r_a[0]} L{r_a[1]} and {r_b[0]} L{r_b[1]}"]
    if b == 2:
        r_neg = first_row_at(sales, "1001", 10)
        set_sales_line(r_neg, qty=-2.0, discount=0.0)
        return [f"{d.isoformat()} store=1001 bucket=2 D2 negative qty on {r_neg[0]} L{r_neg[1]}"]
    if b == 3:
        r_orph = first_row_at(sales, "1002", 5)
        set_sales_line(r_orph, item_id=ORPHAN_ITEM_ID, qty=1.0, price=9.99, discount=0.0)
        return [f"{d.isoformat()} store=1002 bucket=3 D3 orphan ITEM_ID {ORPHAN_ITEM_ID} on {r_orph[0]} L{r_orph[1]}"]
    if b == 4:
        dup = first_row_at(sales, "1001", 15)[:]
        set_sales_line(dup, qty=float(dup[10]) + 1, discount=0.0)
        sales.append(dup)
        return [f"{d.isoformat()} store=1001 bucket=4 D4 duplicate line {dup[0]} L{dup[1]} (second physical row)"]
    return []


# ── writer ─────────────────────────────────────────────────────────────

def write_csv(path: Path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        if header:
            writer.writerow(header)
        writer.writerows(rows)


def generate_pipeline_days(
    dates: list[date] | None = None,
    *,
    landing_dir: Path | None = None,
    defect_log_path: Path | None = None,
    scd2_from: date | None = None,
    verbose: bool = True,
) -> list[dict]:
    """Write four CSVs per day under landing_dir. Returns per-day summary dicts."""
    dates = list(dates) if dates is not None else list(PIPELINE_DATES)
    if not dates:
        raise ValueError("dates must be non-empty")
    out_dir = landing_dir or LANDING_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    scd2_start = scd2_from or SCD2_FROM
    # Prefer data/store next to landing (Compose volume); else project default.
    log_file = defect_log_path or (out_dir.parent / "store" / "defect_log.txt")

    info = build_items()
    stores = build_stores()
    stocked_by_store = build_stocked_by_store(info, stores)

    summary, defect_log = [], []
    for d in dates:
        prices = prices_for_day(info, d)
        sales = build_sales(d, stores, prices, stocked_by_store)
        inventory = build_inventory(d, info, stores, prices, stocked_by_store)
        defect_log.extend(add_pipeline_outliers_and_anomalies(d, sales, inventory, prices))
        defect_log.extend(plant_defects(d, sales))
        if d >= scd2_start:
            defect_log.append(f"{d.isoformat()} store={SCD2_LOCN_ID} D5 SCD2 CITY_ID move (from {scd2_start.isoformat()} onward)")

        nodash = d.strftime("%Y%m%d")
        write_csv(out_dir / f"sales_{nodash}.csv", SALES_HEADER, sales)
        write_csv(out_dir / f"inventory_{nodash}.csv", None, inventory)
        write_csv(out_dir / f"item_master_{nodash}.csv", ITEM_HEADER, item_master_for_day(info, d))
        write_csv(out_dir / f"store_master_{nodash}.csv", STORE_HEADER,
                  store_master_for_day(stores, d, scd2_from=scd2_start))
        summary.append({
            "ds": d.isoformat(), "ds_nodash": nodash,
            "sales_rows": len(sales), "inventory_rows": len(inventory),
            "net_sales_amt": round(sum(float(r[15]) for r in sales), 2),
            "defect_bucket": defect_bucket(d),
        })

    log_path = append_defect_log(defect_log, log_path=log_file)
    if verbose:
        print("pipeline landing:")
        for row in summary:
            print(f"  {row['ds_nodash']}: sales={row['sales_rows']} inventory={row['inventory_rows']} "
                  f"NET_SALES_AMT={row['net_sales_amt']:.2f} bucket={row['defect_bucket']}")
        print("planted defects:")
        for line in defect_log:
            print(f"  {line}")
        print(f"defect log → {log_path}")
        print(f"wrote under {out_dir}")
    return summary


def main():
    generate_pipeline_days(PIPELINE_DATES)


if __name__ == "__main__":
    main()
