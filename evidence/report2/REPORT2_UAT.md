# Report 2 — Validation, Reconciliation and UAT

| | |
|---|---|
| Report | Item & Location Distribution (`report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip`) |
| Data | Snowflake `MEDALLION_HIST_DB.GOLD` (import model refreshed before testing) |
| Quarter under test | **2026 Q4** · Region test: **Northwest** · Department test: **General Merchandise** |
| Snowflake values generated | 2026-12-07 11:57 UTC by `evidence/report2_validation.py` |
| Tester / date | |
| Overall result | ☐ Pass ☐ Pass with notes ☐ Fail |

## 1. Result at a glance

| Area | Evidence | Snowflake self-checks | Power BI matches SQL |
|---|---|:---:|:---:|
| Data reconciliation | S01–S05 ↔ D01–D05 | PASS | ☐ |
| Performance band engine | S06–S15 ↔ D06–D15 | PASS | ☐ |
| Quarter migration | S16–S18 ↔ D16–D18 | PASS | ☐ |
| UAT scenarios (§6) | screenshots U01–U14 | – | ☐ |
| Interaction and design (§7) | report settings + screenshots | – | ☐ |

Snowflake self-checks (decided by SQL alone, before Power BI is opened):

| Check | Result |
|---|:---:|
| Net Sales = Gross Sales − Discount on every line | PASS |
| No duplicate sales lines | PASS |
| No orphan rows, duplicate keys or blank hierarchy names | PASS |
| Every sale sits on its own calendar date | PASS |
| Year totals add up to the all-period Net Sales | PASS |
| Band rule holds at the 80% / 95% cut-offs | PASS |
| A + B + C + D = items in each of the last 4 quarters | PASS |
| Band A carries about 80% of Net Sales in 2026 Q4 (80.0%) | PASS |
| Bands re-rank inside Region Northwest (46 items change band) | PASS |
| Items moved band in the 2026 Q4 window (37) | PASS |

## 2. How the report was checked

Every number is produced twice, by two engines that share no code, and must be identical:

| Route | File | What it proves |
|---|---|---|
| SQL on Snowflake | `evidence/report2/validate_report2.sql` (checks **S01–S18**) | What the numbers *should* be, straight from GOLD. The ABC rule is re-implemented in SQL. |
| DAX on the model | `evidence/report2/validate_report2.dax` (queries **D01–D18**) | What the report *does* show: each query calls the report's own measures (`Cell A`, `Items By Band`, `Detail Rows`, `Band Moved` …). |
| UAT in Power BI Desktop | §6 and §7 below | The visuals, slicers, buttons, drill and drill-through behave as the brief asks. |

**Rule.** A check passes when the Power BI (DAX) value equals the Snowflake value (money to the cent, percentages to 0.1). Write the DAX value in the *Power BI* column, or `=` when it is identical, and tick *Match*.

**Running the DAX.** Power BI Desktop → *DAX query view* → New query → paste `validate_report2.dax` → Run. Each `EVALUATE` opens one result tab (D01 … D18). The file sets the Year/Quarter slicer context to 2026 Q4, Mode = Count, all other slicers = All, exactly like the report defaults. Screenshot each tab to `evidence/screenshots/report2/dax/Dnn.png`.

**Band rule under test** (`Band Engine`): per quarter, items (by `ITEM_ID`, so SCD2 versions merge) are ranked by Net Sales. An item is **A** while the Net Sales of the items ranked above it is below 80% of the positive total, **B** below 95%, otherwise **C**; Net Sales ≤ 0 is **D**. Bands are ranked once for the page scope (all active slicers), then split by the dimension.

## 3. Data reconciliation

### 3.1 Totals, all periods (S01 ↔ D01)

| Check | Snowflake (SQL) | Expected | Power BI (DAX) | Match |
|---|---:|---:|---:|:---:|
| Sales lines | 1,508,097 |  |  |  |
| Duplicate sales lines | 0 | 0 |  |  |
| Gross sales | 41,497,322.23 |  |  |  |
| Discount | 908,716.74 |  |  |  |
| Net sales | 40,588,605.49 |  |  |  |
| Tax | 3,247,088.97 |  |  |  |
| Units | 3,637,980.33 |  |  |  |
| Discount penetration % | 23.0% |  |  |  |
| Net not gross less discount | 0 | 0 |  |  |

Discount Penetration = Net Sales on discounted lines ÷ Net Sales.

DAX: **D01** in `validate_report2.dax` · Screenshot: [D01.png](../screenshots/report2/dax/D01.png)

### 3.2 Data quality (S02 ↔ D02)

| Check | Snowflake (SQL) | Expected | Power BI (DAX) | Match |
|---|---:|---:|---:|:---:|
| Sales with no item | 0 | 0 |  |  |
| Sales with no store | 0 | 0 |  |  |
| Sales with no date | 0 | 0 |  |  |
| Duplicate item keys | 0 | 0 |  |  |
| Duplicate store keys | 0 | 0 |  |  |
| Duplicate date keys | 0 | 0 |  |  |
| Items with blank hierarchy | 0 | 0 |  |  |
| Stores with blank hierarchy | 0 | 0 |  |  |
| Item ids | 200 |  |  |  |
| Item versions | 284 |  |  |  |

DAX: **D02** in `validate_report2.dax` · Screenshot: [D02.png](../screenshots/report2/dax/D02.png)

### 3.3 Sales period (S03 ↔ D03)

| Check | Snowflake (SQL) | Expected | Power BI (DAX) | Match |
|---|---:|---:|---:|:---:|
| First sale | 2023-01-01 |  |  |  |
| Last sale | 2026-11-24 |  |  |  |
| Days with sales | 1,424 |  |  |  |
| Quarters with sales | 16 |  |  |  |
| Sales on wrong date | 0 | 0 |  |  |
| Slicer quarters | 16 |  |  |  |

`Slicer quarters` = rows in the `Slicer Period` table (calendar quarters up to 2026 Q4).

DAX: **D03** in `validate_report2.dax` · Screenshot: [D03.png](../screenshots/report2/dax/D03.png)

### 3.4 Net Sales by quarter (S04 ↔ D04)

| Quarter | Lines | Items | Days | Units | Net sales | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023 Q1 | 81,581 | 180 | 90 | 191,311.24 | 2,119,413.10 |  |  |
| 2023 Q2 | 87,622 | 180 | 91 | 204,543 | 2,224,256.63 |  |  |
| 2023 Q3 | 91,454 | 180 | 92 | 221,007.26 | 2,396,252.31 |  |  |
| 2023 Q4 | 99,759 | 180 | 92 | 246,245.12 | 2,728,484.39 |  |  |
| 2024 Q1 | 84,874 | 180 | 91 | 198,299.30 | 2,200,588.36 |  |  |
| 2024 Q2 | 93,199 | 190 | 91 | 219,341.11 | 2,450,018.04 |  |  |
| 2024 Q3 | 96,964 | 190 | 92 | 236,030.52 | 2,618,321.49 |  |  |
| 2024 Q4 | 106,294 | 190 | 92 | 263,787.75 | 3,023,688.60 |  |  |
| 2025 Q1 | 87,411 | 180 | 90 | 205,155.59 | 2,326,549.90 |  |  |
| 2025 Q2 | 96,447 | 180 | 91 | 227,183.24 | 2,488,648.80 |  |  |
| 2025 Q3 | 100,125 | 180 | 92 | 245,051.50 | 2,712,200.63 |  |  |
| 2025 Q4 | 109,136 | 180 | 92 | 271,810.00 | 3,089,577.74 |  |  |
| 2026 Q1 | 95,981 | 180 | 90 | 225,821.46 | 2,635,828.92 |  |  |
| 2026 Q2 | 105,103 | 180 | 91 | 251,495.86 | 2,800,051 |  |  |
| 2026 Q3 | 108,626 | 180 | 92 | 270,355.83 | 3,000,781.58 |  |  |
| 2026 Q4 | 63,521 | 180 | 55 | 160,541.56 | 1,773,944 |  |  |

DAX: **D04** in `validate_report2.dax` · Screenshot: [D04.png](../screenshots/report2/dax/D04.png)

### 3.5 Net Sales by year (S05 ↔ D05)

| Year | Lines | Items | Days | Units | Net sales | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023 | 360,416 | 180 | 365 | 863,106.61 | 9,468,406.43 |  |  |
| 2024 | 381,331 | 190 | 366 | 917,458.67 | 10,292,616.49 |  |  |
| 2025 | 393,119 | 180 | 365 | 949,200.33 | 10,616,977.07 |  |  |
| 2026 | 373,231 | 190 | 328 | 908,214.71 | 10,210,605.50 |  |  |

Grand total of the years = **40,588,605.49** = S01 Net Sales.

DAX: **D05** in `validate_report2.dax` · Screenshot: [D05.png](../screenshots/report2/dax/D05.png)

## 4. Performance band reconciliation — 2026 Q4

### 4.1 The rule at the cut-offs (S15 ↔ D15)

*Start share* = Net Sales of the items ranked above, as a share of the positive total. Shown for items near the 80% and 95% cut-offs. Band code 1 = A, 2 = B, 3 = C, 4 = D: the code must change exactly where Start share reaches 80 and 95.

| Item id | Net sales | Start share | Band | Power BI | Match |
|---|---:|---:|---:|---:|---:|
| 100026 | 7,153.07 | 79.20% | 1 |  |  |
| 100018 | 7,077.79 | 79.61% | 1 |  |  |
| 100106 | 7,062.77 | 80.01% | 2 |  |  |
| 100100 | 6,828.06 | 80.40% | 2 |  |  |
| 100096 | 6,798.73 | 80.79% | 2 |  |  |
| 100109 | 3,414.83 | 94.13% | 2 |  |  |
| 100193 | 3,392.21 | 94.32% | 2 |  |  |
| 100004 | 3,371.25 | 94.51% | 2 |  |  |
| 100168 | 3,327.53 | 94.70% | 2 |  |  |
| 100079 | 3,292.71 | 94.89% | 2 |  |  |
| 100072 | 3,279.93 | 95.07% | 3 |  |  |
| 100074 | 3,231.04 | 95.26% | 3 |  |  |
| 100155 | 3,194.53 | 95.44% | 3 |  |  |
| 100020 | 3,188.25 | 95.62% | 3 |  |  |
| 100164 | 3,025.72 | 95.80% | 3 |  |  |
| 100025 | 2,922.96 | 95.97% | 3 |  |  |

DAX: **D15** in `validate_report2.dax` · Screenshot: [D15.png](../screenshots/report2/dax/D15.png)

### 4.2 Last 4 quarters — Page 2 stacked column and table (S06 ↔ D06)

| Quarter | A | B | C | D | Items | A sales % | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026 Q1 | 85 | 58 | 37 | 0 | 180 | 80.3% |  |  |
| 2026 Q2 | 87 | 56 | 37 | 0 | 180 | 80.2% |  |  |
| 2026 Q3 | 87 | 54 | 39 | 0 | 180 | 80.1% |  |  |
| 2026 Q4 | 84 | 55 | 41 | 0 | 180 | 80.0% |  |  |

DAX: **D06** in `validate_report2.dax` · Screenshot: [D06.png](../screenshots/report2/dax/D06.png)

### 4.3 Selected Quarter table and drill-through records (S07 ↔ D07)

| Band | Items | Items % | Net sales | Mix % | Discount penetration % | Detail records | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Band A | 84 | 46.7% | 1,419,275.48 | 80.0% | 32.2% | 31,750 |  |  |
| Band B | 55 | 30.6% | 267,288.02 | 15.1% | 32.6% | 20,731 |  |  |
| Band C | 41 | 22.8% | 87,380.50 | 4.9% | 31.7% | 11,040 |  |  |
| Total | 180 | 100.0% | 1,773,944 | 100.0% | 32.2% | 63,521 |  |  |

`Detail records` = rows the Item Sales Detail page lists when you drill through on that band with Dimension = Total (measure `Detail Rows`, also the *Records* card).

DAX: **D07** in `validate_report2.dax` · Screenshot: [D07.png](../screenshots/report2/dax/D07.png)

### 4.4 Page 1 — Dimension = Department (S08 ↔ D08, % mode D08b)

| Department | A | B | C | D | Total | Sales mix A % | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Beverages | 8 | 11 | 6 | 0 | 25 | 58.9% |  |  |
| Fresh | 18 | 7 | 0 | 0 | 25 | 90.4% |  |  |
| Frozen | 8 | 4 | 7 | 0 | 19 | 75.4% |  |  |
| General Merchandise | 29 | 9 | 4 | 0 | 42 | 90.0% |  |  |
| Grocery | 7 | 22 | 21 | 0 | 50 | 30.8% |  |  |
| Health & Wellness | 14 | 2 | 3 | 0 | 19 | 93.9% |  |  |
| Total | 84 | 55 | 41 | 0 | 180 | 80.0% |  |  |

The **Total** row is ranked on the page, not summed: an item counts once even if it appears in several rows. In % mode (D08b) each cell = count ÷ the row Total:

| Department | A % | B % | C % | D % | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|
| Beverages | 32.0% | 44.0% | 24.0% | 0.0% |  |  |
| Fresh | 72.0% | 28.0% | 0.0% | 0.0% |  |  |
| Frozen | 42.1% | 21.1% | 36.8% | 0.0% |  |  |
| General Merchandise | 69.0% | 21.4% | 9.5% | 0.0% |  |  |
| Grocery | 14.0% | 44.0% | 42.0% | 0.0% |  |  |
| Health & Wellness | 73.7% | 10.5% | 15.8% | 0.0% |  |  |
| Total | 46.7% | 30.6% | 22.8% | 0.0% |  |  |

DAX: **D08** in `validate_report2.dax` · Screenshot: [D08.png](../screenshots/report2/dax/D08.png)

% mode screenshot: [D08b.png](../screenshots/report2/dax/D08b.png)

### 4.5 Page 1 — Dimension = Colour (S09 ↔ D09)

| Colour | A | B | C | D | Total | Sales mix A % | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Black | 18 | 8 | 5 | 0 | 31 | 86.6% |  |  |
| Blue | 14 | 9 | 7 | 0 | 30 | 78.7% |  |  |
| Green | 24 | 12 | 3 | 0 | 39 | 88.2% |  |  |
| Grey | 0 | 0 | 1 | 0 | 1 | 0.0% |  |  |
| Natural | 12 | 11 | 6 | 0 | 29 | 74.7% |  |  |
| Red | 1 | 4 | 14 | 0 | 19 | 14.0% |  |  |
| White | 15 | 11 | 5 | 0 | 31 | 74.3% |  |  |
| Total | 84 | 55 | 41 | 0 | 180 | 80.0% |  |  |

DAX: **D09** in `validate_report2.dax` · Screenshot: [D09.png](../screenshots/report2/dax/D09.png)

### 4.6 Page 1 — Dimension = Location Type (S10 ↔ D10)

| Location type | A | B | C | D | Total | Sales mix A % | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| BUSINESS | 84 | 55 | 41 | 0 | 180 | 81.7% |  |  |
| WAREHOUSE | 83 | 55 | 41 | 0 | 179 | 79.0% |  |  |
| Total | 84 | 55 | 41 | 0 | 180 | 80.0% |  |  |

DAX: **D10** in `validate_report2.dax` · Screenshot: [D10.png](../screenshots/report2/dax/D10.png)

### 4.7 Drill path — Department → Class inside General Merchandise (S11 ↔ D11, S12 ↔ D12)

Expanded inside the drill chart (bands ranked on the whole page):

| Class | A | B | C | D | Total | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|
| Apparel | 9 | 2 | 2 | 0 | 13 |  |  |
| Electronics Accessories | 12 | 2 | 2 | 0 | 16 |  |  |
| Household | 8 | 5 | 0 | 0 | 13 |  |  |
| Total | 29 | 9 | 4 | 0 | 42 |  |  |

DAX: **D11** in `validate_report2.dax` · Screenshot: [D11.png](../screenshots/report2/dax/D11.png)

With the Department slicer = General Merchandise (bands re-ranked inside the department):

| Class | A | B | C | D | Total | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|
| Apparel | 8 | 1 | 4 | 0 | 13 |  |  |
| Electronics Accessories | 9 | 5 | 2 | 0 | 16 |  |  |
| Household | 6 | 5 | 2 | 0 | 13 |  |  |
| Total | 23 | 11 | 8 | 0 | 42 |  |  |

DAX: **D12** in `validate_report2.dax` · Screenshot: [D12.png](../screenshots/report2/dax/D12.png)

Record which one the drilled chart shows (screenshot U05): ☐ page-ranked (S11) ☐ re-ranked (S12). Both are valid; the guide documents page-level ranking.

### 4.8 Dynamic segmentation — bands follow the slicers (S13 ↔ D13, S14 ↔ D14)

| Scope | A | B | C | D | Items | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 Whole chain | 84 | 55 | 41 | 0 | 180 |  |  |
| 2 Region = Northwest | 46 | 36 | 35 | 0 | 117 |  |  |
| 3 Location Type = WAREHOUSE | 85 | 53 | 41 | 0 | 179 |  |  |
| 4 Department = General Merchandise | 23 | 11 | 8 | 0 | 42 |  |  |

Items whose band differs inside Region **Northwest** compared with the whole chain (46 items; 1 = A … 4 = D). This is the brief's *a chain Band A item can be Band C in one region*:

| Item id | Chain band | Region band | Power BI | Match |
|---|---:|---:|---:|---:|
| 100001 | 2 | 3 |  |  |
| 100002 | 2 | 3 |  |  |
| 100004 | 2 | 3 |  |  |
| 100008 | 2 | 3 |  |  |
| 100009 | 1 | 2 |  |  |
| 100010 | 1 | 2 |  |  |
| 100011 | 2 | 3 |  |  |
| 100012 | 1 | 2 |  |  |
| 100013 | 1 | 2 |  |  |
| 100014 | 1 | 2 |  |  |
| 100015 | 2 | 3 |  |  |
| 100016 | 1 | 2 |  |  |
| 100018 | 1 | 2 |  |  |
| 100019 | 2 | 3 |  |  |
| 100030 | 2 | 1 |  |  |
| 100032 | 2 | 1 |  |  |
| 100043 | 2 | 1 |  |  |
| 100050 | 3 | 2 |  |  |
| 100051 | 2 | 1 |  |  |
| 100052 | 3 | 2 |  |  |
| 100054 | 3 | 2 |  |  |
| 100056 | 3 | 2 |  |  |
| 100058 | 2 | 1 |  |  |
| 100059 | 2 | 1 |  |  |
| 100061 | 2 | 1 |  |  |
| 100072 | 3 | 2 |  |  |
| 100075 | 3 | 2 |  |  |
| 100085 | 2 | 1 |  |  |
| 100092 | 2 | 1 |  |  |
| 100099 | 2 | 3 |  |  |
| 100102 | 1 | 2 |  |  |
| 100108 | 1 | 2 |  |  |
| 100109 | 2 | 3 |  |  |
| 100111 | 1 | 2 |  |  |
| 100113 | 2 | 3 |  |  |
| 100118 | 1 | 2 |  |  |
| 100120 | 1 | 2 |  |  |
| 100121 | 1 | 2 |  |  |
| 100122 | 1 | 3 |  |  |
| 100123 | 1 | 2 |  |  |
| 100124 | 1 | 3 |  |  |
| 100125 | 2 | 3 |  |  |
| 100126 | 1 | 3 |  |  |
| 100128 | 2 | 3 |  |  |
| 100129 | 1 | 3 |  |  |
| 100130 | 2 | 3 |  |  |

D14 must return the same 46 rows (scroll the result; two screenshots are fine).

DAX: **D13** in `validate_report2.dax` · Screenshot: [D13.png](../screenshots/report2/dax/D13.png)

D14 screenshot: [D14.png](../screenshots/report2/dax/D14.png)

## 5. Quarter migration — Page 2 *Items that moved band*

### 5.1 Moved items per 4-quarter window (S16 ↔ D16)

| Window | In both | Moved | Moved up | Moved down | Power BI | Match |
|---|---:|---:|---:|---:|---:|---:|
| 2025 Q1 -> 2025 Q4 | 180 | 32 | 15 | 17 |  |  |
| 2025 Q2 -> 2026 Q1 | 180 | 34 | 14 | 20 |  |  |
| 2025 Q3 -> 2026 Q2 | 180 | 35 | 18 | 17 |  |  |
| 2025 Q4 -> 2026 Q3 | 170 | 46 | 22 | 24 |  |  |
| 2026 Q1 -> 2026 Q4 | 170 | 37 | 15 | 22 |  |  |

DAX: **D16** in `validate_report2.dax` · Screenshot: [D16.png](../screenshots/report2/dax/D16.png)

### 5.2 Items that moved in the 2026 Q4 window (S17 ↔ D17)

| Item id | From band | To band | Direction | Power BI | Match |
|---|---:|---:|---:|---:|---:|
| 100002 | Band C | Band B | up |  |  |
| 100025 | Band B | Band C | down |  |  |
| 100026 | Band B | Band A | up |  |  |
| 100028 | Band B | Band C | down |  |  |
| 100029 | Band C | Band B | up |  |  |
| 100039 | Band A | Band B | down |  |  |
| 100046 | Band C | Band B | up |  |  |
| 100048 | Band C | Band B | up |  |  |
| 100054 | Band B | Band C | down |  |  |
| 100055 | Band B | Band C | down |  |  |
| 100060 | Band B | Band A | up |  |  |
| 100062 | Band B | Band A | up |  |  |
| 100070 | Band C | Band A | up |  |  |
| 100073 | Band C | Band B | up |  |  |
| 100074 | Band B | Band C | down |  |  |
| 100075 | Band B | Band C | down |  |  |
| 100082 | Band C | Band B | up |  |  |
| 100090 | Band B | Band A | up |  |  |
| 100095 | Band A | Band B | down |  |  |
| 100105 | Band B | Band C | down |  |  |
| 100106 | Band A | Band B | down |  |  |
| 100109 | Band C | Band B | up |  |  |
| 100113 | Band C | Band B | up |  |  |
| 100116 | Band A | Band B | down |  |  |
| 100119 | Band A | Band B | down |  |  |
| 100125 | Band A | Band B | down |  |  |
| 100135 | Band B | Band C | down |  |  |
| 100145 | Band B | Band C | down |  |  |
| 100155 | Band B | Band C | down |  |  |
| 100164 | Band B | Band C | down |  |  |
| 100175 | Band B | Band C | down |  |  |
| 100176 | Band B | Band C | down |  |  |
| 100182 | Band C | Band B | up |  |  |
| 100185 | Band B | Band C | down |  |  |
| 100191 | Band C | Band B | up |  |  |
| 100194 | Band B | Band C | down |  |  |
| 100200 | Band A | Band B | down |  |  |

37 rows; no row may have From = To.

DAX: **D17** in `validate_report2.dax` · Screenshot: [D17.png](../screenshots/report2/dax/D17.png)

### 5.3 History needed (S18 ↔ D18)

| Check | Snowflake (SQL) | Power BI (DAX) | Match |
|---|---:|---:|:---:|
| First data quarter | 2023 Q1 |  |  |
| Earliest moved quarter | 2023 Q4 |  |  |

D18 must show the normal title for 2026 Q4 and the *not available … pick 2023 Q4 or later* title for 2023 Q3.

DAX: **D18** in `validate_report2.dax` · Screenshot: [D18.png](../screenshots/report2/dax/D18.png)

## 6. UAT script

Start every scenario from **Reset filters** (Year 2026, Quarter Q4, Mode Count, Dimension Department, By Dimension view). Screenshots go to `evidence/screenshots/report2/uat/Unn.png`.

| # | Scenario | Steps | Expected | Actual | Result |
|---|---|---|---|---|:---:|
| U01 | Default view | Open the report on Page 1. | Year 2026, Quarter Q4, Count, Department; grid Total row = A 84 / B 55 / C 41 / D 0 = 180 items (§4.4) | | ☐ |
| U02 | Selected dimension | Click each Dimension tile: Total, Department, Class, Subclass, Size, Colour, Region, District, Location Type. | Clustered column, Table grid and stacked bar regroup; titles name the dimension; Department / Colour / Location Type match §4.4–4.6 | | ☐ |
| U03 | Count / % toggle | Switch Mode to %, then back to Count. | Cells become shares of the row Total (§4.4 % table); titles say %; Sales Mix % column unchanged | | ☐ |
| U04 | Sales mix and discount | Dimension = Total; hover the Band A segment of the stacked bar. | Segments of each bar add to 100%; tooltip shows Items, Net Sales, Discount Penetration (Band A 32.2%) | | ☐ |
| U05 | Drill path | Click *Drill path*; drill down on General Merchandise; continue to Subclass and Item; drill up to Department. | Class bars for General Merchandise match §4.7; title shows the level; Dimension tiles hidden; drill up returns to Department | | ☐ |
| U06 | Back to By Dimension | Click *By Dimension*. | Dimension chart and tiles return; drill chart hidden | | ☐ |
| U07 | Bands follow slicers | Set Region = Northwest. | Total row = 46 / 36 / 35 / 0 = 117 items (§4.8) | | ☐ |
| U08 | Reset filters | From Drill path with slicers changed, click *Reset filters*. | All slicers back to defaults and the By Dimension layout restored (tiles visible) | | ☐ |
| U09 | Next / Back | Page 1 *Next* → Page 2; Page 2 *Back* → Page 1. | Navigates; Year/Quarter/Region/Location Type/Department stay in sync | | ☐ |
| U10 | Quarterly distribution | Page 2, 2026 Q4. | Last 4 table = §4.2; Selected Quarter = §4.3 (Band A 84 items, 80.0% of Net Sales); Moved table 37 rows (§5.2) | | ☐ |
| U11 | Moved needs history | Page 2, select 2023 Q3. | Moved table empty; title says not available, pick 2023 Q4 or later | | ☐ |
| U12 | Drill through | Page 1, Dimension = Total; right-click the Band B column → Drill through → Item Sales Detail. | Header lists the passed filters (Band B, 2026 Q4); Records = 20,731 (§4.3) | | ☐ |
| U13 | Drill-through Back | Click *Back* on the detail page. | Returns to Page 1 with its filters unchanged | | ☐ |
| U14 | Save and reopen | Reset, save, close, reopen. | Opens on Page 1 in the default state of U01 | | ☐ |

## 7. Interaction and design tests

Settings read from the PBIR report files; confirm each one in Desktop.

| # | Test | Configured | Result |
|---|---|---|:---:|
| I01 | Visual interactions | Page 1: 41 of 50 visual pairs set to *None*; Page 2: 22 of 50; detail page: 21 of 23. Clicking a bar must not filter the other visuals unless intended | ☐ |
| I02 | Slicer selection | Region, Location Type, Department, Subclass, Quarter: single select, dropdown. Year: confirm single select | ☐ |
| I03 | Slicer sync | Year, Quarter, Region, Location Type, Department, Mode synced Page 1 ↔ Page 2 | ☐ |
| I04 | Dimension slicer | 9 options, including **Total**; hidden in the Drill path view | ☐ |
| I05 | Drill chart | Separate clustered column on the `Product` hierarchy (Department → Class → Subclass → Item); Persist hierarchy level Off | ☐ |
| I06 | Bookmarks | Reset – Page 1 (Data + Display), Reset – Page 2, View - Dimension, View - Hierarchy (Display only) | ☐ |
| I07 | Drill-through fields | 12: Band, Item ID, Department, Class, Subclass, Size, Colour, Region, District, Store, Location Type, Year Quarter | ☐ |
| I08 | Detail page | Hidden in view mode; Back button; Filter Summary card; Records card = `Detail Rows` | ☐ |
| I09 | Disconnected period slicers | `Slicer Period` has no relationship; measures read it through `Sel Q Idx`, so plain column sums are not filtered by Year/Quarter | ☐ |
| I10 | Housekeeping | Hidden matrix (pivot table) visuals remain on Page 2 and the detail page; delete them if unused | ☐ |

## 8. Expected behaviours (not defects)

- The grid **Total** row is not the sum of the rows when one item sits in several rows (two location types, several colours).
- Bands re-rank when a slicer narrows the page (§4.8). This is required by the brief.
- The Moved table needs four quarters of history: empty before 2023 Q4.
- The drill chart title uses `ISINSCOPE`; if Desktop does not refresh it, the guide's static-title fallback applies.
- `Detail records` counts sales lines, not items.

## 9. Evidence index

| Folder | Files |
|---|---|
| `evidence/screenshots/report2/dax/` | D01 … D18 and D08b: one DAX query view result tab each |
| `evidence/screenshots/report2/uat/` | U01 … U14: the UAT scenarios above |
| `evidence/report2/` | `validate_report2.sql`, `validate_report2.dax`, this file |

## 10. Sign-off

| | |
|---|---|
| Mismatches (check id, SQL, DAX, cause) | |
| Fixes applied | |
| Reviewed by | |
| Date | |
| **Result** | ☐ Approved ☐ Changes needed |
