# Report 2 validation — 2026 Q4

Generated 2026-12-07 11:40:28Z by `evidence/report2_validation.py` against `MEDALLION_HIST_DB.GOLD` (read-only). Report: `report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip`.

**Method.** The script recomputes the report's ABC rule in SQL, independently of DAX: per quarter, items (by `ITEM_ID`, so SCD2 versions merge) are ranked by Net Sales; an item is **A** while the Net Sales of items ranked above it is below 80% of the positive total, **B** below 95%, otherwise **C**; Net Sales ≤ 0 is **D**. Bands are ranked once for the page scope, then split by the dimension — the same as `Band Engine`. Each table below is what one Power BI visual should show. Fill **DESKTOP** / **MATCH** while looking at the report.

**Desktop settings for every comparison:** Year **2026**, Quarter **Q4**, all other slicers **All**, Mode **Count** unless a table says %.

## Verdict (automatic)

| CHECK | FOUND | EXPECTED | STATUS |
|---|---|---|---|
| Every fact row links to item, day and location | 0 orphans | 0 | PASS |
| Hierarchy names complete (Dept/Class/Subclass/Region/Division/Location Type) | 0 blank | 0 | PASS |
| Bands add up: A+B+C+D = items, every quarter | 4 quarters checked | all | PASS |
| Band A share of Net Sales, 2026 Q4 | 80.0% | about 80% (75–90%) | PASS |
| Items moved band 2026 Q1 → 2026 Q4 | 37 items | > 0 | PASS |
| Moved list never shows From = To | 0 rows with From = To | 0 | PASS |
| Moved table needs 4 quarters of history | first data quarter 2023 Q1 | empty + 'not available' title before 2023 Q4 | INFO |
| Bands recalculate inside one district (Puget Sound) | 21 items change band vs chain | > 0 | PASS |

PASS/FAIL rows are decided by SQL. CHECK means look closer. INFO is context. The Desktop comparisons below are the manual part.

## 1. Model data health

Desktop: scratch Card → Sum of `FCT_SALES[NET_SALES_AMT]` (Year/Quarter slicers do not filter a plain sum).

| METRIC | SNOWFLAKE | DESKTOP | MATCH |
|---|---|---|---|
| Fact rows | 1,508,097 |  |  |
| Net Sales, all periods | 40,588,605.49 |  |  |
| Units, all periods | 3,637,980 |  |  |
| First / last sale date | 2023-01-01 / 2026-11-24 |  |  |
| Distinct ITEM_ID | 200 |  |  |
| ITEM_ID with >1 SCD2 version | 78 |  |  |
| Fact rows with no matching item/day/location | 0 |  |  |
| Lines with a blank hierarchy name | 0 |  |  |

## 2. Page 2 — Last 4 Quarters (2026 Q1 → 2026 Q4)

Desktop: Quarterly Distribution → **Last 4 Quarters** table (Count: A–D; % mode: the `_PCT` columns) and the 100% stacked column (rows must be in this order, oldest first).

| QUARTER | ITEMS | A | B | C | D | A_PCT | B_PCT | C_PCT | D_PCT | A_SALES_PCT | DESKTOP | MATCH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2026 Q1 | 180 | 85 | 58 | 37 | 0 | 47.2% | 32.2% | 20.6% | 0.0% | 80.3% |  |  |
| 2026 Q2 | 180 | 87 | 56 | 37 | 0 | 48.3% | 31.1% | 20.6% | 0.0% | 80.2% |  |  |
| 2026 Q3 | 180 | 87 | 54 | 39 | 0 | 48.3% | 30.0% | 21.7% | 0.0% | 80.1% |  |  |
| 2026 Q4 | 180 | 84 | 55 | 41 | 0 | 46.7% | 30.6% | 22.8% | 0.0% | 80.0% |  |  |

`A_SALES_PCT` = Band A share of Net Sales in that quarter (≈ 80% by construction of the rule).

## 3. Page 2 — Selected Quarter (2026 Q4)

Desktop: **Selected Quarter** table (Items, % Items, Net Sales, Mix %). `DISCOUNT_PENETRATION_PCT` = Net Sales on discounted lines ÷ Net Sales (stacked-bar tooltip on Page 1).

| BAND | ITEMS | ITEMS_PCT | NET_SALES | MIX_PCT | DISCOUNT_PENETRATION_PCT | DESKTOP | MATCH |
|---|---|---|---|---|---|---|---|
| Band A | 84 | 46.7% | 1,419,275.48 | 80.0% | 32.2% |  |  |
| Band B | 55 | 30.6% | 267,288.02 | 15.1% | 32.6% |  |  |
| Band C | 41 | 22.8% | 87,380.50 | 4.9% | 31.7% |  |  |
| Band D | 0 | 0.0% | 0 | 0.0% |  |  |  |
| Total | 180 | 100.0% | 1,773,944 | 100.0% |  |  |  |

## 4. Page 2 — Items that moved band

Moved counts per 4-quarter window (first quarter → last quarter; items with sales in both):

| WINDOW | ITEMS_IN_BOTH | MOVED | MOVED_UP | MOVED_DOWN | DESKTOP | MATCH |
|---|---|---|---|---|---|---|
| 2025 Q1 → 2025 Q4 | 180 | 32 | 15 | 17 |  |  |
| 2025 Q2 → 2026 Q1 | 180 | 34 | 14 | 20 |  |  |
| 2025 Q3 → 2026 Q2 | 180 | 35 | 18 | 17 |  |  |
| 2025 Q4 → 2026 Q3 | 170 | 46 | 22 | 24 |  |  |
| 2026 Q1 → 2026 Q4 | 170 | 37 | 15 | 22 |  |  |

Moved table for 2026 Q4 (37 rows; title should read *Items that moved band between 2026 Q1 and 2026 Q4*). Selecting a quarter before **2023 Q4** must show an empty table and the *not available* title.

| ITEM_ID | ITEM | SUBCLASS | FROM_BAND | TO_BAND | DIRECTION |
|---|---|---|---|---|---|
| 100002 | Value Eggs 2 | Eggs | Band C | Band B | up |
| 100025 | Select Pizza 25 | Pizza | Band B | Band C | down |
| 100026 | Fresh Ready Meals 26 | Ready Meals | Band B | Band A | up |
| 100028 | Essential Milk 28 | Milk | Band B | Band C | down |
| 100029 | Bundle Eggs 29 | Eggs | Band C | Band B | up |
| 100039 | Bundle Basics 39 | Basics | Band A | Band B | down |
| 100046 | Fresh Water 46 | Water | Band C | Band B | up |
| 100048 | Essential Tea 48 | Tea | Band C | Band B | up |
| 100054 | Daily Ice Cream 54 | Ice Cream | Band B | Band C | down |
| 100055 | Select Milk 55 | Milk | Band B | Band C | down |
| 100060 | Classic Fruit 60 | Fruit | Band B | Band A | up |
| 100062 | Value Batteries 62 | Batteries | Band B | Band A | up |
| 100070 | Classic Fish 70 | Fish | Band C | Band A | up |
| 100073 | Premium Water 73 | Water | Band C | Band B | up |
| 100074 | Daily Coffee 74 | Coffee | Band B | Band C | down |
| 100075 | Select Tea 75 | Tea | Band B | Band C | down |
| 100082 | Value Milk 82 | Milk | Band C | Band B | up |
| 100090 | Classic Cables 90 | Cables | Band B | Band A | up |
| 100095 | Select Beef 95 | Beef | Band A | Band B | down |
| 100105 | Select Hair Care 105 | Hair Care | Band B | Band C | down |
| 100106 | Fresh Multivitamins 106 | Multivitamins | Band A | Band B | down |
| 100109 | Bundle Ice Cream 109 | Ice Cream | Band C | Band B | up |
| 100113 | Premium Bread 113 | Bread | Band C | Band B | up |
| 100116 | Fresh Vegetables 116 | Vegetables | Band A | Band B | down |
| 100119 | Bundle Paper Goods 119 | Paper Goods | Band A | Band B | down |
| 100125 | Select Fish 125 | Fish | Band A | Band B | down |
| 100135 | Select Ready Meals 135 | Ready Meals | Band B | Band C | down |
| 100145 | Select Cables 145 | Cables | Band B | Band C | down |
| 100155 | Select Water 155 | Water | Band B | Band C | down |
| 100164 | Daily Milk 164 | Milk | Band B | Band C | down |
| 100175 | Select Basics 175 | Basics | Band B | Band C | down |
| 100176 | Fresh Socks 176 | Basics | Band B | Band C | down |
| 100182 | Value Water 182 | Water | Band C | Band B | up |
| 100185 | Select Oral Care 185 | Oral Care | Band B | Band C | down |
| 100191 | Family Milk 191 | Milk | Band C | Band B | up |
| 100194 | Daily Bread 194 | Bread | Band B | Band C | down |
| 100200 | Classic Paper Goods 200 | Paper Goods | Band A | Band B | down |

Desktop row count: ______ · Same items: Y / N

## 5. Page 1 — Selected Dimension vs Performance Band (2026 Q4)

Desktop: **By Dimension** view, click each Dimension tile; compare the Table Grid (Count: A–D/TOTAL; % mode: `_PCT` columns; **Sales Mix %** column = `SALES_MIX_A_PCT`). The clustered column must show the same A–D counts. The **Total** row is page-level, so it is not the sum of the rows when an item appears in more than one row (e.g. sold in both location types).

### Dimension = Department

| DEPARTMENT | A | B | C | D | TOTAL | A_PCT | B_PCT | C_PCT | D_PCT | SALES_MIX_A_PCT | DESKTOP | MATCH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Beverages | 8 | 11 | 6 | 0 | 25 | 32.0% | 44.0% | 24.0% | 0.0% | 58.9% |  |  |
| Fresh | 18 | 7 | 0 | 0 | 25 | 72.0% | 28.0% | 0.0% | 0.0% | 90.4% |  |  |
| Frozen | 8 | 4 | 7 | 0 | 19 | 42.1% | 21.1% | 36.8% | 0.0% | 75.4% |  |  |
| General Merchandise | 29 | 9 | 4 | 0 | 42 | 69.0% | 21.4% | 9.5% | 0.0% | 90.0% |  |  |
| Grocery | 7 | 22 | 21 | 0 | 50 | 14.0% | 44.0% | 42.0% | 0.0% | 30.8% |  |  |
| Health & Wellness | 14 | 2 | 3 | 0 | 19 | 73.7% | 10.5% | 15.8% | 0.0% | 93.9% |  |  |
| Total | 84 | 55 | 41 | 0 | 180 | 46.7% | 30.6% | 22.8% | 0.0% | 80.0% |  |  |

### Dimension = Colour

| COLOUR | A | B | C | D | TOTAL | A_PCT | B_PCT | C_PCT | D_PCT | SALES_MIX_A_PCT | DESKTOP | MATCH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Black | 18 | 8 | 5 | 0 | 31 | 58.1% | 25.8% | 16.1% | 0.0% | 86.6% |  |  |
| Blue | 14 | 9 | 7 | 0 | 30 | 46.7% | 30.0% | 23.3% | 0.0% | 78.7% |  |  |
| Green | 24 | 12 | 3 | 0 | 39 | 61.5% | 30.8% | 7.7% | 0.0% | 88.2% |  |  |
| Grey | 0 | 0 | 1 | 0 | 1 | 0.0% | 0.0% | 100.0% | 0.0% | 0.0% |  |  |
| Natural | 12 | 11 | 6 | 0 | 29 | 41.4% | 37.9% | 20.7% | 0.0% | 74.7% |  |  |
| Red | 1 | 4 | 14 | 0 | 19 | 5.3% | 21.1% | 73.7% | 0.0% | 14.0% |  |  |
| White | 15 | 11 | 5 | 0 | 31 | 48.4% | 35.5% | 16.1% | 0.0% | 74.3% |  |  |
| Total | 84 | 55 | 41 | 0 | 180 | 46.7% | 30.6% | 22.8% | 0.0% | 80.0% |  |  |

### Dimension = Location Type

| LOCATION_TYPE | A | B | C | D | TOTAL | A_PCT | B_PCT | C_PCT | D_PCT | SALES_MIX_A_PCT | DESKTOP | MATCH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BUSINESS | 84 | 55 | 41 | 0 | 180 | 46.7% | 30.6% | 22.8% | 0.0% | 81.7% |  |  |
| WAREHOUSE | 83 | 55 | 41 | 0 | 179 | 46.4% | 30.7% | 22.9% | 0.0% | 79.0% |  |  |
| Total | 84 | 55 | 41 | 0 | 180 | 46.7% | 30.6% | 22.8% | 0.0% | 80.0% |  |  |

## 6. Page 1 — Drill path (Department → Class)

Desktop: **Drill path** view → drill down on **General Merchandise** (largest department in 2026 Q4). Bands stay page-level, so these counts must match the Class bars after drilling.

| CLASS (in General Merchandise) | A | B | C | D | TOTAL | A_PCT | B_PCT | C_PCT | D_PCT | SALES_MIX_A_PCT | DESKTOP | MATCH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Apparel | 9 | 2 | 2 | 0 | 13 | 69.2% | 15.4% | 15.4% | 0.0% | 91.3% |  |  |
| Electronics Accessories | 12 | 2 | 2 | 0 | 16 | 75.0% | 12.5% | 12.5% | 0.0% | 93.6% |  |  |
| Household | 8 | 5 | 0 | 0 | 13 | 61.5% | 38.5% | 0.0% | 0.0% | 83.6% |  |  |
| Total | 29 | 9 | 4 | 0 | 42 | 69.0% | 21.4% | 9.5% | 0.0% | 90.0% |  |  |

## 7. Dynamic segmentation — bands follow the filters

Desktop: set the **District** filter to **Puget Sound** (largest district by Net Sales), then Location Type = **WAREHOUSE**. Page 1 Total row A–D must match.

| SCOPE | A | B | C | D | ITEMS | DESKTOP | MATCH |
|---|---|---|---|---|---|---|---|
| Whole chain | 84 | 55 | 41 | 0 | 180 |  |  |
| District = Puget Sound | 35 | 25 | 26 | 0 | 86 |  |  |
| Location Type = WAREHOUSE | 85 | 53 | 41 | 0 | 179 |  |  |

Items whose band differs inside **Puget Sound** vs the chain (21 total, first 15 shown) — proof that *a chain Band A item can be Band C in one district*:

| ITEM_ID | ITEM | CHAIN_BAND | DISTRICT_BAND |
|---|---|---|---|
| 100001 | Family Milk 1 | Band B | Band C |
| 100002 | Value Eggs 2 | Band B | Band C |
| 100004 | Daily Bread 4 | Band B | Band C |
| 100012 | Value Basics 12 | Band A | Band B |
| 100015 | Select Chicken 15 | Band B | Band C |
| 100018 | Essential Soda 18 | Band A | Band B |
| 100025 | Select Pizza 25 | Band C | Band B |
| 100026 | Fresh Ready Meals 26 | Band A | Band B |
| 100056 | Fresh Eggs 56 | Band C | Band B |
| 100059 | Bundle Pastry 59 | Band B | Band C |
| 100062 | Value Batteries 62 | Band A | Band B |
| 100072 | Value Soda 72 | Band C | Band B |
| 100073 | Premium Water 73 | Band B | Band C |
| 100079 | Bundle Pizza 79 | Band B | Band C |
| 100082 | Value Milk 82 | Band B | Band C |

## 8. Drill through — record count reference

Desktop: Page 1, By Dimension = Department → right-click the **Band A** bar of **General Merchandise** → Drill through → Item Sales Detail → read **Records**.

| SCOPE | LINES | DESKTOP | MATCH |
|---|---|---|---|
| Band A items (ranked page-level) × General Merchandise | 9,860 |  |  |
| Band A items (re-ranked inside General Merchandise only) | 7,593 |  |  |

Records should equal one of these. The first applies if the detail page keeps page-level bands; the second if the drilled Department filter re-ranks items (it acts like a slicer on that page).

## 9. Behaviour checks (manual — not scriptable)

| # | Check | Pass |
|---|---|---|
| 1 | Dimension tiles (Total, Department, Class, Subclass, Size, Colour, Region, District, Location Type) regroup clustered column, Table Grid and stacked bar; titles follow | |
| 2 | Count / % toggle switches values and titles; Sales Mix % column unchanged | |
| 3 | Stacked bar: every bar's segments add to 100%; tooltip shows Discount Penetration | |
| 4 | Drill path: Department → Class → Subclass → Item and back up; Dimension tiles hidden | |
| 5 | By Dimension restores the Dimension chart and tiles | |
| 6 | Reset filters (from either view) restores defaults **and** the By Dimension layout | |
| 7 | Next (Page 1) / Back (Page 2) navigate; drill-through Back returns to the source page | |
| 8 | Drill-through header shows the passed filters; Records card = table rows | |
| 9 | Save → close → reopen keeps defaults | |

## 10. Screenshots (only these)

Save under `evidence/screenshots/report2/` and link them here.

| File | What it shows |
|---|---|
| `01_page1_department_count.png` | Page 1, 2026 Q4, Department, Count (compare with §5) |
| `02_page1_colour_percent.png` | Page 1, Colour, % mode |
| `03_page1_drill_class.png` | Drill path drilled into General Merchandise (compare with §6) |
| `04_page1_district_filter.png` | District = Puget Sound (compare with §7) |
| `05_page2_quarterly.png` | Page 2 chart + Last 4 + Selected Quarter + Moved (compare with §2–§4) |
| `06_drillthrough_detail.png` | Item Sales Detail with filter summary and Records (compare with §8) |

## Approval

| | |
|---|---|
| Reviewed by | |
| Date | |
| Desktop refreshed before review | Y / N |
| Mismatches found (section and reason) | |
| **Result** | APPROVED / CHANGES NEEDED |
