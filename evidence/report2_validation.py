"""Report 2 validation — runs the Snowflake checks behind Report2.pbip and writes ONE Markdown file.

Recomputes the report's ABC band rule in SQL (same rule as the DAX `Band Engine`: rank items by
Net Sales per quarter, Band A = items before the running share crosses 80%, B = 95%, C = rest,
D = Net Sales <= 0, counted by ITEM_ID) and prints the number each Power BI visual should show.
Compare those numbers on screen, tick the Desktop column, approve.

Run inside the Airflow container (uses the snowflake_medallion connection, read-only queries):

    docker compose run --rm airflow-cli python /opt/airflow/evidence/report2_validation.py
    docker compose run --rm airflow-cli python /opt/airflow/evidence/report2_validation.py --sel 2026Q4 --db MEDALLION_HIST_DB

Output: evidence/query-results/report2_validation_<YYYY>Q<q>.md
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from run_queries import RESULTS_DIR, connect, query

BANDS = ("A", "B", "C", "D")


def arg(argv: list[str], name: str, default: str | None = None) -> str | None:
    return argv[argv.index(name) + 1] if name in argv else default


def sq(value: str) -> str:
    return str(value).replace("'", "''")


def qlabel(qidx: int) -> str:
    year, q = divmod(qidx - 1, 4)
    return f"{year} Q{q + 1}"


def base(db: str, line_filter: str = "TRUE") -> str:
    """CTEs: line (fact + flattened hierarchies), item_q (Net Sales per item per quarter), band."""
    g = f"{db}.GOLD"
    return f"""
WITH line AS (
    SELECT d.YEAR_NUM * 4 + d.QUARTER_NUM AS QIDX,
           i.ITEM_ID, i.ITEM_NM, i.SIZE_NM, i.COLOUR_NM,
           sc.SUBCATEGORY_NM, c.CATEGORY_NM, dp.DEPARTMENT_NM,
           l.LOCN_NM, l.LOCN_TYPE, r.REGION_NM, dv.DIVISION_NM,
           f.NET_SALES_AMT AS NS, f.SOLD_QTY AS UNITS, f.DISCOUNT_AMT AS DISC
    FROM {g}.FCT_SALES f
    JOIN {g}.DIM_DAY d ON d.DAY_KY = f.DAY_KY
    JOIN {g}.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
    LEFT JOIN {g}.DIM_SUBCATEGORY sc ON sc.SUBCATEGORY_KY = i.SUBCATEGORY_KY
    LEFT JOIN {g}.DIM_CATEGORY c ON c.CATEGORY_KY = sc.CATEGORY_KY
    LEFT JOIN {g}.DIM_DEPARTMENT dp ON dp.DEPARTMENT_KY = c.DEPARTMENT_KY
    JOIN {g}.DIM_LOCN l ON l.LOCN_KY = f.LOCN_KY
    LEFT JOIN {g}.DIM_CITY ci ON ci.CITY_KY = l.CITY_KY
    LEFT JOIN {g}.DIM_REGION r ON r.REGION_KY = ci.REGION_KY
    LEFT JOIN {g}.DIM_DIVISION dv ON dv.DIVISION_KY = r.DIVISION_KY
    WHERE {line_filter}
),
item_q AS (
    SELECT QIDX, ITEM_ID, SUM(NS) AS NS FROM line GROUP BY QIDX, ITEM_ID
),
tot AS (
    SELECT QIDX, SUM(IFF(NS > 0, NS, 0)) AS TOT FROM item_q GROUP BY QIDX
),
band AS (
    SELECT a.QIDX, a.ITEM_ID, a.NS,
           CASE WHEN a.NS <= 0 THEN 'D'
                WHEN COALESCE(SUM(b.NS), 0) < 0.80 * t.TOT THEN 'A'
                WHEN COALESCE(SUM(b.NS), 0) < 0.95 * t.TOT THEN 'B'
                ELSE 'C' END AS BAND
    FROM item_q a
    JOIN tot t ON t.QIDX = a.QIDX
    LEFT JOIN item_q b ON b.QIDX = a.QIDX AND b.NS > a.NS AND b.NS > 0
    GROUP BY a.QIDX, a.ITEM_ID, a.NS, t.TOT
)
"""


def fmt(col: str, v) -> str:
    if v is None:
        return ""
    if col.endswith("_PCT"):
        return f"{float(v):.1f}%"
    if isinstance(v, (int, Decimal, float)) and not isinstance(v, bool):
        d = Decimal(str(v))
        return f"{int(d):,}" if d == d.to_integral_value() else f"{d:,.2f}"
    return str(v)


def table(cols: list[str], rows: list[tuple], desktop: bool = False) -> str:
    head = cols + (["DESKTOP", "MATCH"] if desktop else [])
    out = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in rows:
        cells = [fmt(c, v) for c, v in zip(cols, r)] + (["", ""] if desktop else [])
        out.append("| " + " | ".join(cells) + " |")
    if not rows:
        out.append("| " + " | ".join(["_(0 rows)_"] + [""] * (len(head) - 1)) + " |")
    return "\n".join(out) + "\n"


def one(conn, sql: str):
    return query(conn, sql)[1][0][0]


def band_counts(conn, db: str, sel: int, line_filter: str = "TRUE") -> dict[str, str]:
    _, rows = query(conn, base(db, line_filter) + f"SELECT ITEM_ID, BAND FROM band WHERE QIDX = {sel}")
    return {str(i): b for i, b in rows}


def by_dimension(conn, db: str, sel: int, col: str, label: str, dim_where: str = "TRUE") -> tuple[list[str], list[tuple]]:
    """Page 1 table: bands ranked page-level, then split by one dimension (plus a Total row)."""
    def part(expr: str) -> str:
        return f"""
    SELECT {expr} AS DIM,
           COUNT(DISTINCT IFF(b.BAND = 'A', l.ITEM_ID, NULL)) AS A,
           COUNT(DISTINCT IFF(b.BAND = 'B', l.ITEM_ID, NULL)) AS B,
           COUNT(DISTINCT IFF(b.BAND = 'C', l.ITEM_ID, NULL)) AS C,
           COUNT(DISTINCT IFF(b.BAND = 'D', l.ITEM_ID, NULL)) AS D,
           COUNT(DISTINCT l.ITEM_ID) AS TOTAL,
           ROUND(100 * SUM(IFF(b.BAND = 'A', l.NS, 0)) / NULLIF(SUM(l.NS), 0), 1) AS SALES_MIX_A_PCT
    FROM line l JOIN band b ON b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
    WHERE l.QIDX = {sel} AND {dim_where}
    GROUP BY 1"""
    sql = base(db) + f"""
SELECT DIM, A, B, C, D, TOTAL,
       ROUND(100 * A / NULLIF(TOTAL, 0), 1) AS A_PCT, ROUND(100 * B / NULLIF(TOTAL, 0), 1) AS B_PCT,
       ROUND(100 * C / NULLIF(TOTAL, 0), 1) AS C_PCT, ROUND(100 * D / NULLIF(TOTAL, 0), 1) AS D_PCT,
       SALES_MIX_A_PCT
FROM ({part(col)} UNION ALL {part("'Total'")})
ORDER BY IFF(DIM = 'Total', 1, 0), DIM"""
    cols, rows = query(conn, sql)
    cols[0] = label
    return cols, rows


def build(conn, db: str, sel_arg: str | None) -> tuple[str, str, list[tuple]]:
    g = f"{db}.GOLD"
    first_q, last_q = query(conn, base(db) + "SELECT MIN(QIDX), MAX(QIDX) FROM line")[1][0]
    if sel_arg:
        y, q = sel_arg.upper().split("Q")
        sel = int(y) * 4 + int(q)
    else:
        sel = int(last_q)
    first_q = int(first_q)
    sel_lbl = qlabel(sel)
    checks: list[tuple] = []

    # 1. Model health
    health = [
        ("Fact rows", one(conn, f"SELECT COUNT(*) FROM {g}.FCT_SALES")),
        ("Net Sales, all periods", one(conn, f"SELECT ROUND(SUM(NET_SALES_AMT), 2) FROM {g}.FCT_SALES")),
        ("Units, all periods", one(conn, f"SELECT ROUND(SUM(SOLD_QTY), 0) FROM {g}.FCT_SALES")),
        ("First / last sale date", f"{one(conn, f'SELECT MIN(SALE_DT) FROM {g}.FCT_SALES')} / "
                                   f"{one(conn, f'SELECT MAX(SALE_DT) FROM {g}.FCT_SALES')}"),
        ("Distinct ITEM_ID", one(conn, f"SELECT COUNT(DISTINCT ITEM_ID) FROM {g}.DIM_ITEM")),
        ("ITEM_ID with >1 SCD2 version", one(conn, f"SELECT COUNT(*) FROM (SELECT ITEM_ID FROM {g}.DIM_ITEM GROUP BY 1 HAVING COUNT(*) > 1)")),
    ]
    orphans = one(conn, f"""
        SELECT COUNT_IF(i.ITEM_KY IS NULL) + COUNT_IF(d.DAY_KY IS NULL) + COUNT_IF(l.LOCN_KY IS NULL)
        FROM {g}.FCT_SALES f
        LEFT JOIN {g}.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
        LEFT JOIN {g}.DIM_DAY d ON d.DAY_KY = f.DAY_KY
        LEFT JOIN {g}.DIM_LOCN l ON l.LOCN_KY = f.LOCN_KY""")
    null_names = one(conn, base(db) + """
        SELECT COUNT_IF(DEPARTMENT_NM IS NULL OR CATEGORY_NM IS NULL OR SUBCATEGORY_NM IS NULL
                        OR REGION_NM IS NULL OR DIVISION_NM IS NULL OR LOCN_TYPE IS NULL) FROM line""")
    health += [("Fact rows with no matching item/day/location", orphans),
               ("Lines with a blank hierarchy name", null_names)]
    checks.append(("Every fact row links to item, day and location", f"{orphans} orphans", "0",
                   "PASS" if orphans == 0 else "FAIL"))
    checks.append(("Hierarchy names complete (Dept/Class/Subclass/Region/Division/Location Type)",
                   f"{null_names} blank", "0", "PASS" if null_names == 0 else "FAIL"))

    # 2. Bands per quarter (Page 2 chart + Last 4 table)
    dist_cols, dist = query(conn, base(db) + f"""
SELECT QIDX, COUNT(*) AS ITEMS,
       COUNT_IF(BAND = 'A') AS A, COUNT_IF(BAND = 'B') AS B, COUNT_IF(BAND = 'C') AS C, COUNT_IF(BAND = 'D') AS D,
       ROUND(100 * COUNT_IF(BAND = 'A') / COUNT(*), 1) AS A_PCT, ROUND(100 * COUNT_IF(BAND = 'B') / COUNT(*), 1) AS B_PCT,
       ROUND(100 * COUNT_IF(BAND = 'C') / COUNT(*), 1) AS C_PCT, ROUND(100 * COUNT_IF(BAND = 'D') / COUNT(*), 1) AS D_PCT,
       ROUND(100 * SUM(IFF(BAND = 'A', NS, 0)) / NULLIF(SUM(NS), 0), 1) AS A_SALES_PCT
FROM band WHERE QIDX BETWEEN {sel - 3} AND {sel} GROUP BY QIDX ORDER BY QIDX""")
    dist = [(qlabel(int(r[0])),) + tuple(r[1:]) for r in dist]
    dist_cols = ["QUARTER"] + dist_cols[1:]
    sums_ok = all(r[1] == r[2] + r[3] + r[4] + r[5] for r in dist)
    checks.append(("Bands add up: A+B+C+D = items, every quarter", f"{len(dist)} quarters checked", "all",
                   "PASS" if dist and sums_ok else "FAIL"))
    a_share = float(dist[-1][-1]) if dist else 0.0
    checks.append((f"Band A share of Net Sales, {sel_lbl}", f"{a_share:.1f}%", "about 80% (75–90%)",
                   "PASS" if 75 <= a_share <= 90 else "CHECK"))

    # 3. Selected quarter table (Page 2)
    _, sq_rows = query(conn, base(db) + f"""
SELECT b.BAND, COUNT(DISTINCT b.ITEM_ID) AS ITEMS, SUM(l.NS) AS NS, SUM(IFF(l.DISC > 0, l.NS, 0)) AS DISC_NS
FROM band b JOIN line l ON l.QIDX = b.QIDX AND l.ITEM_ID = b.ITEM_ID
WHERE b.QIDX = {sel} GROUP BY b.BAND""")
    got = {r[0]: r for r in sq_rows}
    items_all = sum(int(r[1]) for r in sq_rows) or 1
    ns_all = sum(Decimal(str(r[2])) for r in sq_rows) or Decimal(1)
    sel_cols = ["BAND", "ITEMS", "ITEMS_PCT", "NET_SALES", "MIX_PCT", "DISCOUNT_PENETRATION_PCT"]
    sel_rows = []
    for bnd in BANDS:
        _, items, ns, dns = got.get(bnd, (bnd, 0, Decimal(0), Decimal(0)))
        ns, dns = Decimal(str(ns)), Decimal(str(dns))
        sel_rows.append((f"Band {bnd}", items, 100 * items / items_all, ns.quantize(Decimal("0.01")),
                         100 * ns / ns_all, (100 * dns / ns) if ns else None))
    sel_rows.append(("Total", items_all, 100.0, ns_all.quantize(Decimal("0.01")), 100.0, None))

    # 4. Moved items (Page 2)
    mv_cols, mv = query(conn, base(db) + f"""
SELECT c.QIDX, COUNT(*) AS ITEMS_IN_BOTH, COUNT_IF(c.BAND <> p.BAND) AS MOVED,
       COUNT_IF(c.BAND < p.BAND) AS MOVED_UP, COUNT_IF(c.BAND > p.BAND) AS MOVED_DOWN
FROM band c JOIN band p ON p.ITEM_ID = c.ITEM_ID AND p.QIDX = c.QIDX - 3
WHERE c.QIDX BETWEEN {sel - 4} AND {sel} GROUP BY c.QIDX ORDER BY c.QIDX""")
    mv = [(f"{qlabel(int(r[0]) - 3)} → {qlabel(int(r[0]))}",) + tuple(r[1:]) for r in mv]
    mv_cols = ["WINDOW"] + mv_cols[1:]
    _, moved_list = query(conn, base(db) + f"""
SELECT c.ITEM_ID, MAX(l.ITEM_NM) AS ITEM, MAX(l.SUBCATEGORY_NM) AS SUBCLASS,
       'Band ' || p.BAND AS FROM_BAND, 'Band ' || c.BAND AS TO_BAND,
       IFF(c.BAND < p.BAND, 'up', 'down') AS DIRECTION
FROM band c
JOIN band p ON p.ITEM_ID = c.ITEM_ID AND p.QIDX = c.QIDX - 3
JOIN line l ON l.QIDX = c.QIDX AND l.ITEM_ID = c.ITEM_ID
WHERE c.QIDX = {sel} AND c.BAND <> p.BAND
GROUP BY c.ITEM_ID, p.BAND, c.BAND ORDER BY c.ITEM_ID""")
    moved_sel = len(moved_list)
    checks.append((f"Items moved band {qlabel(sel - 3)} → {sel_lbl}", f"{moved_sel} items", "> 0",
                   "PASS" if moved_sel > 0 else "CHECK"))
    checks.append(("Moved list never shows From = To", "0 rows with From = To", "0",
                   "PASS" if all(r[3] != r[4] for r in moved_list) else "FAIL"))
    earliest = qlabel(first_q + 3)
    checks.append(("Moved table needs 4 quarters of history", f"first data quarter {qlabel(first_q)}",
                   f"empty + 'not available' title before {earliest}", "INFO"))

    # 5. Page 1 by dimension
    dims = [by_dimension(conn, db, sel, "l.DEPARTMENT_NM", "DEPARTMENT"),
            by_dimension(conn, db, sel, "l.COLOUR_NM", "COLOUR"),
            by_dimension(conn, db, sel, "l.LOCN_TYPE", "LOCATION_TYPE")]
    top_dept = one(conn, base(db) + f"SELECT DEPARTMENT_NM FROM line WHERE QIDX = {sel} GROUP BY 1 ORDER BY SUM(NS) DESC LIMIT 1")
    drill = by_dimension(conn, db, sel, "l.CATEGORY_NM", f"CLASS (in {top_dept})", f"l.DEPARTMENT_NM = '{sq(top_dept)}'")

    # 6. Dynamic segmentation: one district vs the whole chain
    district = one(conn, base(db) + f"SELECT REGION_NM FROM line WHERE QIDX = {sel} GROUP BY 1 ORDER BY SUM(NS) DESC LIMIT 1")
    chain = band_counts(conn, db, sel)
    dist_b = band_counts(conn, db, sel, f"r.REGION_NM = '{sq(district)}'")
    loc_types = [r[0] for r in query(conn, f"SELECT DISTINCT LOCN_TYPE FROM {g}.DIM_LOCN WHERE LOCN_TYPE IS NOT NULL ORDER BY 1")[1]]
    lt = next((t for t in loc_types if "ware" in str(t).lower()), loc_types[0] if loc_types else None)
    lt_b = band_counts(conn, db, sel, f"l.LOCN_TYPE = '{sq(lt)}'") if lt else {}

    def count_row(name: str, bands: dict[str, str]) -> tuple:
        return (name,) + tuple(sum(1 for v in bands.values() if v == b) for b in BANDS) + (len(bands),)

    seg_cols = ["SCOPE", "A", "B", "C", "D", "ITEMS"]
    seg_rows = [count_row("Whole chain", chain), count_row(f"District = {district}", dist_b)]
    if lt:
        seg_rows.append(count_row(f"Location Type = {lt}", lt_b))
    changed = sorted((i, chain[i], dist_b[i]) for i in dist_b if i in chain and chain[i] != dist_b[i])
    names = {str(i): n for i, n in query(conn, base(db) + f"SELECT ITEM_ID, MAX(ITEM_NM) FROM line WHERE QIDX = {sel} GROUP BY 1")[1]}
    changed_rows = [(i, names.get(i, ""), f"Band {a}", f"Band {b}") for i, a, b in changed[:15]]
    checks.append((f"Bands recalculate inside one district ({district})",
                   f"{len(changed)} items change band vs chain", "> 0", "PASS" if changed else "CHECK"))

    # 7. Drill-through reference (Band A x top department)
    lines_page = one(conn, base(db) + f"""
SELECT COUNT(*) FROM line l JOIN band b ON b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
WHERE l.QIDX = {sel} AND b.BAND = 'A' AND l.DEPARTMENT_NM = '{sq(top_dept)}'""")
    lines_dept = one(conn, base(db, f"dp.DEPARTMENT_NM = '{sq(top_dept)}'") + f"""
SELECT COUNT(*) FROM line l JOIN band b ON b.QIDX = l.QIDX AND b.ITEM_ID = l.ITEM_ID
WHERE l.QIDX = {sel} AND b.BAND = 'A'""")

    # ---------------- Markdown ----------------
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    md = [
        f"# Report 2 validation — {sel_lbl}\n\n",
        f"Generated {ts} by `evidence/report2_validation.py` against `{db}.GOLD` (read-only). "
        "Report: `report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip`.\n\n",
        "**Method.** The script recomputes the report's ABC rule in SQL, independently of DAX: per quarter, "
        "items (by `ITEM_ID`, so SCD2 versions merge) are ranked by Net Sales; an item is **A** while the Net Sales "
        "of items ranked above it is below 80% of the positive total, **B** below 95%, otherwise **C**; Net Sales ≤ 0 "
        "is **D**. Bands are ranked once for the page scope, then split by the dimension — the same as `Band Engine`. "
        "Each table below is what one Power BI visual should show. Fill **DESKTOP** / **MATCH** while looking at the report.\n\n",
        f"**Desktop settings for every comparison:** Year **{sel_lbl[:4]}**, Quarter **Q{sel_lbl[-1]}**, "
        "all other slicers **All**, Mode **Count** unless a table says %.\n\n",
        "## Verdict (automatic)\n\n",
        table(["CHECK", "FOUND", "EXPECTED", "STATUS"], checks),
        "\nPASS/FAIL rows are decided by SQL. CHECK means look closer. INFO is context. "
        "The Desktop comparisons below are the manual part.\n\n",
        "## 1. Model data health\n\n",
        "Desktop: scratch Card → Sum of `FCT_SALES[NET_SALES_AMT]` (Year/Quarter slicers do not filter a plain sum).\n\n",
        table(["METRIC", "SNOWFLAKE"], health, desktop=True),
        f"\n## 2. Page 2 — Last 4 Quarters ({qlabel(sel - 3)} → {sel_lbl})\n\n",
        "Desktop: Quarterly Distribution → **Last 4 Quarters** table (Count: A–D; % mode: the `_PCT` columns) "
        "and the 100% stacked column (rows must be in this order, oldest first).\n\n",
        table(dist_cols, dist, desktop=True),
        "\n`A_SALES_PCT` = Band A share of Net Sales in that quarter (≈ 80% by construction of the rule).\n\n",
        f"## 3. Page 2 — Selected Quarter ({sel_lbl})\n\n",
        "Desktop: **Selected Quarter** table (Items, % Items, Net Sales, Mix %). "
        "`DISCOUNT_PENETRATION_PCT` = Net Sales on discounted lines ÷ Net Sales (stacked-bar tooltip on Page 1).\n\n",
        table(sel_cols, sel_rows, desktop=True),
        f"\n## 4. Page 2 — Items that moved band\n\n",
        "Moved counts per 4-quarter window (first quarter → last quarter; items with sales in both):\n\n",
        table(mv_cols, mv, desktop=True),
        f"\nMoved table for {sel_lbl} ({moved_sel} rows; title should read "
        f"*Items that moved band between {qlabel(sel - 3)} and {sel_lbl}*). "
        f"Selecting a quarter before **{earliest}** must show an empty table and the *not available* title.\n\n",
        table(["ITEM_ID", "ITEM", "SUBCLASS", "FROM_BAND", "TO_BAND", "DIRECTION"], moved_list),
        f"\nDesktop row count: ______ · Same items: Y / N\n\n",
        f"## 5. Page 1 — Selected Dimension vs Performance Band ({sel_lbl})\n\n",
        "Desktop: **By Dimension** view, click each Dimension tile; compare the Table Grid "
        "(Count: A–D/TOTAL; % mode: `_PCT` columns; **Sales Mix %** column = `SALES_MIX_A_PCT`). "
        "The clustered column must show the same A–D counts. The **Total** row is page-level, so it is not the sum "
        "of the rows when an item appears in more than one row (e.g. sold in both location types).\n\n",
    ]
    for cols, rows in dims:
        md += [f"### Dimension = {cols[0].replace('_', ' ').title()}\n\n", table(cols, rows, desktop=True), "\n"]
    md += [
        f"## 6. Page 1 — Drill path (Department → Class)\n\n",
        f"Desktop: **Drill path** view → drill down on **{top_dept}** (largest department in {sel_lbl}). "
        "Bands stay page-level, so these counts must match the Class bars after drilling.\n\n",
        table(drill[0], drill[1], desktop=True),
        "\n## 7. Dynamic segmentation — bands follow the filters\n\n",
        f"Desktop: set the **District** filter to **{district}** (largest district by Net Sales), then "
        f"Location Type = **{lt}**. Page 1 Total row A–D must match.\n\n",
        table(seg_cols, seg_rows, desktop=True),
        f"\nItems whose band differs inside **{district}** vs the chain ({len(changed)} total, first 15 shown) — "
        "proof that *a chain Band A item can be Band C in one district*:\n\n",
        table(["ITEM_ID", "ITEM", "CHAIN_BAND", "DISTRICT_BAND"], changed_rows),
        "\n## 8. Drill through — record count reference\n\n",
        f"Desktop: Page 1, By Dimension = Department → right-click the **Band A** bar of **{top_dept}** → "
        "Drill through → Item Sales Detail → read **Records**.\n\n",
        table(["SCOPE", "LINES"], [
            (f"Band A items (ranked page-level) × {top_dept}", lines_page),
            (f"Band A items (re-ranked inside {top_dept} only)", lines_dept),
        ], desktop=True),
        "\nRecords should equal one of these. The first applies if the detail page keeps page-level bands; "
        "the second if the drilled Department filter re-ranks items (it acts like a slicer on that page).\n\n",
        "## 9. Behaviour checks (manual — not scriptable)\n\n",
        "| # | Check | Pass |\n|---|---|---|\n",
        "| 1 | Dimension tiles (Total, Department, Class, Subclass, Size, Colour, Region, District, Location Type) regroup clustered column, Table Grid and stacked bar; titles follow | |\n",
        "| 2 | Count / % toggle switches values and titles; Sales Mix % column unchanged | |\n",
        "| 3 | Stacked bar: every bar's segments add to 100%; tooltip shows Discount Penetration | |\n",
        "| 4 | Drill path: Department → Class → Subclass → Item and back up; Dimension tiles hidden | |\n",
        "| 5 | By Dimension restores the Dimension chart and tiles | |\n",
        "| 6 | Reset filters (from either view) restores defaults **and** the By Dimension layout | |\n",
        "| 7 | Next (Page 1) / Back (Page 2) navigate; drill-through Back returns to the source page | |\n",
        "| 8 | Drill-through header shows the passed filters; Records card = table rows | |\n",
        "| 9 | Save → close → reopen keeps defaults | |\n\n",
        "## 10. Screenshots (only these)\n\n",
        "Save under `evidence/screenshots/report2/` and link them here.\n\n",
        "| File | What it shows |\n|---|---|\n",
        f"| `01_page1_department_count.png` | Page 1, {sel_lbl}, Department, Count (compare with §5) |\n",
        "| `02_page1_colour_percent.png` | Page 1, Colour, % mode |\n",
        f"| `03_page1_drill_class.png` | Drill path drilled into {top_dept} (compare with §6) |\n",
        f"| `04_page1_district_filter.png` | District = {district} (compare with §7) |\n",
        "| `05_page2_quarterly.png` | Page 2 chart + Last 4 + Selected Quarter + Moved (compare with §2–§4) |\n",
        "| `06_drillthrough_detail.png` | Item Sales Detail with filter summary and Records (compare with §8) |\n\n",
        "## Approval\n\n",
        "| | |\n|---|---|\n| Reviewed by | |\n| Date | |\n| Desktop refreshed before review | Y / N |\n"
        "| Mismatches found (section and reason) | |\n| **Result** | APPROVED / CHANGES NEEDED |\n",
    ]
    return "".join(md), sel_lbl.replace(" ", ""), checks


def main(argv: list[str]) -> None:
    db = arg(argv, "--db", "MEDALLION_HIST_DB")
    out = Path(arg(argv, "--out", str(RESULTS_DIR)))
    out.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        text, sel, checks = build(conn, db, arg(argv, "--sel"))
    finally:
        conn.close()
    path = out / f"report2_validation_{sel}.md"
    path.write_text(text, encoding="utf-8")
    print(f"wrote {path}")
    for c in checks:
        print(f"  {c[3]:5} {c[0]}: {c[1]}")


if __name__ == "__main__":
    main(sys.argv[1:])
