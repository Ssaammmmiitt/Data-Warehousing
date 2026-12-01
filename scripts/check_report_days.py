"""Offline check of the Power BI sample days, before anything touches Snowflake.

Reads the date list from scripts/load_report_days.ps1, generates every day into a temp folder
with generate_complex.py, replays the data rules of the gates in Python, and prints the
numbers the reports will show. Snowflake stays the authority; this only catches a bad
generator change in seconds instead of hours.

    python scripts/check_report_days.py        # exit code 1 if any gate rule would fail
"""
from __future__ import annotations

import contextlib
import csv
import io
import re
import sys
import tempfile
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))

import generate_complex as g  # noqa: E402
from include.medallion.config import G8_MAX_DRIFT, ORPHAN_MAX_PCT, SOURCE_CONTRACTS  # noqa: E402

RULES = {"price_ratio_max": 10, "price_ratio_min": 0.1, "max_sold_qty": 1000,
         "max_line_net_amt": 50000, "max_on_hand_qty": 100000}
MIN_LINES = 520


def loader_dates() -> tuple[list[date], list[date]]:
    text = (ROOT / "scripts" / "load_report_days.ps1").read_text(encoding="utf-8")

    def block(name: str) -> list[date]:
        body = re.search(rf"\${name} = @\((.*?)\)", text, re.S).group(1)
        return [date.fromisoformat(x) for x in re.findall(r"\d{4}-\d{2}-\d{2}", body)]

    return block("CurrentYear"), block("PriorYearOnly")


def quarter(d: date) -> int:
    return (d.month - 1) // 3 + 1


def replay(dates: list[date]) -> tuple[list[str], list[tuple], dict, dict]:
    """Generate each day and apply the gate rules. Returns problems, Gold sales lines, masters."""
    out = Path(tempfile.mkdtemp(prefix="report_days_"))
    problems, fact = [], []
    prior_inv_rows = None
    items = stores = {}
    for d in dates:
        with contextlib.redirect_stdout(io.StringIO()):
            g.generate_pipeline_days([d], landing_dir=out, defect_log_path=out / "defect_log.txt")
        nd = d.strftime("%Y%m%d")
        files = {s: list(csv.reader(open(out / f"{s}_{nd}.csv", newline="", encoding="utf-8")))
                 for s in SOURCE_CONTRACTS}
        for s, rows in files.items():
            c = SOURCE_CONTRACTS[s]
            if any(len(r) != c["columns"] for r in rows) or len(rows) <= int(c["has_header"]):
                problems.append(f"{d} G1/G2 {s}: empty file or wrong column count")
        sales, inv = files["sales"][1:], files["inventory"]
        items = {r[0]: r for r in files["item_master"][1:]}
        stores = {r[0]: r for r in files["store_master"][1:]}
        if len(sales) < MIN_LINES:
            problems.append(f"{d} only {len(sales)} sales lines")

        last_copy = {(r[0].strip(), r[1].strip()): i for i, r in enumerate(sales)}
        ref_price = defaultdict(float)
        for r in inv:
            ref_price[r[1]] = max(ref_price[r[1]], float(r[6]))
        survivors = []
        for i, r in enumerate(sales):
            if not all(r[k].strip() for k in (0, 1, 3, 4)):                 # G3 null key
                continue
            if last_copy[(r[0].strip(), r[1].strip())] != i:                # G4 duplicate
                continue
            if r[2] != d.isoformat():                                       # G5 date window
                problems.append(f"{d} late line {r[0]} (breaks G11 freshness story)")
                continue
            qty, price, disc, amt, net = (float(r[k]) for k in (10, 11, 12, 13, 15))
            if qty <= 0 or abs(net - (amt - disc)) > 0.01:                  # G6
                continue
            ref = ref_price.get(r[4])
            if qty > RULES["max_sold_qty"] or net > RULES["max_line_net_amt"] or (
                    ref and not ref * RULES["price_ratio_min"] <= price <= ref * RULES["price_ratio_max"]):
                continue                                                    # G12
            survivors.append(r)
        orphans = [r for r in survivors if r[4] not in items or r[3] not in stores]
        if len(orphans) > ORPHAN_MAX_PCT * len(sales):
            problems.append(f"{d} G7 orphans {len(orphans)} > {ORPHAN_MAX_PCT:.0%}")
        gold = [r for r in survivors if r[4] in items and r[3] in stores]
        if not gold:
            problems.append(f"{d} G11 freshness: no sales reach Gold")
        for r in gold:
            if stores[r[3]][13] != "Y" or items[r[4]][14] != "Y":
                problems.append(f"{d} sale on an inactive store or item: {r[0]}")
            fact.append((d, r[0], r[1], r[3], r[4], float(r[10]), float(r[13]), float(r[12]), float(r[15])))

        clean_inv = [r for r in inv if r[1] and r[2] and float(r[3]) <= RULES["max_on_hand_qty"]]
        if not clean_inv:
            problems.append(f"{d} G11 freshness: no inventory")
        if prior_inv_rows and abs(len(clean_inv) - prior_inv_rows) / prior_inv_rows > G8_MAX_DRIFT:
            problems.append(f"{d} G8 inventory drift above {G8_MAX_DRIFT:.0%}")
        prior_inv_rows = len(inv)

    keys = [(f[1], f[2]) for f in fact]
    if len(keys) != len(set(keys)):
        problems.append("duplicate (TRANSACTION_ID, LINE_NUM) across days")
    return problems, fact, items, stores


def totals(rows: list[tuple]) -> dict:
    gross = sum(f[6] for f in rows)
    txn = len({f[1] for f in rows})
    return {"net": sum(f[8] for f in rows), "units": sum(f[5] for f in rows), "txn": txn,
            "disc": sum(f[7] for f in rows) / gross if gross else 0.0, "locs": len({f[3] for f in rows})}


def abc(rows: list[tuple], all_items) -> dict[str, str]:
    net = defaultdict(float)
    for f in rows:
        net[f[4]] += f[8]
    ranked = sorted(((v, k) for k, v in net.items() if v > 0), reverse=True)
    total, run, band = sum(v for v, _ in ranked), 0.0, {}
    for v, k in ranked:
        band[k] = "A" if run / total < 0.80 else "B" if run / total < 0.95 else "C"
        run += v
    return {k: band.get(k, "D") for k in all_items}


def main() -> None:
    current, prior_only = loader_dates()
    partner = {d: d - timedelta(days=364) for d in current}
    dates = sorted(set(current) | set(partner.values()) | set(prior_only))
    for d in current:
        assert d.isocalendar()[1:] == partner[d].isocalendar()[1:], f"{d}: partner not same ISO week/day"
    problems, fact, items, stores = replay(dates)
    district = {k: v[10] for k, v in stores.items()}

    print(f"{len(dates)} dates, {len(fact)} sales lines would reach Gold")
    print("gate problems:", "none" if not problems else "")
    for p in problems:
        print("  ", p)

    print("\nReport 1: 2026 against the prior-year partner days")
    print(f"{'':4}{'Net YoY':>9}{'Units':>8}{'Txns':>7}{'ABV':>7}{'Disc% CY/PY':>13}{'Stores CY/PY':>14}")
    for q in (1, 2, 3, 4):
        cy_days = {d for d in current if quarter(d) == q}
        a = totals([f for f in fact if f[0] in cy_days])
        b = totals([f for f in fact if f[0] in {partner[d] for d in cy_days}])
        pct = lambda x, y: 100 * (x - y) / y  # noqa: E731
        print(f"Q{q:<3}{pct(a['net'], b['net']):>8.1f}%{pct(a['units'], b['units']):>7.1f}%"
              f"{pct(a['txn'], b['txn']):>6.1f}%{pct(a['net'] / a['txn'], b['net'] / b['txn']):>6.1f}%"
              f"{100 * a['disc']:>8.1f}/{100 * b['disc']:<4.1f}{a['locs']:>9}/{b['locs']}")

    print("\nQ4 2026 by district (REGION_NM): headline YoY vs like-for-like YoY")
    cy_days = {d for d in current if quarter(d) == 4}
    py_days = {partner[d] for d in cy_days}
    for name in sorted(set(district.values())):
        cy = [f for f in fact if f[0] in cy_days and district[f[3]] == name]
        py = [f for f in fact if f[0] in py_days and district[f[3]] == name]
        both = {f[3] for f in cy} & {f[3] for f in py}
        head = 100 * (sum(f[8] for f in cy) / sum(f[8] for f in py) - 1)
        lfl = 100 * (sum(f[8] for f in cy if f[3] in both) / sum(f[8] for f in py if f[3] in both) - 1)
        print(f"  {name:<15}{head:>8.1f}%{lfl:>8.1f}%")

    print("\nReport 2: ABC bands by quarter of 2026 (by ITEM_ID)")
    bands = {q: abc([f for f in fact if f[0].year == 2026 and quarter(f[0]) == q], items) for q in (1, 2, 3, 4)}
    for q, b in bands.items():
        print(f"  Q{q}: " + "  ".join(f"{x}={sum(v == x for v in b.values())}" for x in "ABCD"))
    moved = sum(bands[1][k] != bands[4][k] for k in items)
    print(f"  items whose band changed from Q1 to Q4: {moved}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
