# Report 2 — Validation phase (how to run it)

**Fast path (recommended):** SQL and DAX reconciliation plus the UAT record.

1. Run the SQL checks (S01–S18) and generate the record:

   ```powershell
   docker compose run --rm airflow-cli python /opt/airflow/evidence/report2_validation.py --sel 2026Q4
   ```

   This runs [`evidence/report2/validate_report2.sql`](../evidence/report2/validate_report2.sql) and writes [`evidence/report2/REPORT2_UAT.md`](../evidence/report2/REPORT2_UAT.md) with every Snowflake value filled in.
2. In Desktop, open **DAX query view**, paste [`evidence/report2/validate_report2.dax`](../evidence/report2/validate_report2.dax) and run it. Screenshot each result tab (D01–D18, D08b) to `evidence/screenshots/report2/dax/`.
3. In `REPORT2_UAT.md`, fill the *Power BI* columns from the DAX tabs (or use the compact signed pack already under the report folder).

**Signed / compact results (with screenshots):**  
[`report/Sammit_Poudyal_Item_Location_Distribution/validation.md`](../report/Sammit_Poudyal_Item_Location_Distribution/validation.md)

The phases below explain each check in detail.

Use this after Page 1 dual-view (§9.6), Page 2, Reset, drill-through, and Next/Back are built.

**Related:** build [`report2_guide.md`](report2_guide.md) · Gold contract [`schema.md`](schema.md) / [`rules.md`](rules.md) / [`metrics.md`](metrics.md) · host refresh [`snowflake_migration_guide.md`](snowflake_migration_guide.md) Phase 8.

---

## Before you start (5 minutes)

1. Open `report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip` in Desktop.
2. **Home → Refresh** (Import must match `MEDALLION_HIST_DB`).
3. Confirm tabs: **Item Performance Distribution**, **Quarterly Distribution**, hidden **Item Sales Detail**.
4. Bookmarks pane should list: `Reset - Page 1`, `Reset – Page 2`, `View - Dimension`, `View - Hierarchy`.
5. File → Options → Current File → Report settings → **Persist hierarchy level** = **Off** (optional now that views are split; leave Off).
6. Default starting point for most checks: Page 1 → Ctrl+click **By Dimension** → Year **2026**, Quarter **Q4**, Dimension **Department**, Mode **Count**, other slicers **All**.

**How to record proof**

| Kind of check | What to write in `REPORT2_VALIDATION.md` |
|---------------|------------------------------------------|
| Number match | Snowsight value · Desktop value · Pass |
| Behaviour | 1 short sentence + optional screenshot path |
| Fail | Expected vs actual; do not mark Pass |

Screenshots (optional): `evidence/screenshots/report2/Vxx_short_name.png`.

---

## Phase A — Data alignment (Snowflake ↔ Power BI)

Run SQL in **Snowsight** on `MEDALLION_HIST_DB`. Compare to Desktop. Full SQL is in `report2_guide.md` §14.3 (V1–V5); summary below.

| ID | Check | Desktop where | Pass rule |
|----|-------|---------------|-----------|
| **A1** | All-period Net Sales | Scratch Card = Sum `NET_SALES_AMT` (Year/Quarter do not filter this sum) | ≈ **40,588,605.49** both sides |
| **A2** | 2026 Q4 items with sales | Page 2 Selected Quarter **Items** total (or Page 1 table **Total** row under Dept) | Snowsight `COUNT(DISTINCT ITEM_ID)` ≈ Desktop (few rows OK) |
| **A3** | Band A sales share ~70–85% | Page 2 Selected Quarter Band A **Mix %** | Share in **0.70–0.85**; close to table Mix % |
| **A4** | Moved items 2026 Q1→Q4 | Page 2 Moved table row count | ≈ **37** (guide); range ~15–46 OK |
| **A5** | Smoke lines for one department | Drill-through Records for that dept + Band (optional) | Records > 0 |

Delete scratch cards when done.

---

## Phase B — Page 1 band integrity (By Dimension)

Start on **By Dimension**. 2026 / Q4 / Department / Count.

| ID | Steps | Pass |
|----|-------|------|
| **B1** | Table: for **Apparel** (or any row), add Band A+B+C+D by hand | Equals that row’s **Total** |
| **B2** | Mode → **%**. Same row | A+B+C+D ≈ **100%** |
| **B3** | Compare table **Total** row Band A…D to chart totals (same period) | Match |
| **B4** | **Sales Mix %** column vs stacked bar’s Band A (dark) segment for same department | Same % (e.g. both ~61%) |
| **B5** | Toggle Count → % → Count | Titles use `Clustered Title` / `Table Title`; **Sales Mix % column unchanged** |
| **B6** | Band A Mix % on a department is **not** ~80% everywhere | Often ~49–66% — bands are **page-level**, then split (correct) |

---

## Phase C — Dimension slicer (field parameter)

Still **By Dimension**. Keep 2026 Q4 Count.

| ID | Steps | Pass |
|----|-------|------|
| **C1** | Click **Colour** | Clustered + table + stacked bar regroup by colour; titles say Colour |
| **C2** | Click **Size**, **Region**, **Location Type** | Same; no need to drill up |
| **C3** | Click **Total** | One category / one bar group (overall distribution) |
| **C4** | Click **Class** then **Subclass** | Rows/axis = classes then subclasses; **flat** (no Class nested under Subclass in the table) |
| **C5** | Table is visual type **Table** (not Matrix) | No +/− hierarchy under Dimension values |

---

## Phase D — Filters recalculate bands (dynamic segmentation)

| ID | Steps | Pass |
|----|-------|------|
| **D1** | By Dimension, Department, Count. Note Band A **Total** (or page total Band A) | Write the number |
| **D2** | Filters pane (or More filters): set **District** (`REGION_NM`) to **one** district | Band A **item count changes** |
| **D3** | Set **Location Type** = Warehouse only | Some band cells change (often small, e.g. Band A 29→28 style) |
| **D4** | Ctrl+click **Reset filters** | Defaults back; Dimension slicer **visible** |

**D4 fail?** Reset still Display-off — update `Reset - Page 1` with Display **On** while By Dimension is showing (`report2_guide.md` §9.6.6).

---

## Phase E — Drill path (hierarchy chart)

| ID | Steps | Pass |
|----|-------|------|
| **E1** | Ctrl+click **Drill path** | Dimension tiles + “Dimension” label **hidden**; left chart = `Product` hierarchy; table can stay |
| **E2** | Chart at top: departments on X-axis | Title uses `Drill Chart Title` (or static path if ISINSCOPE stuck) |
| **E3** | **Go to next level** → Class → Subclass → Item; **Drill up** back to Department | Path works; no Dimension tiles required |
| **E4** | Change Year or Location Type while on Drill path | Chart recalculates |
| **E5** | Ctrl+click **By Dimension** | Dimension chart + tiles return |
| **E6** | From Drill path → Ctrl+click **Reset filters** | Filters **and** By Dimension layout (slicer visible) |

---

## Phase F — Page 2 Quarterly Distribution

Ctrl+click **Next** (or open Quarterly Distribution). Year 2026, Quarter Q4, Count.

| ID | Steps | Pass |
|----|-------|------|
| **F1** | 100% stacked column X-axis | **2026 Q1, Q2, Q3, Q4** (oldest → newest) |
| **F2** | Last 4 Quarters table | Same four quarters, chronological (sort by Quarter column if wrong) |
| **F3** | Selected Quarter table | Title shows 2026 Q4; Items and % Items; bands present |
| **F4** | Count mode: Selected Quarter Items total vs Last 4 row for 2026 Q4 | Band counts align |
| **F5** | Mode **%** | 100% chart / Last 4 show %; Selected Quarter still has both Items and % |
| **F6** | Moved table | Title: *between 2026 Q1 and 2026 Q4*; **no** From = To; row count ≈ A4 |
| **F7** | Year 2023, Quarter **Q3** | Moved title = not available / needs history; table empty |
| **F8** | Year 2023, Quarter **Q4** | Moved table can show rows; title uses real From/To labels |
| **F9** | Ctrl+click **Reset filters** (Page 2) | Page 2 defaults restored |

---

## Phase G — Drill through (hidden page)

| ID | Steps | Pass |
|----|-------|------|
| **G1** | Page 1 or 2 → right-click a band bar/row → **Drill through → Item Sales Detail** | Hidden page opens |
| **G2** | Filter summary at top | Shows period / band / other filters passed |
| **G3** | Detail table | Txn fields + Performance Band column populated |
| **G4** | **Records** card | Equals visible row count (scroll / count) |
| **G5** | **Back** button | Returns to the page you came from |

---

## Phase H — Navigation, bookmarks, save

| ID | Steps | Pass |
|----|-------|------|
| **H1** | Page 1 **Next** → Page 2; Page 2 **Back** → Page 1 | Works (Ctrl+click in Desktop) |
| **H2** | Bookmarks: View Dimension / Hierarchy only change **display**; they must **not** wipe Year/Quarter | Change Year, switch views, Year stays |
| **H3** | Set defaults → **Ctrl+S** → close → reopen `.pbip` | Opens on sensible defaults (2026 Q4, By Dimension) |
| **H4** | After reopen, **Refresh** if Import prompts | Visuals populate |

---

## Phase I — Requirements audit (tick once)

Copy Pass into `REPORT2_VALIDATION.md` section I.

| Requirement | Evidence |
|-------------|----------|
| Field parameter Dimension (incl. Total) | C1–C3 |
| Count / % toggle | B5, F5 |
| Dynamic ABC by `ITEM_ID` in filter context | D2, A3 |
| Selected Dimension vs Band on clustered / table / stacked | B–C |
| Drill up/down Dept → Class → Subclass → Item | E2–E3 |
| By Dimension / Drill path bookmarks | E1, E5, E6 |
| Flat table (not mixed Matrix hierarchy) | C5 |
| Last 4 + Selected Quarter + Moved | F1–F8 |
| Drill through + Back + record count | G1–G5 |
| Reset filters both pages | D4, E6, F9 |
| Next / Back page nav | H1 |
| Bookmarks + buttons + shapes practised | Buttons visible on canvas |

---

## What “good” looks like (do not treat as bugs)

- Band A **sales** share ≈ 80% at **page** level; Band A **item** share by department is often much lower.
- Location Type alone may change only one or two cells.
- `Drill Chart Title` may stay on “Department” if Desktop titles ignore `ISINSCOPE` — chart drill still valid.
- Snowsight vs PBI item counts can differ by a few (quarantine / SCD2).
- Wireframe sample numbers (~851 items) are not HIST (~199 items / 6 departments).

---

## If a phase fails (quick triage)

| Symptom | Likely fix |
|---------|------------|
| All items Band A, Mix 100% | Re-paste `Band Engine` (`report2_guide.md` §7.3) |
| Location Type does nothing to bands | `_locns` + `TREATAS` missing in `Band Engine` |
| Dimension tiles do not change chart after drill | You are on Drill path chart, or Persist On with mixed axis — use By Dimension chart (`Dimension` only) |
| Reset hides Dimension slicer | Update `Reset - Page 1` with Display **On** (§9.6.6) |
| Last 4 quarters wrong order | Sort table by `Year Quarter`; column sorted by `Year Quarter Sort` |
| Moved empty on 2023 Q3 | Expected; title must explain need for 4 quarters |
| Drill through Records = 0 | Detail measures / Keep all filters / drill fields on target page |

---

## Suggested order (one sitting ~45–60 min)

1. Preflight → **A** (Snowsight open in parallel)  
2. **B → C → D → E** on Page 1  
3. **F → G** on Page 2 / detail  
4. **H → I**  
5. Fill [`evidence/REPORT2_VALIDATION.md`](../evidence/REPORT2_VALIDATION.md) and save.
