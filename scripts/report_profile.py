"""Trading story for 1 Jan 2023 to today (Power BI Reports 1 and 2).

generate_complex.py asks this module how busy a store is on a day, which stores trade, how
many units a line carries, what discount it gets and how every master attribute looks on a
date. Every answer depends only on the calendar date (plus fixed ids), so generating one day
or the whole history gives identical files.

Chain story (each year against the same ISO week and weekday of the year before):
  - traffic grows every year (+4%, +2%, +5%); prices +3.5%, +2.4%, +3.0%
  - Texas (North Texas R10, Gulf R11) grows fastest; Austin 1022 opens on 1 Apr 2024 and ramps up
  - Bay Area (R04) dips in 2024 and recovers; Mountain (R06, R07) slides from 2025
  - Piedmont: Atlanta 1024 -12% in 2026 while Miami 1025 opens on 1 Jan 2026
        -> district headline up, like-for-like down
  - Great Lakes: Chicago 1018 +10% in 2026 while Milwaukee 1019 closes after 31 Aug 2026
        -> district headline down, like-for-like up
  - Phoenix 1016 closes for a refit from 3 Feb to 30 Mar 2025 -> Valley like-for-like gap
  - discounts get more frequent and deeper every year, peaking in Nov 2026 (Discount % up = bad)
Seasonality: month, weekday, holidays (New Year, Memorial Day, 4 July, Labor Day, Thanksgiving,
Black Friday, Christmas) and category seasons (ice cream and soft drinks in summer, coffee in
winter, vitamins in January, apparel back-to-school, electronics in Nov/Dec).

Item story (Report 2, ABC bands per quarter):
  - growing items (item number % 10 == 1): units x0.8 in Q1 2023 rising to x2.3 in Q4 2026
  - fading items (% 10 == 5): units x1.9 falling to x0.55
  - launch cohorts: % 20 == 13 from 1 Apr 2024, % 20 == 3 from 1 Jul 2026 (unsold before)
  - discontinued cohorts: % 20 == 17 after 31 Dec 2024, % 20 == 7 after 30 Jun 2026
  - COLOUR_NM is Green for growing and launch items, Red for fading and discontinued items

Master-data changes (SCD events the pipeline must handle):
  SCD2 DIM_ITEM      100020 colour Blue/Black/White/Natural -> Grey on 2023-01-04 (parity week)
                     colour refresh of every 9th "other" item on 2024-03-01
                     Socks (SC502) items move to Basics (SC501) on 2024-01-01
                     ACTIVE_FLG changes for the launch and discontinued cohorts
  SCD2 DIM_DEPARTMENT D05 Health & Beauty -> Health & Wellness on 2025-07-01 (cascades down)
  SCD2 DIM_REGION    R05 South Coast -> SoCal on 2024-07-01 (cascades to its cities and stores)
  SCD2 DIM_LOCN      1005 renamed on 2023-01-04 (parity week); 1006 BUSINESS -> WAREHOUSE on
                     2025-05-01; 1008 Spokane -> Portland on 2026-11-13; ACTIVE_FLG on open,
                     refit and close
  SCD1 DIM_ITEM      ITEM_DESC of 100150 on 2025-03-10 and 100011 on 2026-11-14
  SCD1 DIM_CUSTOMER  every 13th member changes e-mail on 2024-06-01; every 11th becomes
                     EXECUTIVE on 2025-01-01
"""
from __future__ import annotations

from datetime import date, timedelta
from functools import lru_cache

HISTORY_START = date(2023, 1, 1)

YEAR_TRAFFIC = {2023: 1.00, 2024: 1.04, 2025: 1.06, 2026: 1.11}
YEAR_PRICE = {2023: 1.000, 2024: 1.035, 2025: 1.060, 2026: 1.092}
REGION_TRAFFIC = {
    "R10": {2024: 1.05, 2025: 1.11, 2026: 1.19},  # North Texas
    "R11": {2024: 1.04, 2025: 1.09, 2026: 1.16},  # Gulf
    "R04": {2024: 0.92, 2025: 0.96, 2026: 1.01},  # Bay Area
    "R06": {2025: 0.97, 2026: 0.89},              # Front Range
    "R07": {2025: 0.98, 2026: 0.90},              # Valley
}
STORE_TRAFFIC = {"1024": {2026: 0.88}, "1018": {2026: 1.10}}

MONTH_TRAFFIC = {1: 0.90, 2: 0.92, 3: 0.97, 4: 0.95, 5: 1.00, 6: 1.04,
                 7: 1.08, 8: 1.03, 9: 0.96, 10: 1.00, 11: 1.08, 12: 1.25}
WEEKDAY_TRAFFIC = {1: 0.90, 2: 0.94, 3: 1.00, 4: 1.02, 5: 1.10, 6: 1.22, 7: 1.12}  # ISO weekday

OPENS_ON = {"1022": date(2024, 4, 1), "1025": date(2026, 1, 1)}
CLOSED_AFTER = {"1019": date(2026, 8, 31)}
REFIT = {"1016": (date(2025, 2, 3), date(2025, 3, 30))}
# Planted defects are written on fixed lines of these stores, so they always trade and never
# trade below their base number of transactions.
FLOOR_STORES = {"1001", "1002", "1003", "1004", "1011", "1013"}
MIN_TXNS = 4

DEPT_UNITS = {
    2024: {"D04": 1.05},
    2025: {"D02": 0.95, "D03": 1.05, "D04": 1.10},
    2026: {"D02": 0.85, "D03": 1.15, "D04": 1.20, "D05": 1.08, "D06": 0.88},
}
CATEGORY_SEASON = {
    "C80": {1: 0.85, 2: 0.85, 6: 1.35, 7: 1.35, 8: 1.35, 12: 1.10},  # soft drinks
    "C16": {12: 0.60, 1: 0.60, 2: 0.60, 6: 1.60, 7: 1.60, 8: 1.60},  # ice cream
    "C85": {11: 1.25, 12: 1.25, 1: 1.25, 2: 1.25, 6: 0.85, 7: 0.85, 8: 0.85},  # coffee & tea
    "C15": {1: 1.20, 2: 1.20},                                        # frozen meals
    "C60": {7: 1.25, 11: 1.30, 12: 1.30},                             # meat
    "C50": {8: 1.30, 9: 1.30, 12: 1.40},                              # apparel
    "C30": {11: 1.50, 12: 1.50},                                      # electronics accessories
    "C95": {1: 1.50},                                                 # vitamins
    "C25": {6: 1.15, 7: 1.15, 8: 1.15, 9: 1.15},                      # produce
}

# (share of lines discounted, discount rate)
DISCOUNT_RULE = {2023: (0.18, 0.07), 2024: (0.22, 0.08), 2025: (0.24, 0.08), 2026: (0.32, 0.10)}
PROMO_MONTHS = {
    (2023, 11): (0.30, 0.12), (2024, 11): (0.30, 0.12), (2025, 11): (0.32, 0.12),
    (2026, 11): (0.40, 0.14),
    (2023, 12): (0.26, 0.10), (2024, 12): (0.28, 0.10), (2025, 12): (0.30, 0.10),
}

# Outlier items keep their planted prices and volumes.
PROTECTED_ITEMS = {"100045", "100101"}
# Sold only on the planted outlier lines, never as ordinary traffic.
PLANTED_ONLY = {"100101"}

LIFECYCLE = {
    # item number % 20 -> (group, from, until)
    13: ("launch", date(2024, 4, 1), None),
    17: ("discontinued", None, date(2024, 12, 31)),
    3: ("launch", date(2026, 7, 1), None),
    7: ("discontinued", None, date(2026, 6, 30)),
}

SIZES = ("Small", "Medium", "Large", "Extra Large")
OTHER_COLOURS = ("Blue", "Black", "White", "Natural")
COLOUR_REFRESH_ON = date(2024, 3, 1)
PARITY_EVENT_ON = date(2023, 1, 4)
SOCKS_TO_BASICS_ON = date(2024, 1, 1)
D05_RENAMED_ON = date(2025, 7, 1)
R05_RENAMED_ON = date(2024, 7, 1)
LOCN_1006_TYPE_ON = date(2025, 5, 1)
SCD1_DESC = {"100150": (date(2025, 3, 10), " (new formula)"), "100011": (date(2026, 11, 14), " (rev Nov)")}
EMAIL_CHANGE_ON = date(2024, 6, 1)
EXECUTIVE_FROM = date(2025, 1, 1)


# ── calendar ───────────────────────────────────────────────────────────

def _nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-th ISO weekday (1 = Monday) of a month; n = -1 is the last one."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.isoweekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.isoweekday() - weekday) % 7)


@lru_cache(maxsize=None)
def holidays(year: int) -> dict[date, float]:
    """Holiday traffic factors; also the HOLIDAY_FLG days of the calendar seed."""
    thanksgiving = _nth_weekday(year, 11, 4, 4)
    return {
        date(year, 1, 1): 0.75,
        _nth_weekday(year, 5, 1, -1): 1.12,   # Memorial Day
        date(year, 7, 4): 1.18,
        _nth_weekday(year, 9, 1, 1): 1.15,    # Labor Day
        thanksgiving: 0.60,
        date(year, 12, 25): 0.50,
    }


@lru_cache(maxsize=None)
def events(year: int) -> dict[date, float]:
    thanksgiving = _nth_weekday(year, 11, 4, 4)
    out = dict(holidays(year))
    out.update({
        thanksgiving + timedelta(days=1): 1.60,  # Black Friday
        thanksgiving + timedelta(days=2): 1.25,
        date(year, 12, 23): 1.30,
        date(year, 12, 24): 1.35,
        date(year, 12, 26): 1.20,
        date(year, 12, 31): 1.10,
    })
    return out


def quarter_index(d: date) -> int:
    """0 for Q1 2023 ... 15 for Q4 2026."""
    return (d.year - 2023) * 4 + (d.month - 1) // 3


# ── stores ─────────────────────────────────────────────────────────────

def trades(locn_id: str, d: date) -> bool:
    """False before a store opens, during a refit and after it closes: no sales, no inventory,
    ACTIVE_FLG = N."""
    opens, closed = OPENS_ON.get(locn_id), CLOSED_AFTER.get(locn_id)
    refit = REFIT.get(locn_id)
    if opens and d < opens:
        return False
    if closed and d > closed:
        return False
    if refit and refit[0] <= d <= refit[1]:
        return False
    return True


def txn_factor(locn_id: str, region_id: str, d: date) -> float:
    factor = (
        YEAR_TRAFFIC.get(d.year, 1.0)
        * REGION_TRAFFIC.get(region_id, {}).get(d.year, 1.0)
        * STORE_TRAFFIC.get(locn_id, {}).get(d.year, 1.0)
        * MONTH_TRAFFIC[d.month]
        * WEEKDAY_TRAFFIC[d.isoweekday()]
        * events(d.year).get(d, 1.0)
    )
    opens = OPENS_ON.get(locn_id)
    if opens:  # a new store ramps up over its first six months
        months = (d.year - opens.year) * 12 + d.month - opens.month
        factor *= min(1.0, 0.55 + 0.075 * months)
    return factor


def txn_count(base: int, locn_id: str, region_id: str, d: date, noise: float) -> int:
    """noise is a 0..1 draw from the generator: +-10% day-to-day variation per store."""
    n = max(MIN_TXNS, round(base * txn_factor(locn_id, region_id, d) * (0.9 + 0.2 * noise)))
    return max(base, n) if locn_id in FLOOR_STORES else n


def locn_name(locn_id: str, name: str, d: date) -> str:
    if locn_id == "1005" and d >= PARITY_EVENT_ON:
        return f"{name} Market"
    return name


def locn_type(locn_id: str, locn_type_: str, d: date) -> str:
    if locn_id == "1006" and d >= LOCN_1006_TYPE_ON:
        return "WAREHOUSE"
    return locn_type_


def region_name(region_id: str, name: str, d: date) -> str:
    if region_id == "R05" and d >= R05_RENAMED_ON:
        return "SoCal"
    return name


# ── prices, units, discounts ───────────────────────────────────────────

def price_factor(d: date) -> float:
    return YEAR_PRICE.get(d.year, 1.0) * (1.02 if d.month == 11 else 1.0)


def category_price_factor(cat_id: str, d: date) -> float:
    """Coffee prices jump 6% on 1 Jul 2025 (a cost shock buyers will ask about)."""
    return 1.06 if cat_id == "C85" and d >= date(2025, 7, 1) else 1.0


def units_factor(dept_id: str, cat_id: str, item_id: str, d: date) -> float:
    return (
        DEPT_UNITS.get(d.year, {}).get(dept_id, 1.0)
        * CATEGORY_SEASON.get(cat_id, {}).get(d.month, 1.0)
        * item_trend(item_id, d)
    )


def discount_rule(d: date) -> tuple[float, float]:
    return PROMO_MONTHS.get((d.year, d.month)) or DISCOUNT_RULE.get(d.year, (0.2, 0.08))


# ── items ──────────────────────────────────────────────────────────────

def item_num(item_id: str) -> int:
    return int(item_id) - 100000


def item_group(item_id: str) -> str | None:
    if item_id in PROTECTED_ITEMS:
        return None
    n = item_num(item_id)
    if n % 20 in LIFECYCLE:
        return LIFECYCLE[n % 20][0]
    if n % 10 == 1:
        return "growing"
    if n % 10 == 5:
        return "fading"
    return None


def sellable(item_id: str, d: date) -> bool:
    if item_id in PROTECTED_ITEMS:
        return True
    rule = LIFECYCLE.get(item_num(item_id) % 20)
    if rule is None:
        return True
    _, start, until = rule
    return (start is None or d >= start) and (until is None or d <= until)


def item_active(item_id: str, d: date) -> str:
    """ACTIVE_FLG on item_master: N while an item cannot be sold (opens an SCD2 version on change)."""
    return "Y" if sellable(item_id, d) else "N"


def item_trend(item_id: str, d: date) -> float:
    group = item_group(item_id)
    q = quarter_index(d)
    if group == "growing":
        return 0.8 + 0.1 * q
    if group == "fading":
        return 1.9 - 0.09 * q
    return 1.0


def size(item_id: str) -> str:
    return SIZES[int(item_id) % len(SIZES)]


def colour(item_id: str, d: date) -> str:
    group = item_group(item_id)
    if group in ("growing", "launch"):
        return "Green"
    if group in ("fading", "discontinued"):
        return "Red"
    if item_id == "100020" and d >= PARITY_EVENT_ON:
        return "Grey"
    k = (int(item_id) // len(SIZES)) % len(OTHER_COLOURS)
    if item_num(item_id) % 9 == 0 and d >= COLOUR_REFRESH_ON:
        k = (k + 1) % len(OTHER_COLOURS)
    return OTHER_COLOURS[k]


def item_desc(item_id: str, desc: str, d: date) -> str:
    change = SCD1_DESC.get(item_id)
    return desc + change[1] if change and d >= change[0] else desc


# ── customers ──────────────────────────────────────────────────────────

def customer_email(n: int, first: str, last: str, d: date) -> str:
    domain = "mail.example.com" if n % 13 == 0 and d >= EMAIL_CHANGE_ON else "example.com"
    return f"{first.lower()}.{last.lower()}{n}@{domain}"


def customer_type(n: int, base_type: str, d: date) -> str:
    return "EXECUTIVE" if n % 11 == 0 and d >= EXECUTIVE_FROM else base_type
