# Report 2 — Item and Location Distribution

**Goal:** Show buyers and store ops how Net Sales / items sit in **Performance Bands A–D**, how that mix looks by product and location attributes, and how bands **shift over the last four quarters**.

**Database:** `MEDALLION_HIST_DB.GOLD` only (same as Report 1).  
**Learning focus (brief):** field parameters, bookmarks, shapes/buttons, drill up/down, drill through, **dynamic** ABC banding in DAX, ranking + cumulative share.

**Wireframes:** follow the course PPT (Item Distribution Count / %, Quarterly Distribution Graph / Table, Drill through Item Sales Detail). This guide maps those screens to Desktop clicks; it does not replace the PPT layout.

**Related:** Report 1 status [`report_guide.md`](report_guide.md) · inventory [`final_state.md`](final_state.md) §19.6 · HIST load [`history_bulk_guide.md`](history_bulk_guide.md).

---

## 0. Copy Report 1 or start blank?

| Option | Verdict |
|--------|---------|
| **Blank `.pbip` + re-import Gold** | Waste. You already have the star fold, Size/Colour, Product hierarchy, Net Sales, Quarter calendar, HIST binding. |
| **Add Report 2 pages inside Report 1 file** | Works technically; muddles two briefs and two demos in one file. |
| **Copy Report 1 project → new folder → delete old pages → build Report 2 canvases** | **Do this.** Reuse the semantic model; treat the **report pages** as fresh work. |

### Why copy the model

Report 2 needs the same facts and dims Report 1 already loads. The new work is **not** Snowflake or Power Query — it is:

1. Dynamic **Performance Band** (must follow every slicer).  
2. **Field parameter** for Dimension (+ a Total mode).  
3. **Bookmarks** for Graph ↔ Table and Count ↔ %.  
4. **Drill through** to a hidden detail page.  
5. **Band-moved** highlight across four quarters.

### What to do (once)

1. Close Power BI Desktop.  
2. Copy folder  
   `report/Sammit_Poudyal_Sales_Performance_Dashboard`  
   →  
   `report/Sammit_Poudyal_Item_Location_Distribution`  
3. Rename display names inside Desktop later if you want (File / report title). Keep `.pbip` openable.  
4. Open the **new** `.pbip`. Delete Report 1 pages (**QTD Trading Dashboard**, **Running Total**) — or hide them and ignore them. Prefer **delete** so the file is only Report 2.  
5. Keep the model: `DIM_*`, `FCT_SALES`, `_Measures`, `Slicer Quarter`. You will **add** measures and a few helper tables; you will not rebuild Import.

You still “start fresh” on the **canvas and Report 2 skills**. You do not start fresh on Gold.

**Desktop rule (same as Report 1):** close Desktop before agent edits to the `.pbip`. Leave Quarter on a sensible default (e.g. **2026 Q4**) when you Save.

---

## 1. Brief name → column (same dictionary as Report 1)

| Brief | Column | Table |
|-------|--------|--------|
| Year | year part of `Year Quarter` / `DIM_DAY` calendar | `DIM_DAY` |
| Quarter | `Slicer Quarter[Year Quarter]` (disconnected) **or** `DIM_DAY[Year Quarter]` on axes | — |
| Department | `DEPARTMENT_NM` | `DIM_ITEM` |
| Class | `CATEGORY_NM` | `DIM_ITEM` |
| Subclass | `SUBCATEGORY_NM` | `DIM_ITEM` |
| Size | `SIZE_NM` | `DIM_ITEM` |
| Colour | `COLOUR_NM` | `DIM_ITEM` |
| Region | `DIVISION_NM` | `DIM_LOCN` |
| District | `REGION_NM` | `DIM_LOCN` |
| Location | `LOCN_NM` (or your location name column) | `DIM_LOCN` |
| Location Type | `LOCN_TYPE` | `DIM_LOCN` |
| Item | `ITEM_ID` + description column | `DIM_ITEM` |

**Hard rules**

- Band and “items per band” use **`ITEM_ID`**, never `ITEM_KY` (SCD2 would split one item into many bands).  
- Trading dates use **`DAY_KY` / `SALE_DT`**, never load timestamps.  
- Band is **calculated in the current filter context** — do **not** store A/B/C/D in Snowflake for the live report.

**Already in the copied model:** Product hierarchy Department → Class → Subclass → Item; Size; Colour; location hierarchy; `Net Sales`, `Units`, `Discount`, `Gross Sales`.

---

## 2. What “done” looks like (three surfaces)

### Page 1 — Item Performance Distribution

| Need | Meaning |
|------|---------|
| Filters | Year, Quarter, Department, Class, Subclass, Size, Colour, Region, District, Location, Location Type |
| Dimension control | Field parameter (or equivalent) so charts/tables regroup by the chosen attribute; include **Total** (no category breakdown) |
| Selected Quarter | Band mix for the one selected quarter |
| Last 4 Quarters | Selected quarter + the three before it |
| Visuals | Clustered column, stacked bar (Sales Mix % + Discount Penetration), table(s) of Dimension × Band |
| Toggles | **Count ↔ Percentage**; **Graphical ↔ Tabular** (bookmarks + buttons) |
| Reset | Clears user filters (bookmark or “Clear all slicers”) |
| Drill through | From main visuals → hidden Item Sales Detail |

### Page 2 — Quarterly Distribution Report

| Need | Meaning |
|------|---------|
| Focus | Band distribution **across the last 4 quarters** (migration story) |
| Visuals | 100% stacked column (band by quarter) for Graph; matching tables for Tabular; Count and % modes |
| Drill up/down | Department → Class → Subclass → Item on the matrix/chart hierarchy |
| Band-moved | Highlight items whose band at the **first** of the four quarters ≠ band at the **last** |
| Same filters / Dimension / toggles / reset / drill through pattern as Page 1 |

### Hidden page — Item Sales Detail (drill through)

| Need | Meaning |
|------|---------|
| Table | Transaction Date, Txn ID, Txn Line No, Location Name, District, Region, Item ID, Description, Subclass, Class, Department, Size, Colour, Units, Gross Sales, Discount, Net Sales, Performance Band (+ extras if useful) |
| Header | Show filters passed from the source page |
| Card | Count of rows in the detail table |
| Back | Button → returns to the calling page |

---

## 3. Concepts — why each feature exists

### 3.1 Dynamic Performance Band (not a column)

**Why:** An item that is Band A for the whole chain can be Band C inside one District. If you store the band in SQL, it cannot follow slicers. The brief wants **dynamic segmentation**.

**What:** For the **current filter context** (after all slicers, and for the period you define):

1. Rank **items** (`ITEM_ID`) by Net Sales descending.  
2. Running share of total Net Sales.  
3. **A** = cumulative share up to 80%. **B** = next 15% (to 95%). **C** = rest of positive sellers. **D** = zero or negative Net Sales.

You expose the band as a **measure** (or a calculated table pattern used with `TREATAS` / disconnected band labels) that visuals can put on a legend/axis. Common teaching pattern: disconnected `Band Labels` table `{A,B,C,D}` + measure that returns Net Sales / count / mix **only for the band of the current item set**.

### 3.2 Field parameter (Dimension slicer)

**Why:** One chart definition, many “group by” columns, without duplicating six visuals.

**What:** Modeling → **New parameter** → **Fields**. Add:

- Department, Class, Subclass, Size, Colour, Region, District, Location Type  
- Plus a **Total** option (constant / measure-driven “All” so the chart shows overall band mix with no category axis)

Selecting a field swaps the axis/rows of the visuals bound to that parameter.

### 3.3 Bookmarks + buttons (Graph / Table, Count / %)

**Why:** Wireframes show four combinations without four separate reports.

**What:** Build both visual sets (or both measure sets), then bookmarks that **show/hide** the right visuals and (if needed) apply the right measure. Buttons invoke bookmarks. Selection state: “Graph + %”, “Graph + Count”, “Table + %”, “Table + Count”.

### 3.4 Drill through

**Why:** Band charts answer “how much”; buyers then ask “which lines?”.

**What:** Hidden page with Keep all filters + drill-through fields (Band, Dimension value, Quarter, etc.). Right-click visual → Drill through. Back button = Bookmark to previous page or the built-in Back button action.

### 3.5 Last 4 Quarters

**Why:** Band **migration** needs a short time spine, not only one quarter.

**What:** Reuse disconnected `Slicer Quarter`. Measure or filter: quarter index in `[selIdx - 3, selIdx]` inclusive. Page 1 “Selected Quarter” vs “Last 4 Quarters” can be two visual groups or a bookmark/slicer mode — match the PPT.

### 3.6 Sales Mix % and Discount Penetration

| Metric | Formula idea |
|--------|----------------|
| Items per Band | Distinct `ITEM_ID` with that band in context |
| Sales Mix % | Net Sales of band (in a dimension member) ÷ Net Sales of **all bands in that same dimension member** → sums to 100% per category |
| Units Mix % | Same on Units |
| Discount Penetration | Net Sales where line `DISCOUNT_AMT > 0` ÷ Net Sales |

**Why Mix % is not “band ÷ grand total”:** the brief wants Menswear bands to sum to 100% and Womenswear bands to sum to 100% when Dimension = Department.

---

## 4. Build order (do in this sequence)

Do not jump to bookmarks before bands work in a single matrix.

| Step | Deliverable | Passes when… |
|------|-------------|--------------|
| A | Project copy; empty/new pages named | File opens on HIST; Report 1 pages gone or unused |
| B | Slicers + sync Quarter | Filters match the brief name map |
| C | Band DAX + Band label table | Matrix Item × Band shows A–D; totals match Net Sales; District slicer changes who is A |
| D | Mix % + Discount Penetration | Mix sums ~100% within a Department; penetration between 0 and 1 |
| E | Field parameter Dimension + Total | Changing Dimension regroups the same visuals |
| F | Page 1 layouts (Selected Q + Last 4) | Matches PPT structure (ignore pixel-perfect fonts) |
| G | Count / % and Graph / Table bookmarks | Four buttons behave; Reset works |
| H | Page 2 quarterly 100% stack + band-moved | Four quarters on axis; moved items flagged |
| I | Drill-through page + back | Row count card; filters visible; returns |
| J | Polish + Save with Quarter = 2026 Q4 | Demo script below works |

---

## 5. Step A — Project setup

1. Close Desktop. Copy the Report 1 folder as in §0.  
2. Open the new `.pbip` → **Transform data** only if you need a missing column (you should not). Confirm `SIZE_NM`, `COLOUR_NM`, `SUBCATEGORY_NM` on `DIM_ITEM`.  
3. Model view: confirm seven star relationships; `Slicer Quarter` still has **no** relationship to `DIM_DAY`.  
4. Delete Report 1 pages. Create blank pages:  
   - `Item Performance Distribution`  
   - `Quarterly Distribution`  
   - `Item Sales Detail` (later: hide from view / hide page)  
5. Optional: create a measure table folder or keep adding to `_Measures`.

**Reasoning:** One model, three canvases. Hiding the detail page prevents users landing on it from the tab strip; drill through still opens it.

---

## 6. Step B — Filters and period helpers

### 6.1 Slicers on Page 1 and Page 2

Add slicers (dropdowns are fine): Year (if you expose it), Quarter (`Slicer Quarter`), Department, Class, Subclass, Size, Colour, Region, District, Location, Location Type.

**Interactions:** same Report 1 rule — slicers **do not filter each other** (Edit interactions → None between slicers); they **do** filter charts/tables. That matches “filters are independent” behaviour buyers expect from the brief.

Sync the Quarter slicer across Page 1 and Page 2 (View → Sync slicers).

### 6.2 Selected quarter vs last four

Keep using `Slicer Quarter` + `Year Quarter Sort` (already capped at 2026 Q4 in Report 1).

Add measures (names can vary; keep them obvious):

```DAX
Selected Quarter Sort =
SELECTEDVALUE ( 'Slicer Quarter'[Year Quarter Sort] )
```

```DAX
Is In Last 4 Quarters =
VAR _sel = [Selected Quarter Sort]
VAR _this = SELECTEDVALUE ( DIM_DAY[Year Quarter Sort] )
VAR _selIdx = QUOTIENT ( _sel, 10 ) * 4 + MOD ( _sel, 10 )
VAR _thisIdx = QUOTIENT ( _this, 10 ) * 4 + MOD ( _this, 10 )
RETURN
    IF (
        NOT ISBLANK ( _sel ) && NOT ISBLANK ( _this )
            && _thisIdx >= _selIdx - 3
            && _thisIdx <= _selIdx,
        1,
        0
    )
```

```DAX
Is Selected Quarter =
-- same idea as Report 1: 1 when row quarter = slicer quarter
```

**Why index math:** `Year Quarter Sort` like `20264` is year*10+quarter; converting to a linear quarter index makes “three before” correct across year boundaries (2026 Q1 ← 2025 Q4).

Use visual filters:

- Selected-quarter visuals: `Is Selected Quarter = 1`  
- Last-4 visuals: `Is In Last 4 Quarters = 1`  

Do **not** put `Is Selected Quarter` on a visual whose only axis is Band with no date — use `TREATAS` / `CALCULATE` with the selected quarter instead (same lesson as Report 1 cards).

---

## 7. Step C — Performance Band DAX (core of Report 2)

### 7.1 Disconnected band labels

Create table (Enter data or DAX calculated table):

| Band | Band Sort |
|------|-----------|
| A | 1 |
| B | 2 |
| C | 3 |
| D | 4 |

No relationships. Sort Band by Band Sort.

**Why disconnected:** visuals need a stable legend. Items are classified by measure logic into those labels; you do not relate Band → Item in the model.

### 7.2 Classification logic (teach this out loud)

For a given filter context and period:

1. Compute Net Sales per `ITEM_ID`.  
2. Items with Net Sales ≤ 0 → **D**.  
3. Remaining items: rank by Net Sales desc; cumulative Net Sales / total positive Net Sales.  
4. First time cumulative share crosses 0.80 → still **A** for items up to that point; next until 0.95 → **B**; rest → **C**.

Pseudo-measure pattern (adapt names; test in a matrix with `ITEM_ID` on rows before wiring charts):

```DAX
Item Band =
VAR _ns = [Net Sales]
RETURN
    IF (
        ISBLANK ( _ns ) || _ns <= 0,
        "D",
        VAR _rank =
            RANKX (
                ALLSELECTED ( DIM_ITEM[ITEM_ID] ),
                [Net Sales],
                ,
                DESC,
                DENSE
            )
        VAR _cum =
            SUMX (
                FILTER (
                    ALLSELECTED ( DIM_ITEM[ITEM_ID] ),
                    RANKX (
                        ALLSELECTED ( DIM_ITEM[ITEM_ID] ),
                        [Net Sales],
                        ,
                        DESC,
                        DENSE
                    ) <= _rank
                ),
                [Net Sales]
            )
        VAR _tot =
            CALCULATE (
                [Net Sales],
                FILTER ( ALLSELECTED ( DIM_ITEM[ITEM_ID] ), [Net Sales] > 0 )
            )
        VAR _share = DIVIDE ( _cum, _tot )
        RETURN
            SWITCH (
                TRUE (),
                _share <= 0.80, "A",
                _share <= 0.95, "B",
                "C"
            )
    )
```

**Performance note:** `RANKX` + `SUMX` over all items is heavy on HIST. Acceptable for the bootcamp demo; if Desktop crawls, restrict the period first (Selected Quarter) and avoid putting Band on millions of detail rows until drill through.

### 7.3 Sales / count in a band (for charts)

Pattern: for each row of `Band[Band]`, calculate Net Sales (or distinct items) only for items whose `Item Band` equals that label.

```DAX
Net Sales By Band =
VAR _b = SELECTEDVALUE ( Band[Band] )
RETURN
    CALCULATE (
        [Net Sales],
        FILTER ( ALLSELECTED ( DIM_ITEM[ITEM_ID] ), [Item Band] = _b )
    )
```

```DAX
Items Per Band =
VAR _b = SELECTEDVALUE ( Band[Band] )
RETURN
    CALCULATE (
        DISTINCTCOUNT ( DIM_ITEM[ITEM_ID] ),
        FILTER ( ALLSELECTED ( DIM_ITEM[ITEM_ID] ), [Item Band] = _b )
    )
```

**Check:** with no dimension on the axis, sum of `Net Sales By Band` over A–C–D ≈ total Net Sales in period (D may be 0 sales). Changing **District** must reshuffle who is A vs C.

---

## 8. Step D — Mix % and Discount Penetration

```DAX
Sales Mix % =
VAR _b = SELECTEDVALUE ( Band[Band] )
VAR _bandSales =
    CALCULATE (
        [Net Sales],
        FILTER ( ALLSELECTED ( DIM_ITEM[ITEM_ID] ), [Item Band] = _b )
    )
VAR _catSales = [Net Sales]   -- keeps current dimension member (e.g. one Department)
RETURN
    DIVIDE ( _bandSales, _catSales )
```

**Why `_catSales` is bare `[Net Sales]`:** in a matrix of Department × Band, filter context already has the Department. Do **not** remove Department filters when computing the denominator.

```DAX
Units Mix % =
-- same structure using [Units]
```

```DAX
Discount Penetration =
DIVIDE (
    CALCULATE ( [Net Sales], FILTER ( FCT_SALES, FCT_SALES[DISCOUNT_AMT] > 0 ) ),
    [Net Sales]
)
```

**Check:** for one Department, Sales Mix % across A–D ≈ 100%. Discount Penetration is independent of band unless you also filter to a band.

---

## 9. Step E — Dimension field parameter + Total

1. **Modeling → New parameter → Fields.**  
2. Add fields: `DEPARTMENT_NM`, `CATEGORY_NM`, `SUBCATEGORY_NM`, `SIZE_NM`, `COLOUR_NM`, `DIVISION_NM`, `REGION_NM`, `LOCN_TYPE`.  
3. Rename the parameter **Dimension**.  
4. Add a **Total** option:  
   - Either include a constant column from a tiny table `Dimension Total = { "Total" }` and teach visuals to treat Total as “no category” (axis = Band only),  
   - Or use a bookmark that hides the Dimension axis and shows “overall” visuals.  

Field parameters are the brief’s preferred answer for the Dimension slicer.

Bind clustered column / stacked bar / table **Rows/Axis** to `Dimension` fields.

**Check:** Colour → bars by colour; Department → bars by department; Total → one stack or one row set for the whole filtered estate.

---

## 10. Step F — Page 1 layout (Item Performance Distribution)

Build to the PPT; minimum viable set:

1. **Header** + Reset button + toggle buttons (placeholders until Step G).  
2. **Slicer pane** (list in §2).  
3. **Dimension** parameter slicer.  
4. **Selected Quarter block**  
   - Clustered column: Dimension × Band (Count or Net Sales / Mix depending on mode)  
   - Stacked bar: Dimension × Band with Sales Mix % and Discount Penetration as needed  
   - Table: Dimension × Band  
5. **Last 4 Quarters block**  
   - Same family of visuals filtered with `Is In Last 4 Quarters = 1` (or a quarter axis)

**Drill up/down:** put the Product hierarchy on a matrix where the brief asks for hierarchy navigation (more central on Page 2; optional on Page 1 tables).

Enable **drill through** targets later (Step I): right-click chart → Drill through → Item Sales Detail.

---

## 11. Step G — Toggles (bookmarks) and Reset

### Count ↔ Percentage

- **Count visuals** use `Items Per Band` (and counts in tables).  
- **Percentage visuals** use `Sales Mix %` / `Units Mix %` (100% stacked where the PPT shows %).  

Duplicate visuals stacked in the same rectangle; bookmarks **show** one set and **hide** the other. Buttons: “Count”, “%”.

### Graphical ↔ Tabular

Same idea: chart bookmark vs table bookmark. Combine with Count/% into four bookmarks if the PPT shows four states, or two independent pairs (2×2 buttons).

**Bookmark hygiene**

- Selection: off (unless you need it).  
- Data: usually off for layout toggles (filters stay).  
- Display: on.  
- Update bookmark after moving visuals.

### Reset Filters

- Easiest: **Clear all slicers** button (same as Report 1).  
- Or a bookmark that resets slicers to defaults (Quarter = 2026 Q4, Dimension = Total).  

Wire Reset explicitly; do not rely on users finding the filter pane eraser.

---

## 12. Step H — Page 2 Quarterly Distribution + band moved

### 12.1 100% stacked column by quarter

- Axis: `DIM_DAY[Year Quarter]` (filtered to last 4).  
- Legend: `Band[Band]`.  
- Values: `Sales Mix %` (for % mode) or `Items Per Band` (for count mode — use 100% stack only when the measure is a share; for counts use normal stacked or clustered per PPT).  

**Why 100% stack for %:** band migration is a composition story (“share of A fell, C rose”), not a level story.

### 12.2 Drill up/down

Use hierarchy Department → Class → Subclass → Item on the categorical axis or matrix rows. **Band must recalculate** at each level’s filter context — that is automatic if `Item Band` uses `ALLSELECTED ( ITEM_ID )` inside the current filters (including hierarchy level).

### 12.3 Band moved (first vs last of the four)

Idea:

1. `Band at Q_first` = calculate `Item Band` with the earliest of the four quarters.  
2. `Band at Q_last` = calculate `Item Band` with the selected quarter.  
3. `Band Moved = IF ( Q_first <> Q_last && not blank, 1, 0 )`.  

Use conditional formatting or a slicer “Moved only” on item tables. Highlight in the PPT sense = CF icon or colour on the item matrix.

**Check:** Piedmont/estate stories are optional; any item that truly changed class in the seeded history should light up. If none move, temporarily prove the measure by forcing two different quarters in a test card.

---

## 13. Step I — Hidden drill-through page

1. Create page **Item Sales Detail**.  
2. Add a **table** with columns from the brief (use `FCT_SALES` + related dims; Performance Band = measure `Item Band` or a column in the visual via measure).  
3. Card: `COUNTROWS ( FCT_SALES )` or a dedicated `Detail Row Count` in the drill context.  
4. Text box / cards: `SELECTEDVALUE` of Quarter, Department, Band, etc., for “filters passed”.  
5. Page → **Drill through** filters: add Band, Item fields, Location fields, Quarter as needed (**Keep all filters** on).  
6. **Hide page**.  
7. **Back** button → Action → Bookmark to Page 1 / Page 2, or Back.  

On Page 1/2 visuals: allow drill through to this page.

**Extras worth adding:** `LOCN_ID`, `SALE_DT`, `NET_SALES_AMT` already covered; `TRANSACTION_ID`, line number if present on `FCT_SALES`.

---

## 14. Step J — Verification checklist

| # | Test | Pass |
|---|------|------|
| 1 | Snowsight Net Sales still ~40,588,605.49 after Refresh | Model still on HIST |
| 2 | No District filter: note Band A item count | Baseline |
| 3 | One District only: Band A set changes | Dynamic band works |
| 4 | Dimension = Department: Mix % sums ~100% per department | Sales Mix definition |
| 5 | Dimension = Colour: charts regroup | Field parameter |
| 6 | Total: overall band mix | Total mode |
| 7 | Last 4: four quarter labels ending at selection | Period helper |
| 8 | Count / % / Graph / Table buttons | Bookmarks |
| 9 | Reset restores default slicers | Reset |
| 10 | Drill through from a Band bar → detail rows + back | Drill through |
| 11 | Hierarchy drill Department → Item: band still defined | Drill up/down |
| 12 | Band Moved flags some items (or explain none in sample) | Migration |

---

## 15. Demo script (honest)

1. Open Report 2 `.pbip` — “Same HIST Gold model as Report 1; new canvases for distribution.”  
2. Page 1 — select **2026 Q4**, Dimension **Department** — show A/B/C/D mix; toggle **%** then **Count**.  
3. Switch Dimension to **Colour** — same measures, new axis.  
4. Filter one **District** — “Band membership moved because cumulative share is local.”  
5. Page 2 — 100% stack over last 4 quarters — “composition shift.”  
6. Drill through one band → detail table → Back.  
7. Do **not** claim: warehouse `VW_ITEM_QUARTER_BAND`, stored band column, or published app.

---

## 16. What you should *not* do

| Trap | Why |
|------|-----|
| Band by `ITEM_KY` | SCD2 duplicates items |
| Precompute band in Snowflake for the live report | Breaks “recalculate in filter context” |
| `SAMEPERIODLASTYEAR` for quarters here | Not the point of this report; last-4 uses quarter index |
| Put Report 2 inside Report 1 without renaming | Confuses markers / brief submission |
| Build bookmarks before Mix % is correct | You will bookmark the wrong numbers |
| `Is Selected Quarter` on a Band-only chart with no date on rows | Same blanking issue as Report 1 RT lines |

---

## 17. Suggested file naming

| Piece | Suggestion |
|-------|------------|
| Folder | `report/Sammit_Poudyal_Item_Location_Distribution/` |
| Page 1 | Item Performance Distribution |
| Page 2 | Quarterly Distribution |
| Hidden | Item Sales Detail |

After the file exists, update [`final_state.md`](final_state.md) §19.6 / §20.4 when bands, bookmarks, and drill through are actually on canvas.

---

## 18. How this relates to Report 1 Challenge

Report 1 Challenge (LFL + Top N) stays in **Report 1** ([`report_guide.md`](report_guide.md) §5). Report 2 does **not** replace it. Finish or pause Challenge independently; this guide assumes you copied the model **after** Report 1 Pages 1–2 were stable.

---

*End of Report 2 build guide. Work Steps A→J in order; use the PPT for placement, this file for reasoning and DAX/filter rules.*
