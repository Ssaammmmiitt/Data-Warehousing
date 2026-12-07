# Report 2 validation — proofs

**Report:** `report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip`  
**Model:** `MEDALLION_HIST_DB.GOLD` (Import)  
**Account / DB:** _________________  
**Validated by:** _________________ · **Date:** _________________  
**Desktop refreshed:** Y / N  

Instructions: [`context/report2_validation_guide.md`](../context/report2_validation_guide.md)

Mark **Pass** = Y or N. Keep proofs short (number, one line, or screenshot path).

---

## A — Data alignment

| ID | Check | Snowsight | Desktop | Pass |
|----|-------|-----------|---------|------|
| A1 | Net Sales all-period | | | |
| A2 | 2026 Q4 items with sales | | | |
| A3 | Band A sales share (2026 Q4) | | | |
| A4 | Moved items 2026 Q1→Q4 | | | |
| A5 | Drill-through smoke (optional) | | | |

Notes:

---

## B — Page 1 band integrity

| ID | Check | Proof | Pass |
|----|-------|-------|------|
| B1 | Row A+B+C+D = Total (Count) | e.g. Apparel __+__+__+__=__ | |
| B2 | Row sums to 100% (%) | | |
| B3 | Table Total vs chart | | |
| B4 | Sales Mix % = stacked Band A | | |
| B5 | Count/% toggle; Sales Mix unchanged | | |
| B6 | Dept Band A mix ≠ forced 80% | | |

Screenshot (optional): `screenshots/report2/B_page1_bands.png`

---

## C — Dimension slicer

| ID | Check | Pass |
|----|-------|------|
| C1 | Colour regroups chart + table + bar | |
| C2 | Size / Region / Location Type regroup | |
| C3 | Total = one overall category | |
| C4 | Class / Subclass flat (no nested Class under Size) | |
| C5 | Grid is **Table**, not Matrix | |

---

## D — Dynamic bands + Reset

| ID | Check | Before → After | Pass |
|----|-------|----------------|------|
| D1–D2 | District filter changes Band A count | → | |
| D3 | Location Type changes some cells | → | |
| D4 | Reset restores defaults **and** Dimension slicer visible | | |

---

## E — Drill path

| ID | Check | Pass |
|----|-------|------|
| E1 | Drill path hides Dimension tiles/label | |
| E2 | Product chart shows departments at top | |
| E3 | Drill Dept → Class → Subclass → Item; drill up works | |
| E4 | Filters still affect drill chart | |
| E5 | By Dimension restores tiles + Dimension chart | |
| E6 | Reset from Drill path restores By Dimension layout | |

---

## F — Page 2

| ID | Check | Proof | Pass |
|----|-------|-------|------|
| F1 | Chart quarters 2026 Q1…Q4 chronological | | |
| F2 | Last 4 table chronological | | |
| F3 | Selected Quarter = 2026 Q4 | | |
| F4 | Selected vs Last 4 Q4 counts align | | |
| F5 | Count/% behaviour | | |
| F6 | Moved: From≠To; count ≈ A4 | rows= | |
| F7 | 2023 Q3: empty + “not available” title | | |
| F8 | 2023 Q4: Moved available | | |
| F9 | Reset Page 2 | | |

---

## G — Drill through

| ID | Check | Pass |
|----|-------|------|
| G1 | Opens Item Sales Detail | |
| G2 | Filter summary correct | |
| G3 | Band + txn columns populated | |
| G4 | Records = table rows | Records= |
| G5 | Back returns | |

---

## H — Nav / save

| ID | Check | Pass |
|----|-------|------|
| H1 | Next / Back between Page 1 and 2 | |
| H2 | View bookmarks do not clear Year/Quarter | |
| H3 | Save → reopen keeps defaults | |
| H4 | Refresh after reopen OK | |

---

## I — Requirements (all Y to ship)

| Requirement | Pass |
|-------------|------|
| Field parameter + Total | |
| Count / % | |
| Dynamic ABC (`ITEM_ID`, filter context) | |
| Dimension vs Band (clustered + table + stacked) | |
| Drill up/down Product hierarchy | |
| By Dimension / Drill path bookmarks | |
| Flat Table grid | |
| Last 4 + Selected Quarter + Moved | |
| Drill through + Back + record count | |
| Reset (both pages) | |
| Page Next / Back | |

---

## Sign-off

| | |
|--|--|
| **Overall** | PASS / FAIL |
| **Blockers (if FAIL)** | |
| **Known OK quirks noted** | e.g. Drill Chart Title ISINSCOPE / HIST vs wireframe counts |
