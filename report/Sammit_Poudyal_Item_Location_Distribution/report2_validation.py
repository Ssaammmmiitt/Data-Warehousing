"""Report 2 validation — runs evidence/report2/validate_report2.sql and writes the UAT / reconciliation record.

The SQL file holds every check (S01 … S18, paired with D01 … D18 in validate_report2.dax). This script runs it
on one Snowflake session, then writes evidence/report2/REPORT2_UAT.md with the Snowflake values filled in and
an empty Power BI column per check, to complete from the DAX query view screenshots.

Run inside the Airflow container (snowflake_medallion connection; GOLD is only read, work tables are TEMPORARY):

    docker compose run --rm airflow-cli python /opt/airflow/evidence/report2_validation.py
    docker compose run --rm airflow-cli python /opt/airflow/evidence/report2_validation.py --sel 2026Q4 --db MEDALLION_HIST_DB
"""
from __future__ import annotations

import re
import sys
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from run_queries import EVIDENCE_DIR, connect, query

SQL_FILE = EVIDENCE_DIR / "report2" / "validate_report2.sql"
OUT_FILE = EVIDENCE_DIR / "report2" / "REPORT2_UAT.md"
SHOTS = "../screenshots/report2"
BAND_NAME = {1: "A", 2: "B", 3: "C", 4: "D"}


def arg(argv: list[str], name: str, default: str | None = None) -> str | None:
    return argv[argv.index(name) + 1] if name in argv else default


def statements(sql: str):
    """Yield (check id, title, statement) for each statement; id is None for setup statements."""
    for chunk in re.split(r";\s*\n", sql):
        marker = re.search(r"^--\s*@(S\d+)\s+(.*)$", chunk, re.M)
        body = "\n".join(l for l in chunk.splitlines() if not l.strip().startswith("--")).strip()
        if body:
            yield (marker.group(1), marker.group(2).strip()) if marker else (None, None), body


def run(conn, db: str, year: int, qn: int) -> tuple[dict, dict]:
    sql = SQL_FILE.read_text(encoding="utf-8")
    sql = re.sub(r"(?m)^USE DATABASE \w+;", f"USE DATABASE {db};", sql)
    sql = re.sub(r"(?m)^SET \(YR, QN\) = \(\d+, \d+\);", f"SET (YR, QN) = ({year}, {qn});", sql)
    results: dict[str, tuple[str, list[str], list[tuple]]] = {}
    for (key, title), body in statements(sql):
        cols, rows = query(conn, body)
        if key:
            results[key] = (title, cols, rows)
            print(f"  {key} {title}: {len(rows)} rows")
    _, row = query(conn, "SELECT $TOP_REGION, $TOP_DEPT")
    return results, {"region": row[0][0], "dept": row[0][1]}


# ---------------------------------------------------------------- formatting

def fmt(col: str, v) -> str:
    if v is None:
        return "–"
    if isinstance(v, (datetime, date)):
        return v.isoformat()[:10]
    if col in ("YEAR", "QIDX") or col.endswith("_ID"):
        return str(v)
    if col == "START_SHARE":
        return f"{float(v):.2f}%"
    if col.endswith("PCT"):
        return f"{float(v):.1f}%"
    if isinstance(v, (int, Decimal, float)) and not isinstance(v, bool):
        d = Decimal(str(v))
        return f"{int(d):,}" if d == d.to_integral_value() else f"{d:,.2f}"
    return str(v)


def label(col: str) -> str:
    return col.replace("_PCT", " %").replace("_", " ").capitalize().replace(" a ", " A ")


def grid(cols: list[str], rows: list[tuple], extra: tuple[str, ...] = ("Power BI", "Match")) -> str:
    """Multi-row result; extra empty columns for the reviewer."""
    head = [label(c) if not re.fullmatch(r"[A-D]", c) else c for c in cols] + list(extra)
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---:" if i else "---" for i in range(len(head))) + "|"]
    for r in rows:
        out.append("| " + " | ".join([fmt(c, v) for c, v in zip(cols, r)] + [""] * len(extra)) + " |")
    if not rows:
        out.append("| _no rows_ |" + " |" * (len(head) - 1))
    return "\n".join(out) + "\n"


def pivot(cols: list[str], row: tuple, expect: dict[str, str] | None = None) -> str:
    """One-row result shown as Check | Snowflake | Power BI | Match (plus Expected when given)."""
    expect = expect or {}
    has_exp = bool(expect)
    head = "| Check | Snowflake (SQL) |" + (" Expected |" if has_exp else "") + " Power BI (DAX) | Match |"
    out = [head, "|---|---:|" + ("---:|" if has_exp else "") + "---:|:---:|"]
    for c, v in zip(cols, row):
        out.append(f"| {label(c)} | {fmt(c, v)} |" + (f" {expect.get(c, '')} |" if has_exp else "") + "  |  |")
    return "\n".join(out) + "\n"


def shot(key: str) -> str:
    d = "D" + key[1:]
    return f"DAX: **{d}** in `validate_report2.dax` · Screenshot: [{d}.png]({SHOTS}/dax/{d}.png)\n\n"


def verdict(ok: bool | None) -> str:
    return "–" if ok is None else ("PASS" if ok else "**FAIL**")


# ---------------------------------------------------------------- document

def build(res: dict, var: dict, db: str, sel_lbl: str) -> tuple[str, list[tuple]]:
    def r(key):
        return res[key][1], res[key][2]

    region, dept = var["region"], var["dept"]
    c01, (t01,) = r("S01")
    tot = dict(zip(c01, t01))
    c02, (t02,) = r("S02")
    dq = dict(zip(c02, t02))
    c03, (t03,) = r("S03")
    per = dict(zip(c03, t03))
    c05, years = r("S05")
    c06, last4 = r("S06")
    c07, selq = r("S07")
    selb = {row[0]: dict(zip(c07, row)) for row in selq}
    c08, depts = r("S08")
    c13, seg = r("S13")
    c14, changed = r("S14")
    c15, cut = r("S15")
    c16, moved = r("S16")
    c17, moved_list = r("S17")
    c18, (t18,) = r("S18")

    # automatic checks (SQL only)
    dq_keys = [k for k in c02 if k not in ("ITEM_IDS", "ITEM_VERSIONS")]
    year_sum = sum(Decimal(str(y[-1])) for y in years)
    rule_ok = all(
        (b == 4) == (Decimal(str(ns)) <= 0)
        and (b == 4 or (b == 1) == (float(sp) < 80) and (b == 3) == (float(sp) >= 95))
        for _, ns, sp, b in cut
    )
    last4_ok = all(row[2] + row[3] + row[4] + row[5] == row[6] for row in last4)
    a_share = float(last4[-1][-1]) if last4 else 0.0
    dept_total = depts[-1] if depts else None
    region_row = next((s for s in seg if s[0].startswith("2")), None)
    checks = [
        ("Net Sales = Gross Sales − Discount on every line", tot["NET_NOT_GROSS_LESS_DISCOUNT"] == 0),
        ("No duplicate sales lines", tot["DUPLICATE_SALES_LINES"] == 0),
        ("No orphan rows, duplicate keys or blank hierarchy names", all(dq[k] == 0 for k in dq_keys)),
        ("Every sale sits on its own calendar date", per["SALES_ON_WRONG_DATE"] == 0),
        ("Year totals add up to the all-period Net Sales", abs(year_sum - Decimal(str(tot["NET_SALES"]))) < Decimal("0.01")),
        ("Band rule holds at the 80% / 95% cut-offs", rule_ok),
        ("A + B + C + D = items in each of the last 4 quarters", last4_ok),
        (f"Band A carries about 80% of Net Sales in {sel_lbl} ({a_share:.1f}%)", 75 <= a_share <= 90),
        (f"Bands re-rank inside Region {region} ({len(changed)} items change band)", len(changed) > 0),
        (f"Items moved band in the {sel_lbl} window ({len(moved_list)})", len(moved_list) > 0),
    ]
    auto_ok = all(ok for _, ok in checks)

    def pct_rows(rows):
        return [(row[0],) + tuple(round(100 * Decimal(row[i]) / Decimal(row[5]), 1) if row[5] else None for i in (1, 2, 3, 4)) for row in rows]

    band_a, band_b = selb.get("Band A", {}), selb.get("Band B", {})
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    yr, qn = sel_lbl.split(" Q")
    md: list[str] = []
    add = md.append

    add(f"# Report 2 — Validation, Reconciliation and UAT\n\n")
    add("| | |\n|---|---|\n")
    add("| Report | Item & Location Distribution (`report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip`) |\n")
    add(f"| Data | Snowflake `{db}.GOLD` (import model refreshed before testing) |\n")
    add(f"| Quarter under test | **{sel_lbl}** · Region test: **{region}** · Department test: **{dept}** |\n")
    add(f"| Snowflake values generated | {ts} by `evidence/report2_validation.py` |\n")
    add("| Tester / date | |\n")
    add("| Overall result | ☐ Pass ☐ Pass with notes ☐ Fail |\n\n")

    add("## 1. Result at a glance\n\n")
    add("| Area | Evidence | Snowflake self-checks | Power BI matches SQL |\n|---|---|:---:|:---:|\n")
    add(f"| Data reconciliation | S01–S05 ↔ D01–D05 | {verdict(all(ok for _, ok in checks[:5]))} | ☐ |\n")
    add(f"| Performance band engine | S06–S15 ↔ D06–D15 | {verdict(all(ok for _, ok in checks[5:9]))} | ☐ |\n")
    add(f"| Quarter migration | S16–S18 ↔ D16–D18 | {verdict(checks[9][1])} | ☐ |\n")
    add("| UAT scenarios (§6) | screenshots U01–U14 | – | ☐ |\n")
    add("| Interaction and design (§7) | report settings + screenshots | – | ☐ |\n\n")
    add("Snowflake self-checks (decided by SQL alone, before Power BI is opened):\n\n")
    add("| Check | Result |\n|---|:---:|\n" + "".join(f"| {n} | {verdict(ok)} |\n" for n, ok in checks) + "\n")
    if not auto_ok:
        add("> A self-check failed: fix the data before comparing Power BI.\n\n")

    add("## 2. How the report was checked\n\n")
    add("Every number is produced twice, by two engines that share no code, and must be identical:\n\n")
    add("| Route | File | What it proves |\n|---|---|---|\n")
    add("| SQL on Snowflake | `evidence/report2/validate_report2.sql` (checks **S01–S18**) | What the numbers *should* be, straight from GOLD. The ABC rule is re-implemented in SQL. |\n")
    add("| DAX on the model | `evidence/report2/validate_report2.dax` (queries **D01–D18**) | What the report *does* show: each query calls the report's own measures (`Cell A`, `Items By Band`, `Detail Rows`, `Band Moved` …). |\n")
    add("| UAT in Power BI Desktop | §6 and §7 below | The visuals, slicers, buttons, drill and drill-through behave as the brief asks. |\n\n")
    add("**Rule.** A check passes when the Power BI (DAX) value equals the Snowflake value (money to the cent, percentages to 0.1). "
        "Write the DAX value in the *Power BI* column, or `=` when it is identical, and tick *Match*.\n\n")
    add("**Running the DAX.** Power BI Desktop → *DAX query view* → New query → paste `validate_report2.dax` → Run. "
        f"Each `EVALUATE` opens one result tab (D01 … D18). The file sets the Year/Quarter slicer context to {sel_lbl}, "
        "Mode = Count, all other slicers = All, exactly like the report defaults. "
        f"Screenshot each tab to `evidence/screenshots/report2/dax/Dnn.png`.\n\n")
    add("**Band rule under test** (`Band Engine`): per quarter, items (by `ITEM_ID`, so SCD2 versions merge) are ranked by Net Sales. "
        "An item is **A** while the Net Sales of the items ranked above it is below 80% of the positive total, **B** below 95%, "
        "otherwise **C**; Net Sales ≤ 0 is **D**. Bands are ranked once for the page scope (all active slicers), then split by the dimension.\n\n")

    add("## 3. Data reconciliation\n\n")
    add("### 3.1 Totals, all periods (S01 ↔ D01)\n\n")
    add(pivot(c01, t01, {"DUPLICATE_SALES_LINES": "0", "NET_NOT_GROSS_LESS_DISCOUNT": "0"}))
    add("\nDiscount Penetration = Net Sales on discounted lines ÷ Net Sales.\n\n" + shot("S01"))
    add("### 3.2 Data quality (S02 ↔ D02)\n\n")
    add(pivot(c02, t02, {k: "0" for k in dq_keys}))
    add("\n" + shot("S02"))
    add("### 3.3 Sales period (S03 ↔ D03)\n\n")
    add(pivot(c03, t03, {"SALES_ON_WRONG_DATE": "0"}))
    add("\n`Slicer quarters` = rows in the `Slicer Period` table (calendar quarters up to 2026 Q4).\n\n" + shot("S03"))
    add("### 3.4 Net Sales by quarter (S04 ↔ D04)\n\n")
    add(grid(*r("S04")))
    add("\n" + shot("S04"))
    add("### 3.5 Net Sales by year (S05 ↔ D05)\n\n")
    add(grid(c05, years))
    add(f"\nGrand total of the years = **{fmt('', year_sum)}** = S01 Net Sales.\n\n" + shot("S05"))

    add(f"## 4. Performance band reconciliation — {sel_lbl}\n\n")
    add("### 4.1 The rule at the cut-offs (S15 ↔ D15)\n\n")
    add("*Start share* = Net Sales of the items ranked above, as a share of the positive total. Shown for items near the "
        "80% and 95% cut-offs. Band code 1 = A, 2 = B, 3 = C, 4 = D: the code must change exactly where Start share reaches 80 and 95.\n\n")
    add(grid(c15, cut))
    add("\n" + shot("S15"))
    add(f"### 4.2 Last 4 quarters — Page 2 stacked column and table (S06 ↔ D06)\n\n")
    add(grid(c06[1:], [row[1:] for row in last4]))
    add("\n" + shot("S06"))
    add(f"### 4.3 Selected Quarter table and drill-through records (S07 ↔ D07)\n\n")
    add(grid(c07, selq))
    add("\n`Detail records` = rows the Item Sales Detail page lists when you drill through on that band with Dimension = Total "
        "(measure `Detail Rows`, also the *Records* card).\n\n" + shot("S07"))
    add("### 4.4 Page 1 — Dimension = Department (S08 ↔ D08, % mode D08b)\n\n")
    add(grid(c08, depts))
    add("\nThe **Total** row is ranked on the page, not summed: an item counts once even if it appears in several rows. "
        "In % mode (D08b) each cell = count ÷ the row Total:\n\n")
    add(grid(["DEPARTMENT", "A_PCT", "B_PCT", "C_PCT", "D_PCT"], pct_rows(depts)))
    add("\n" + shot("S08") + f"% mode screenshot: [D08b.png]({SHOTS}/dax/D08b.png)\n\n")
    add("### 4.5 Page 1 — Dimension = Colour (S09 ↔ D09)\n\n" + grid(*r("S09")) + "\n" + shot("S09"))
    add("### 4.6 Page 1 — Dimension = Location Type (S10 ↔ D10)\n\n" + grid(*r("S10")) + "\n" + shot("S10"))
    add(f"### 4.7 Drill path — Department → Class inside {dept} (S11 ↔ D11, S12 ↔ D12)\n\n")
    add("Expanded inside the drill chart (bands ranked on the whole page):\n\n" + grid(*r("S11")) + "\n" + shot("S11"))
    add(f"With the Department slicer = {dept} (bands re-ranked inside the department):\n\n" + grid(*r("S12")) + "\n" + shot("S12"))
    add("Record which one the drilled chart shows (screenshot U05): ☐ page-ranked (S11) ☐ re-ranked (S12). "
        "Both are valid; the guide documents page-level ranking.\n\n")
    add("### 4.8 Dynamic segmentation — bands follow the slicers (S13 ↔ D13, S14 ↔ D14)\n\n")
    add(grid(c13, seg))
    add(f"\nItems whose band differs inside Region **{region}** compared with the whole chain "
        f"({len(changed)} items; 1 = A … 4 = D). This is the brief's *a chain Band A item can be Band C in one region*:\n\n")
    add(grid(c14, changed))
    add(f"\nD14 must return the same {len(changed)} rows (scroll the result; two screenshots are fine).\n\n"
        + shot("S13") + f"D14 screenshot: [D14.png]({SHOTS}/dax/D14.png)\n\n")

    add("## 5. Quarter migration — Page 2 *Items that moved band*\n\n")
    add("### 5.1 Moved items per 4-quarter window (S16 ↔ D16)\n\n" + grid(c16, moved) + "\n" + shot("S16"))
    add(f"### 5.2 Items that moved in the {sel_lbl} window (S17 ↔ D17)\n\n")
    add(grid(c17, moved_list))
    add(f"\n{len(moved_list)} rows; no row may have From = To.\n\n" + shot("S17"))
    add("### 5.3 History needed (S18 ↔ D18)\n\n" + pivot(c18, t18))
    add(f"\nD18 must show the normal title for {sel_lbl} and the *not available … pick {t18[1]} or later* title for 2023 Q3.\n\n" + shot("S18"))

    add("## 6. UAT script\n\n")
    add(f"Start every scenario from **Reset filters** (Year {yr}, Quarter Q{qn}, Mode Count, Dimension Department, By Dimension view). "
        "Screenshots go to `evidence/screenshots/report2/uat/Unn.png`.\n\n")
    add("| # | Scenario | Steps | Expected | Actual | Result |\n|---|---|---|---|---|:---:|\n")
    uat = [
        ("U01", "Default view", "Open the report on Page 1.",
         f"Year {yr}, Quarter Q{qn}, Count, Department; grid Total row = A {fmt('', dept_total[1])} / B {fmt('', dept_total[2])} / "
         f"C {fmt('', dept_total[3])} / D {fmt('', dept_total[4])} = {fmt('', dept_total[5])} items (§4.4)" if dept_total else "§4.4"),
        ("U02", "Selected dimension", "Click each Dimension tile: Total, Department, Class, Subclass, Size, Colour, Region, District, Location Type.",
         "Clustered column, Table grid and stacked bar regroup; titles name the dimension; Department / Colour / Location Type match §4.4–4.6"),
        ("U03", "Count / % toggle", "Switch Mode to %, then back to Count.",
         "Cells become shares of the row Total (§4.4 % table); titles say %; Sales Mix % column unchanged"),
        ("U04", "Sales mix and discount", "Dimension = Total; hover the Band A segment of the stacked bar.",
         f"Segments of each bar add to 100%; tooltip shows Items, Net Sales, Discount Penetration (Band A {fmt('DISCOUNT_PENETRATION_PCT', band_a.get('DISCOUNT_PENETRATION_PCT'))})"),
        ("U05", "Drill path", f"Click *Drill path*; drill down on {dept}; continue to Subclass and Item; drill up to Department.",
         f"Class bars for {dept} match §4.7; title shows the level; Dimension tiles hidden; drill up returns to Department"),
        ("U06", "Back to By Dimension", "Click *By Dimension*.", "Dimension chart and tiles return; drill chart hidden"),
        ("U07", "Bands follow slicers", f"Set Region = {region}.",
         f"Total row = {' / '.join(fmt('', v) for v in region_row[1:5])} = {fmt('', region_row[5])} items (§4.8)" if region_row else "§4.8"),
        ("U08", "Reset filters", "From Drill path with slicers changed, click *Reset filters*.",
         "All slicers back to defaults and the By Dimension layout restored (tiles visible)"),
        ("U09", "Next / Back", "Page 1 *Next* → Page 2; Page 2 *Back* → Page 1.", "Navigates; Year/Quarter/Region/Location Type/Department stay in sync"),
        ("U10", "Quarterly distribution", f"Page 2, {sel_lbl}.",
         f"Last 4 table = §4.2; Selected Quarter = §4.3 (Band A {fmt('', band_a.get('ITEMS'))} items, {fmt('MIX_PCT', band_a.get('MIX_PCT'))} of Net Sales); "
         f"Moved table {len(moved_list)} rows (§5.2)"),
        ("U11", "Moved needs history", "Page 2, select 2023 Q3.", f"Moved table empty; title says not available, pick {t18[1]} or later"),
        ("U12", "Drill through", "Page 1, Dimension = Total; right-click the Band B column → Drill through → Item Sales Detail.",
         f"Header lists the passed filters (Band B, {sel_lbl}); Records = {fmt('', band_b.get('DETAIL_RECORDS'))} (§4.3)"),
        ("U13", "Drill-through Back", "Click *Back* on the detail page.", "Returns to Page 1 with its filters unchanged"),
        ("U14", "Save and reopen", "Reset, save, close, reopen.", "Opens on Page 1 in the default state of U01"),
    ]
    for u in uat:
        add(f"| {u[0]} | {u[1]} | {u[2]} | {u[3]} | | ☐ |\n")

    add("\n## 7. Interaction and design tests\n\n")
    add("Settings read from the PBIR report files; confirm each one in Desktop.\n\n")
    add("| # | Test | Configured | Result |\n|---|---|---|:---:|\n")
    design = [
        ("Visual interactions", "Page 1: 41 of 50 visual pairs set to *None*; Page 2: 22 of 50; detail page: 21 of 23. Clicking a bar must not filter the other visuals unless intended"),
        ("Slicer selection", "Region, Location Type, Department, Subclass, Quarter: single select, dropdown. Year: confirm single select"),
        ("Slicer sync", "Year, Quarter, Region, Location Type, Department, Mode synced Page 1 ↔ Page 2"),
        ("Dimension slicer", "9 options, including **Total**; hidden in the Drill path view"),
        ("Drill chart", "Separate clustered column on the `Product` hierarchy (Department → Class → Subclass → Item); Persist hierarchy level Off"),
        ("Bookmarks", "Reset – Page 1 (Data + Display), Reset – Page 2, View - Dimension, View - Hierarchy (Display only)"),
        ("Drill-through fields", "12: Band, Item ID, Department, Class, Subclass, Size, Colour, Region, District, Store, Location Type, Year Quarter"),
        ("Detail page", "Hidden in view mode; Back button; Filter Summary card; Records card = `Detail Rows`"),
        ("Disconnected period slicers", "`Slicer Period` has no relationship; measures read it through `Sel Q Idx`, so plain column sums are not filtered by Year/Quarter"),
        ("Housekeeping", "Hidden matrix (pivot table) visuals remain on Page 2 and the detail page; delete them if unused"),
    ]
    for i, (t, c) in enumerate(design, 1):
        add(f"| I{i:02d} | {t} | {c} | ☐ |\n")

    add("\n## 8. Expected behaviours (not defects)\n\n")
    add("- The grid **Total** row is not the sum of the rows when one item sits in several rows (two location types, several colours).\n")
    add("- Bands re-rank when a slicer narrows the page (§4.8). This is required by the brief.\n")
    add(f"- The Moved table needs four quarters of history: empty before {t18[1]}.\n")
    add("- The drill chart title uses `ISINSCOPE`; if Desktop does not refresh it, the guide's static-title fallback applies.\n")
    add("- `Detail records` counts sales lines, not items.\n\n")

    add("## 9. Evidence index\n\n")
    add("| Folder | Files |\n|---|---|\n")
    add("| `evidence/screenshots/report2/dax/` | D01 … D18 and D08b: one DAX query view result tab each |\n")
    add("| `evidence/screenshots/report2/uat/` | U01 … U14: the UAT scenarios above |\n")
    add("| `evidence/report2/` | `validate_report2.sql`, `validate_report2.dax`, this file |\n\n")

    add("## 10. Sign-off\n\n")
    add("| | |\n|---|---|\n| Mismatches (check id, SQL, DAX, cause) | |\n| Fixes applied | |\n"
        "| Reviewed by | |\n| Date | |\n| **Result** | ☐ Approved ☐ Changes needed |\n")
    return "".join(md), checks


def main(argv: list[str]) -> None:
    db = arg(argv, "--db", "MEDALLION_HIST_DB")
    sel = (arg(argv, "--sel", "2026Q4") or "2026Q4").upper()
    year, qn = (int(x) for x in sel.split("Q"))
    out = Path(arg(argv, "--out", str(OUT_FILE)))
    conn = connect()
    try:
        res, var = run(conn, db, year, qn)
    finally:
        conn.close()
    text, checks = build(res, var, db, f"{year} Q{qn}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"wrote {out}")
    for name, ok in checks:
        print(f"  {verdict(ok):8} {name}")


if __name__ == "__main__":
    main(sys.argv[1:])
