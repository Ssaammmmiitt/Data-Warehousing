# Report 2 - Validation Results

## About this report

- **What it is:** Item & Location Distribution - ABC performance bands by dimension, quarter, and drill path.
- **Data:** Snowflake `MEDALLION_HIST_DB.GOLD`, selected quarter **2026 Q4**.
- **How validated:** Same checks run twice - SQL on GOLD and DAX on the Power BI model. Values must match.
- **Band rule:** Rank items by Net Sales; A until ~80% of sales, B until ~95%, else C; Net ≤ 0 → D.
- **Result:** **PASS** - every DAX result matches SQL.

Files: `validate_report2.sql` · `validate_report2.dax` · `report2_validation.py` · `Screenshots/`.

---

## 1. Data reconciliation

*Logic:* Sum fact lines and amounts in SQL and DAX. Check no duplicates, no orphans, dates align, and year totals add to the all-period Net Sales.

| Check | SQL / DAX | Match |
|---|---:|:---:|
| Sales lines | 1,508,097 | PASS |
| Duplicate lines | 0 | PASS |
| Gross / Discount / Net | 41,497,322.23 / 908,716.74 / 40,588,605.49 | PASS |
| Tax / Units | 3,247,088.97 / 3,637,980.33 | PASS |
| Discount penetration | 23.0% | PASS |
| Net ≠ Gross − Discount | 0 | PASS |
| Orphans / dup keys / blank hierarchy | all 0 | PASS |
| Item IDs / versions | 200 / 284 | PASS |
| First → last sale | 2023-01-01 → 2026-11-24 | PASS |
| Days / quarters with sales | 1,424 / 16 | PASS |
| Sales on wrong date | 0 | PASS |
| Year Net Sales sum | 40,588,605.49 (= grand total) | PASS |

![D01 Totals](Screenshots/D01_totals.png)

![D02 Data quality](Screenshots/D02_data_quality.png)

![D03 Sales period](Screenshots/D03_sales_period.png)

![D04 Net by quarter](Screenshots/D04_net_by_quarter.png)

![D05 Net by year](Screenshots/D05_net_by_year.png)

---

## 2. Performance bands - 2026 Q4

*Logic:* Rebuild the ABC rule in SQL; run the report’s band measures in DAX with Year/Quarter = 2026 Q4. Compare A/B/C/D counts, mix %, and detail row counts.

### Last 4 quarters

*Logic:* Apply the band rule to each of the last four quarters. A + B + C + D must equal items; Band A sales share ≈ 80%.

| Quarter | A | B | C | D | Items | A sales % |
|---|---:|---:|---:|---:|---:|---:|
| 2026 Q1 | 85 | 58 | 37 | 0 | 180 | 80.3% |
| 2026 Q2 | 87 | 56 | 37 | 0 | 180 | 80.2% |
| 2026 Q3 | 87 | 54 | 39 | 0 | 180 | 80.1% |
| 2026 Q4 | 84 | 55 | 41 | 0 | 180 | 80.0% |

![D06 Last 4](Screenshots/D06_last4_bands.png)

### Selected quarter + drill-through records

*Logic:* Band the selected quarter once at page level. Detail records = sales lines for items in that band (drill-through *Records* card).

| Band | Items | Mix % | Disc. pen. | Detail records |
|---|---:|---:|---:|---:|
| A | 84 | 80.0% | 32.2% | 31,750 |
| B | 55 | 15.1% | 32.6% | 20,731 |
| C | 41 | 4.9% | 31.7% | 11,040 |
| **Total** | **180** | **100%** | **32.2%** | **63,521** |

![D07 Selected quarter](Screenshots/D07_selected_quarter.png)

### Dimension = Department (Count / %)

*Logic:* Keep page-level bands, then split by Department. Count mode = item counts; % mode = count ÷ row Total. Total row is page-ranked, not a sum of rows.

| Department | A | B | C | D | Total | Mix A % |
|---|---:|---:|---:|---:|---:|---:|
| Beverages | 8 | 11 | 6 | 0 | 25 | 58.9% |
| Fresh | 18 | 7 | 0 | 0 | 25 | 90.4% |
| Frozen | 8 | 4 | 7 | 0 | 19 | 75.4% |
| General Merchandise | 29 | 9 | 4 | 0 | 42 | 90.0% |
| Grocery | 7 | 22 | 21 | 0 | 50 | 30.8% |
| Health & Wellness | 14 | 2 | 3 | 0 | 19 | 93.9% |
| **Total** | **84** | **55** | **41** | **0** | **180** | **80.0%** |

![D08 Department](Screenshots/D08_department.png)

![D08b Department %](Screenshots/D08b_department_pct.png)

### Dimension = Colour

*Logic:* Same page-level bands, split by Colour instead of Department.

| Colour | A | B | C | Total | Mix A % |
|---|---:|---:|---:|---:|---:|
| Black | 18 | 8 | 5 | 31 | 86.6% |
| Blue | 14 | 9 | 7 | 30 | 78.7% |
| Green | 24 | 12 | 3 | 39 | 88.2% |
| Grey | 0 | 0 | 1 | 1 | - |
| Natural | 12 | 11 | 6 | 29 | 74.7% |
| Red | 1 | 4 | 14 | 19 | 14.0% |
| White | 15 | 11 | 5 | 31 | 74.3% |
| **Total** | **84** | **55** | **41** | **180** | **80.0%** |

![D09 Colour](Screenshots/D09_colour.png)

### Dimension = Location Type

*Logic:* Same page-level bands, split by Location Type. An item sold in both types can appear on both rows; Total still counts it once.

| Location Type | A | B | C | Total | Mix A % |
|---|---:|---:|---:|---:|---:|
| BUSINESS | 84 | 55 | 41 | 180 | 81.7% |
| WAREHOUSE | 83 | 55 | 41 | 179 | 79.0% |
| **Total** | **84** | **55** | **41** | **180** | **80.0%** |

![D10 Location Type](Screenshots/D10_location_type.png)

### Drill path - Class in General Merchandise

*Logic:* Drill chart keeps whole-page bands and shows Class under the department. Setting the Department slicer re-ranks bands inside that department only - both results are checked.

Page-ranked (drill chart):

| Class | A | B | C | Total |
|---|---:|---:|---:|---:|
| Apparel | 9 | 2 | 2 | 13 |
| Electronics Accessories | 12 | 2 | 2 | 16 |
| Household | 8 | 5 | 0 | 13 |
| **Total** | **29** | **9** | **4** | **42** |

![D11 Drill class](Screenshots/D11_drill_class.png)

Re-ranked with Department slicer = General Merchandise:

| Class | A | B | C | Total |
|---|---:|---:|---:|---:|
| Apparel | 8 | 1 | 4 | 13 |
| Electronics Accessories | 9 | 5 | 2 | 16 |
| Household | 6 | 5 | 2 | 13 |
| **Total** | **23** | **11** | **8** | **42** |

![D12 Drill re-rank](Screenshots/D12_drill_class_rerank.png)

### Dynamic segmentation

*Logic:* Re-run the band rule under each slicer (Region, Location Type, Department). Counts must change; items that switch band vs the chain prove the rule is dynamic.

| Scope | A | B | C | Items |
|---|---:|---:|---:|---:|
| Whole chain | 84 | 55 | 41 | 180 |
| Region = Northwest | 46 | 36 | 35 | 117 |
| Location Type = WAREHOUSE | 85 | 53 | 41 | 179 |
| Department = General Merchandise | 23 | 11 | 8 | 42 |

46 items change band inside Northwest vs the chain.

![D13 Dynamic scope](Screenshots/D13_dynamic_scope.png)

![D14 Region band changes](Screenshots/D14_region_band_changes.png)

### Band cut-offs (80% / 95%)

*Logic:* Sort items by Net Sales and read the running share before each item. Band must flip from A→B at 80% and B→C at 95%.

Band flips at Start share ≥ 80 (A→B) and ≥ 95 (B→C). **PASS.**

![D15 Band cut-offs](Screenshots/D15_band_cutoffs.png)

---

## 3. Quarter migration

*Logic:* Compare each item’s band in the selected quarter vs three quarters earlier. Count moves; list From/To; confirm the title when history is too short.

| Window | Moved |
|---|---:|
| 2025 Q1 → 2025 Q4 | 32 |
| 2025 Q2 → 2026 Q1 | 34 |
| 2025 Q3 → 2026 Q2 | 35 |
| 2025 Q4 → 2026 Q3 | 46 |
| 2026 Q1 → 2026 Q4 | **37** |

![D16 Moved windows](Screenshots/D16_moved_windows.png)

![D17 Moved items](Screenshots/D17_moved_items.png)

| Selection | Moved Title |
|---|---|
| 2026 Q4 | Items that moved band between 2026 Q1 and 2026 Q4 |
| 2023 Q3 | not available … pick 2023 Q4 or later |

![D18 Moved title](Screenshots/D18_moved_title.png)

---

## 4. Overview

| Area | Result |
|---|:---:|
| Data reconciliation (totals, quality, period, by quarter/year) | PASS |
| Performance bands (last 4, selected quarter, dimensions, drill, dynamic scope, cut-offs) | PASS |
| Quarter migration (moved counts, list, title) | PASS |
| SQL ↔ DAX match | PASS |

**Overall: PASS** - all checks match between Snowflake SQL and Power BI DAX for 2026 Q4.
