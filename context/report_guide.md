# Report 1 — Sales Performance Dashboard

**File:** `report/Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip`  
**Database:** `MEDALLION_HIST_DB.GOLD` only (never live `MEDALLION_DB`).  
**Snowflake host:** `kflgvnl-hwb40045.snowflakecomputing.com` · warehouse `MEDALLION_WH`  
**Desktop login:** `PBI_READER` / `PBI_READER_ROLE` (Database credentials).  
**Format:** Power BI Project (`.pbip`).

**Related docs (not duplicated here):**

| Doc | Job |
|-----|-----|
| [`final_state.md`](final_state.md) §19–§20 | Full built / not-built inventory |
| [`schema.md`](schema.md) · [`rules.md`](rules.md) · [`metrics.md`](metrics.md) | Gold columns, query rules, metric formulas |
| [`snowflake_migration_guide.md`](snowflake_migration_guide.md) | Account move + Phase 8 refresh |
| [`history_bulk_guide.md`](history_bulk_guide.md) | Load HIST |
| [`ASSUMPTIONS.md`](ASSUMPTIONS.md) | Pipeline / teaching assumptions |

**Desktop rule:** close Power BI before agent edits to the `.pbip`. Whatever Quarter is selected when you **Save** becomes the open default — leave **2026 Q4**.

**Refresh:** Home → Refresh → Database user `PBI_READER`. If an old host appears, clear it under Data source settings. Snowsight check (no filters): `Net Sales` ≈ **40,588,605.49**.

---

## 1. What is built

| Area | State |
|------|-------|
| Model | Star fold: `DIM_DAY`, `DIM_ITEM`, `DIM_LOCN`, `DIM_CUSTOMER`, `FCT_SALES`, `FCT_INVENTORY` |
| Quarter slicer | Disconnected `Slicer Quarter`; strict single select; default **2026 Q4**; synced Page 1 ↔ 2 |
| Page 1 — QTD Trading Dashboard | Header subtitle, five KPI cards, Current Quarter table, Last 2 Quarters table, slicers |
| Page 2 — Running Total | RT lines (CY vs PY) + daily RT tables for Net Sales and Units |
| Challenge page | **Not built** — follow §5 |

### KPI cards

| Card | Value | YoY callout |
|------|-------|-------------|
| Net Sales / Units / Transactioncount / ABV | `… Sel` | `YoY Label …` → `▲ 6.40% YoY` (green/red) |
| Discount % | `Discount % Sel` | `YoY Label Discount %` → `▲ 1.20 pts YoY` (**points**, inverted colours) |

### Page 1 tables

| Table | Filter | Notes |
|-------|--------|-------|
| Current Quarter | `Is Selected Quarter = 1` | Quarter → Month → Week; YoY + YoY % coloured on all levels |
| Last 2 Quarters | `Is Prior Two Quarters = 1` | Quarter → Month; YoY + YoY % coloured |

### Page 2

| Visual | Filter |
|--------|--------|
| Line charts (`Day Of Quarter` × RT / RT PY) | **No** `Is Selected Quarter` (would blank every point) |
| RT tables | `Is Selected Quarter = 1` |

---

## 2. Brief name → column

| Brief | Column |
|-------|--------|
| Region | `DIM_LOCN[DIVISION_NM]` |
| District | `DIM_LOCN[REGION_NM]` |
| Location Type | `DIM_LOCN[LOCN_TYPE]` |
| Department | `DIM_ITEM[DEPARTMENT_NM]` |
| Class | `DIM_ITEM[CATEGORY_NM]` |
| Quarter | `Year Quarter` on `DIM_DAY` / `Slicer Quarter` |

Count stores/items with `LOCN_ID` / `ITEM_ID`, never surrogate keys. Trading metrics use **transaction date** (`DAY_KY` / `SALE_DT`), never load timestamps.

---

## 3. Measure rules (must know)

| Rule | Detail |
|------|--------|
| **PY** | Visible dates − **364** (ISO week + weekday), cut at `Last Sale Date` (head-to-head) |
| **History guard** | If PY window starts before `First Sale Date` → PY blank (all of **2023**) |
| **YoY / YoY RT** | `CY − PY`, **blank when PY blank** (not CY − 0) |
| **YoY %** | `DIVIDE ( YoY, PY )` → blank when PY blank |
| **Discount pts** | `YoY Discount %` = CY% − PY%; label shows `pts`; ↑ discount = red |
| **2024 Q1 PY ≠ 2023 Q1 CY** | Expected: leap year + 364 shift → PY window **2023-01-02 → 2023-04-02** |
| **`Slicer Quarter`** | No relationship to `DIM_DAY` (needed for Last 2 Quarters) |
| **`Is Selected Quarter`** | Only on visuals with a date/quarter on rows — never cards or Day-of-Quarter charts |

**Header Subtitle** dates = calendar quarter from `DIM_DAY` (seed through 2027), e.g. **2026 Q4 → 2026-10-01 – 2026-12-31**, even though sales stop **2026-11-24**.

---

## 4. Behaviour quirks (not bugs)

| Symptom | Cause |
|---------|--------|
| Click row in Current Quarter → Last 2 Quarters empties (and reverse) | Disjoint date windows + default Filter interaction |
| Department + unrelated Class → blank page | Slicers do not filter each other (brief) |
| Many months (e.g. Aug 2025) show red YoY | Real negatives in the history (~−12% Aug 2025) |
| Thin bar under page titles | Header shape / line, not text in the title box |

---

## 5. Challenge — new page (do in order)

Work on a page named **Challenge**. Finish Part A before Part B.

### Part A — Like-for-Like Net Sales

**Idea.** Headline = all stores. LFL = only `LOCN_ID` with sales in **both** CY and PY (date − 364).

| Estate change | Headline YoY | LFL YoY |
|---------------|--------------|---------|
| New store opens | ↑ (CY with no PY) | Excluded |
| Store closes | ↓ | Excluded |
| Continuing store | Same direction | Same |

**2026 Q4 planted story:** Piedmont headline ↑ / LFL ↓ (Miami **1025** opened; Atlanta soft). Great Lakes headline ↓ / LFL ↑ (Milwaukee **1019** closed; Chicago strong).

Base measures already exist: `LFL Net Sales`, `LFL PY Net Sales`, `LFL YoY %`.

1. New page **Challenge**; copy **Quarter** slicer → Sync; optional Region sync; set **2026 Q4**.  
2. Measures:

```DAX
LFL Net Sales Sel =
VAR _q = SELECTEDVALUE ( 'Slicer Quarter'[Year Quarter] )
RETURN
    CALCULATE ( [LFL Net Sales], TREATAS ( { _q }, DIM_DAY[Year Quarter] ) )
```

```DAX
LFL YoY % Sel =
VAR _q = SELECTEDVALUE ( 'Slicer Quarter'[Year Quarter] )
RETURN
    CALCULATE ( [LFL YoY %], TREATAS ( { _q }, DIM_DAY[Year Quarter] ) )
```

Format YoY as `+0.00%;-0.00%;0.00%`.

3. Cards: Headline = `Net Sales Sel` + `YoY % Net Sales Sel`; LFL = `LFL Net Sales Sel` + `LFL YoY % Sel`. Green/red fx on YoY (Number `0`).  
4. Matrix: Rows `REGION_NM`; Values `YoY % Net Sales Sel`, `LFL YoY % Sel`.  
5. Caption text box explaining opposite moves.  
6. Check: 2026 Q4 Piedmont/Great Lakes diverge; 2023 LFL blank.

### Part B — Top N Departments + Other

`N` from a what-if; Other must follow every page filter.

1. **Modeling → New parameter → Numeric range:** name `Top N`, whole number, 1–5, step 1, default 3, add slicer.  
2. New table (no relationships):

```DAX
Dept Rows =
UNION (
    SELECTCOLUMNS (
        VALUES ( DIM_ITEM[DEPARTMENT_NM] ),
        "Department", DIM_ITEM[DEPARTMENT_NM],
        "Sort", 0
    ),
    ROW ( "Department", "Other", "Sort", 1 )
)
```

Sort `Department` by `Sort`.

3. Measure:

```DAX
Net Sales Top N =
VAR _n = [Top N Value]
VAR _row = SELECTEDVALUE ( 'Dept Rows'[Department] )
VAR _all =
    ADDCOLUMNS ( VALUES ( DIM_ITEM[DEPARTMENT_NM] ), "@ns", [Net Sales Sel] )
VAR _top = TOPN ( _n, _all, [@ns], DESC )
VAR _rest = EXCEPT ( _all, _top )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( _row ), SUMX ( _all, [@ns] ),
        _row = "Other", SUMX ( _rest, [@ns] ),
        MAXX ( FILTER ( _top, DIM_ITEM[DEPARTMENT_NM] = _row ), [@ns] )
    )
```

4. Bar/table: axis `Dept Rows[Department]`, values `Net Sales Top N`.  
5. Edit interactions: Top N + Quarter → visuals **Filter**; slicers → each other **None**.  
6. Check: N=3 → 3 depts + Other; sum = `Net Sales Sel`; Quarter/Region change ranking.

### Finish

Set Quarter **2026 Q4** → Save.

---

## 6. Why HIST (short)

~1,400 DAG days is too slow for a demo. History is generated with the same pipeline code, loaded set-based into **`MEDALLION_HIST_DB`**, then Power BI imports Gold. Details: [`history_bulk_guide.md`](history_bulk_guide.md).

For a full explanation of how Report 1 works (architecture, every measure, Power BI concepts), read [`report_details.md`](report_details.md).

Report 2 (bands / colour / size) is a **separate** build: copy this model, then follow [`report2_guide.md`](report2_guide.md). Warehouse views like `VW_SALES_REPORT` remain optional — see [`final_state.md`](final_state.md) §19.
