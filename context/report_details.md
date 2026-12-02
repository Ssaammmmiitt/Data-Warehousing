# Report 1 — Complete Deep-Dive (Architecture, Model, DAX, Visuals, Concepts)

> **Scope:** Report 1 only — `Sammit_Poudyal_Sales_Performance_Dashboard` (QTD Trading Dashboard + Running Total page).
> **Goal of this document:** after reading it you should be able to (1) explain every layer of the report, (2) read every DAX measure line by line, (3) rebuild it from scratch, and (4) defend every design decision in an interview or demo.
> **Not covered here:** Report 2 (see `report2_guide.md`), the Snowflake pipeline internals (see `architecture_notes.md`, `runbook.md`, `history_bulk_guide.md`).

---

## How to read this document

| If you want to… | Read |
|---|---|
| Understand the big picture | §1, §2 |
| Understand how data gets into Power BI | §3 |
| Understand the model (tables, relationships, columns) | §4, §5 |
| Learn the Power BI / DAX theory behind it | §6 (basic), §7 (hard) |
| Understand a specific measure | §8 (every measure, grouped by family) |
| Understand a specific visual or page | §10, §11 |
| Understand why something broke and how we fixed it | §13 |
| Test yourself | §15 |
| Look up a term or function | §16, §17 |

Reading tip: §6 and §7 are the "theory". §8 is the "application". If DAX still looks like magic, read §6–§7 first, then come back to §8 and trace the examples with a pencil.

---

## Table of contents

1. What Report 1 is (business purpose and result)
2. Architecture — end to end
3. Data acquisition — Snowflake connector and Power Query (M)
4. The semantic model — tables, keys, relationships
5. Calculated columns, calculated table, hierarchies, sort order
6. Basic Power BI / DAX concepts used
7. Hard Power BI / DAX concepts used
8. Measure catalogue — what each measure means and how it is calculated
9. How the pieces fit — worked examples with numbers
10. Page 1 — QTD Trading Dashboard (visual by visual)
11. Page 2 — Running Total (visual by visual)
12. Interactions, slicers, conditional formatting, theme
13. Problems we hit and how they were solved
14. Design review — strengths, trade-offs, improvement ideas
15. Self-test (questions + answers)
16. Function cheat sheet (every DAX function used)
17. Glossary

---

## 1. What Report 1 is

### 1.1 Business purpose

Report 1 answers one question for a retail trading team:

> **"For the quarter I choose, how are we trading — and how does that compare to the same period last year?"**

Everything is organised around *Quarter-To-Date (QTD)* trading. The viewer picks one quarter (default: the latest), optionally narrows by Department, Category, Division, Region and Location Type, and then reads:

- **Five headline KPI cards:** Net Sales, Units, Transaction count, ABV (average basket value) and Discount %. Each shows the value and a coloured `▲ / ▼ x.xx% YoY` label.
- **A hierarchical matrix (Quarter → Month → Week)** for the selected quarter, with Net Sales, PY (prior-year) Net Sales, YoY € and YoY %, Units, Transactions, ABV, UPT and Discount %.
- **A second matrix** showing the **two quarters before** the selected one, so the viewer sees recent momentum.
- **A Running Total page:** cumulative Net Sales and cumulative Units by *day of quarter*, current year vs prior year, as lines and as date-based tables.

### 1.2 What "done" looks like

| Page | Content | Status |
|---|---|---|
| **QTD Trading Dashboard** (`cc754cef1cf1de611fa3`) | Header + subtitle, 6 slicers, Clear-all-slicers button, 5 KPI cards, 2 matrices | Built |
| **Running Total** (`784005914c920fb88160`) | 5 slicers, 2 line charts (value + units), 2 tables | Built |

Colour language: warm paper background `#FAF7F2`, teal brand colour `#0F5C63` / `#0E5C68`, card fill `#F7EDE3`, positive green `#2E7D32`, negative red `#C62828`.

### 1.3 What the report is built from

| Artefact | Where |
|---|---|
| Project entry file | `report/Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip` |
| Semantic model (tables, measures, relationships) | `Report.SemanticModel/definition/` (**TMDL** text files) |
| Report pages and visuals | `Report.Report/definition/` (**PBIR** JSON files) |
| Data source | Snowflake: `MEDALLION_HIST_DB.GOLD` |

**What is `.pbip`?** A *Power BI Project*: instead of one opaque `.pbix` binary you get a folder of readable text files. This is why we can read `_Measures.tmdl` and `visual.json` directly, diff them in Git, and (carefully) edit them. The golden rule we followed: **never edit the project files while Power BI Desktop has it open** — Desktop will overwrite your changes on Save.

---

## 2. Architecture — end to end

### 2.1 The layers

```
┌─────────────────────────────────────────────────────────────────────┐
│ 1. SOURCE (Snowflake)                                               │
│    MEDALLION_HIST_DB.GOLD : FCT_SALES, FCT_INVENTORY, DIM_* tables  │
│    (Medallion = Bronze raw → Silver cleaned → Gold business-ready)  │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ Snowflake connector (Import mode)
┌──────────────────────────────▼──────────────────────────────────────┐
│ 2. POWER QUERY (M)                                                  │
│    Pull the Gold tables; MERGE the snowflaked dimensions into       │
│    flat dimensions (DIM_ITEM, DIM_LOCN) → true STAR schema          │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ loaded into the in-memory VertiPaq engine
┌──────────────────────────────▼──────────────────────────────────────┐
│ 3. SEMANTIC MODEL                                                   │
│    Tables · Relationships · Calculated columns · Calculated table   │
│    (Slicer Quarter) · Measures (_Measures table)                    │
└──────────────────────────────┬──────────────────────────────────────┘
                               │ DAX queries generated by visuals
┌──────────────────────────────▼──────────────────────────────────────┐
│ 4. REPORT (PBIR)                                                    │
│    Page 1: QTD Trading Dashboard · Page 2: Running Total            │
│    Slicers · Cards · Matrices · Line charts · Tables · CF · Theme   │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Why each choice was made

| Decision | Reasoning |
|---|---|
| **Gold layer as the source** | Gold is already cleaned, conformed and business-named. The report never touches raw or silver data, so report logic stays thin. |
| **Import mode** (not DirectQuery) | Data is loaded into Power BI's compressed in-memory engine. Visuals are very fast, all DAX functions are available, and Snowflake credits are only consumed at refresh. DirectQuery would send a query to Snowflake on every click. The data is history + daily batch, so "fresh to the last refresh" is acceptable. |
| **Star schema** | Power BI's engine and DAX are designed for a star: few wide dimension tables filtering one narrow fact table. It gives simple relationships, correct totals and fast queries. |
| **Merge snowflaked dimensions in Power Query** | In the warehouse, dimensions are normalised (item → subcategory → category → department …). In the model we *flatten* them into one dimension per business entity so slicers like Department and Category sit on one table and filter the fact table through a single relationship. |
| **Disconnected `Slicer Quarter` table** | We want the slicer to *choose* a quarter, but we do not want it to filter the facts directly — because the measures need to reach to **other** quarters (for prior year). See §7.4. |
| **Measures, not calculated columns, for KPIs** | Measures are computed at query time in the current filter context so they react to slicers; columns are fixed per row at refresh. |
| **PBIP + TMDL + PBIR** | Text-based, Git-friendly, reviewable, scriptable. |

### 2.3 Dimensional modelling in one paragraph

A **fact** table records events (each sales line: how many units, how much money) — it is long and narrow. **Dimension** tables describe the *who/what/where/when* of those events (item, location, customer, day) — short and wide. Facts hold **keys** pointing to dimensions. Slicers sit on dimensions, measures aggregate facts, and the relationships carry the filter from dimension to fact. That is the whole model of this report.

---

## 3. Data acquisition — Snowflake connector and Power Query

### 3.1 What Power Query does

**Power Query** is the ETL (extract–transform–load) layer inside Power BI. Every step is written in the **M language** and recorded as a list of "Applied Steps". When you click *Refresh*, Power BI replays those steps against the source and loads the result into the model.

Report 1 uses:

- A **connection** to Snowflake written in every query's first step:
  `Snowflake.Databases("<account>.snowflakecomputing.com", "MEDALLION_WH", [Implementation="2.0"])` → database `MEDALLION_HIST_DB` → schema `GOLD` → table. (`Implementation="2.0"` selects the newer Snowflake connector.)
- **Loaded queries** (become model tables): `FCT_SALES`, `FCT_INVENTORY`, `DIM_DAY`, `DIM_ITEM`, `DIM_LOCN`, `DIM_CUSTOMER`.
- **Staging queries** (stored as `expression` in `expressions.tmdl`, *not loaded* into the model): `DIM_SUBCATEGORY`, `DIM_CATEGORY`, `DIM_DEPARTMENT`, `DIM_CITY`, `DIM_REGION`, `DIM_DIVISION`. They exist only to be merged into the two big dimensions. (In the Power Query editor they show in italics = "Enable load" is off.)
- **Merges** that fold the snowflaked lookup tables into `DIM_ITEM` and `DIM_LOCN`.

### 3.2 The merge pattern, explained

A *merge* is a SQL-style join. In M it is two steps, repeated once per hierarchy level. This is the **actual** `DIM_ITEM` query (item → subcategory → category → department):

```m
let
    Source = Snowflake.Databases("<account>.snowflakecomputing.com","MEDALLION_WH",[Implementation="2.0"]),
    MEDALLION_HIST_DB_Database = Source{[Name="MEDALLION_HIST_DB",Kind="Database"]}[Data],
    GOLD_Schema   = MEDALLION_HIST_DB_Database{[Name="GOLD",Kind="Schema"]}[Data],
    DIM_ITEM_Table = GOLD_Schema{[Name="DIM_ITEM",Kind="Table"]}[Data],

    // level 1: item -> subcategory
    #"Merged Queries" = Table.NestedJoin(DIM_ITEM_Table, {"SUBCATEGORY_KY"}, DIM_SUBCATEGORY, {"SUBCATEGORY_KY"}, "DIM_SUBCATEGORY", JoinKind.LeftOuter),
    #"Expanded DIM_SUBCATEGORY" = Table.ExpandTableColumn(#"Merged Queries", "DIM_SUBCATEGORY",
        {"SUBCATEGORY_ID","SUBCATEGORY_NM","CATEGORY_KY"}, {"SUBCATEGORY_ID","SUBCATEGORY_NM","CATEGORY_KY"}),

    // level 2: subcategory -> category
    #"Merged Queries1" = Table.NestedJoin(#"Expanded DIM_SUBCATEGORY", {"CATEGORY_KY"}, DIM_CATEGORY, {"CATEGORY_KY"}, "DIM_CATEGORY", JoinKind.LeftOuter),
    #"Expanded DIM_CATEGORY" = Table.ExpandTableColumn(#"Merged Queries1", "DIM_CATEGORY",
        {"CATEGORY_ID","CATEGORY_NM","DEPARTMENT_KY"}, {"CATEGORY_ID","CATEGORY_NM","DEPARTMENT_KY"}),

    // level 3: category -> department
    #"Merged Queries2" = Table.NestedJoin(#"Expanded DIM_CATEGORY", {"DEPARTMENT_KY"}, DIM_DEPARTMENT, {"DEPARTMENT_KY"}, "DIM_DEPARTMENT", JoinKind.LeftOuter),
    #"Expanded DIM_DEPARTMENT" = Table.ExpandTableColumn(#"Merged Queries2", "DIM_DEPARTMENT",
        {"DEPARTMENT_ID","DEPARTMENT_NM"}, {"DEPARTMENT_ID","DEPARTMENT_NM"}),

    // clean-up: drop the helper keys used only for joining
    #"Removed Columns" = Table.RemoveColumns(#"Expanded DIM_DEPARTMENT", {"SUBCATEGORY_KY","CATEGORY_KY","DEPARTMENT_KY"})
in
    #"Removed Columns"
```

`DIM_LOCN` does the same walk: **location → city → region → division**, ending with `CITY_*`, `REGION_*`, `DIVISION_*` names and removing `CITY_KY`, `REGION_KY`, `DIVISION_KY`.

Notice the **chain trick**: each expand also brings the *next* level's key (`CATEGORY_KY`, `DEPARTMENT_KY`, `REGION_KY`, `DIVISION_KY`) so the next merge can use it. Those keys are removed at the end.

| Piece | Meaning |
|---|---|
| `Table.NestedJoin` | Performs the join but returns the matched right-hand rows as a *table inside a cell*. |
| `JoinKind.LeftOuter` | Keep all rows from the left table; matching right rows are attached, or `null` if none. Never lose an item just because a lookup row is missing. |
| `Table.ExpandTableColumn` | Flattens the nested table: each chosen column becomes a normal column. |
| `Table.RemoveColumns` | Drops helper keys we no longer need so the dimension stays lean. |

**Query folding:** when Power Query can translate a step into SQL and let Snowflake do the work, the step "folds". Joins between two tables from the same Snowflake source usually fold, which means the join is executed in Snowflake and only the flat result is downloaded. You can check with *right-click a step → View Native Query* (if greyed out, folding stopped there). Keep foldable steps *first*, non-foldable ones last.

### 3.3 Resulting tables

| Table | Grain (one row = …) | Origin |
|---|---|---|
| `FCT_SALES` | one **sales transaction line** | Gold fact |
| `FCT_INVENTORY` | one **inventory snapshot line** (loaded; not used by Report 1 visuals) | Gold fact |
| `DIM_DAY` | one **calendar day** | Gold dim + our calculated columns |
| `DIM_ITEM` | one **item version** (SCD2) with subcategory / category / department flattened in (`SUBCATEGORY_NM`, `CATEGORY_NM`, `DEPARTMENT_NM`…) | Gold + 3 merges |
| `DIM_LOCN` | one **location version** (SCD2) with city / region / division flattened in (`CITY_NM`, `REGION_NM`, `DIVISION_NM`, `LOCN_TYPE`…) | Gold + 3 merges |
| `DIM_CUSTOMER` | one customer version | Gold dim |

### 3.4 Surrogate keys vs business keys (SCD2)

Gold dimensions are **SCD Type 2** (*Slowly Changing Dimension*): when an item changes category or a store changes region, the warehouse inserts a **new row with a new surrogate key** instead of overwriting history.

| Key | Example | Purpose |
|---|---|---|
| `*_KY` (surrogate) | `ITEM_KY` | Unique per **version**. The fact table points to this key. Relationships use it. |
| `*_ID` (business) | `ITEM_ID` | Stable per **real-world thing**. Same across versions. |

**Consequence for DAX:** when you count "how many items / locations", count by the **business key** (`ITEM_ID`, `LOCN_ID`), otherwise a store that changed region twice is counted three times. This is why `Active Locations` and the LFL logic use `DIM_LOCN[LOCN_ID]`. The `*_KY` columns are **hidden** in the model because report authors should never drag them onto visuals.

---

## 4. The semantic model

### 4.1 Model diagram

```
                      DIM_DAY ───────┐
                  (calendar, 1 row   │
                   per day)          │ 1
                                     ▼ *
 DIM_ITEM ──1──►*──  FCT_SALES  ◄──*──1── DIM_LOCN
 (items)              (sales lines)       (locations)
                          ▲ *
                          │
                          1
                     DIM_CUSTOMER

 Slicer Quarter   (disconnected — NO relationship)
 _Measures        (measure-only table — NO relationship)
```

### 4.2 Relationships

All relationships are **one-to-many, single direction (dimension → fact), active**:

| From (1 side) | To (many side) | Via |
|---|---|---|
| `DIM_DAY[DAY_KY]` | `FCT_SALES[DAY_KY]` | the day of the sale |
| `DIM_ITEM[ITEM_KY]` | `FCT_SALES[ITEM_KY]` | item version sold |
| `DIM_LOCN[LOCN_KY]` | `FCT_SALES[LOCN_KY]` | location version of the sale |
| `DIM_CUSTOMER[CUSTOMER_KY]` | `FCT_SALES[CUSTOMER_KY]` | customer |
| `DIM_ITEM[ITEM_KY]` | `FCT_INVENTORY[ITEM_KY]` | inventory item (not used by Report 1 visuals) |
| `DIM_LOCN[LOCN_KY]` | `FCT_INVENTORY[LOCN_KY]` | inventory location |
| `DIM_DAY[CALENDAR_DT]` | `FCT_INVENTORY[SNAPSHOT_DT]` | inventory is joined to the calendar by **date**, not by `DAY_KY` |

Five of these were auto-detected by Power BI from matching key names (the `AutoDetected_…` relationships); the inventory-date one was created manually.

Also: Power BI created a long list of relationships from every date/time column (`SALE_DT`, `INSERT_TS`, `UPDATE_TS`, `EFFECTIVE_START_DT`, …) to hidden `LocalDateTable_…` tables (see §4.5) — Power BI's own doing, not ours, and not used by any measure.

**Why single direction?** Filters should flow *from* dimensions *to* facts. Bi-directional filtering is expensive and creates ambiguity. Filtering "dimension from fact" is done by measures (e.g. `Active Locations` counts locations with sales) instead of by relationship direction.

**Filter propagation in practice:**
`Slicer: Department = Toys` → filters `DIM_ITEM` → through `ITEM_KY` filters `FCT_SALES` → every measure that sums `FCT_SALES` shows only Toys. The same slicer does **not** filter `DIM_LOCN` directly — only through the fact table's remaining rows.

### 4.3 The `_Measures` table

A **measure-only table**: an empty table (underscore prefix puts it at the top of the field list) whose only job is to hold all measures. Benefits: one place to find KPIs, no confusion about "which table does this measure belong to", relationships unaffected. Measures belong to a *home table* only for display; DAX does not care.

### 4.4 Column hygiene

- Keys (`*_KY`) and technical columns are **hidden**.
- Summarisation: numeric columns that should never be summed by drag-and-drop (IDs) are `summarizeBy: none`.
- Date columns are typed as `dateTime`/`date`; `DIM_DAY` has `dataCategory: Time` and `CALENDAR_DT` is the **key** (`isKey`), i.e. it is marked as the **date table** so Power BI knows it is a complete, gapless calendar.
- **Sort-by-column** is used wherever alphabetical order is wrong (see §5.4).

### 4.5 The auto date/time tables (`LocalDateTable_…`)

Power BI's default "Auto date/time" creates a hidden date table per date column. Our model has some (e.g. for `SALE_DT`). They are harmless but add size. Best practice for a mature model is to **turn the option off** (*File → Options → Current file → Data load → Time intelligence*) and rely only on `DIM_DAY`. Never use those hidden tables in measures — everything time-related in this report uses `DIM_DAY`.

---

## 5. Calculated columns, calculated table, hierarchies, sort order

### 5.1 Calculated columns vs measures (decide every time)

| | Calculated column | Measure |
|---|---|---|
| When is it calculated? | At **refresh**, once per row | At **query time**, per visual cell |
| Stored? | Yes — uses memory | No |
| Row context | Yes (implicit) | No (needs iterator or `CALCULATE`) |
| Reacts to slicers? | No | Yes |
| Use for | Labels, categories, sort keys, attributes you slice by | Anything you aggregate (sums, ratios, YoY) |

**Rule:** if you need to put it on rows/axis/slicer → column. If it is a number that changes with filters → measure. All columns below exist because a visual needs them as an **axis, row label, slicer or sort key**.

### 5.2 `DIM_DAY` calculated columns

| Column | Idea | Typical value |
|---|---|---|
| `Year Quarter` | Text label of the quarter | `2026 Q4` |
| `Year Quarter Sort` | Numeric sort key = year × 10 + quarter | `20264` |
| `Month Label` | Month name + year | `<MONTH_NM> 2026` (e.g. `October 2026`, whatever the warehouse's `MONTH_NM` holds) |
| `Month Sort` (hidden) | year × 100 + month number, for chronological order | `202610` |
| `Week Label` | `"W"` + 2-digit week number + year | `W41 2026` |
| `Week Sort` (hidden) | year × 100 + week number | `202641` |
| `Quarter Start` | First day of the quarter | `2026-10-01` |
| `Quarter End` | Last day of the quarter | `2026-12-31` |
| `Day Of Quarter` | Which day (1–92) within its quarter | Oct 1 → `1`, Dec 31 → `92` |

The **real** definitions (all use the warehouse columns `YEAR_NUM`, `QUARTER_NUM`, `MONTH_NUM`, `MONTH_NM`, `WEEK_OF_YEAR_NUM`):

```dax
Year Quarter      = DIM_DAY[YEAR_NUM] & " Q" & DIM_DAY[QUARTER_NUM]
Year Quarter Sort = DIM_DAY[YEAR_NUM] * 10 + DIM_DAY[QUARTER_NUM]
Month Label       = DIM_DAY[MONTH_NM] & " " & DIM_DAY[YEAR_NUM]
Month Sort        = DIM_DAY[YEAR_NUM] * 100 + DIM_DAY[MONTH_NUM]
Week Label        = "W" & FORMAT ( DIM_DAY[WEEK_OF_YEAR_NUM], "00" ) & " " & DIM_DAY[YEAR_NUM]
Week Sort         = DIM_DAY[YEAR_NUM] * 100 + DIM_DAY[WEEK_OF_YEAR_NUM]

Quarter Start =
DATE ( DIM_DAY[YEAR_NUM], ( DIM_DAY[QUARTER_NUM] - 1 ) * 3 + 1, 1 )
-- Q1 → month 1, Q2 → 4, Q3 → 7, Q4 → 10

Quarter End =
EOMONTH ( DATE ( DIM_DAY[YEAR_NUM], DIM_DAY[QUARTER_NUM] * 3, 1 ), 0 )
-- first day of the quarter's last month → EOMONTH(…,0) = that month's last day

Day Of Quarter =
DATEDIFF ( [Quarter Start], DIM_DAY[CALENDAR_DT], DAY ) + 1
-- DATEDIFF is 0 on day 1, so +1 gives 1-based numbering
```

Note that each of these is a **calculated column**, so the expression is evaluated once per calendar day (row context) at refresh. `Quarter Start` / `Quarter End` are formatted `yyyy-mm-dd`.

| Function | What it does |
|---|---|
| `DATE(y, m, d)` | Builds a date. |
| `EOMONTH(date, 0)` | End of the month `0` months away from `date`. |
| `DATEDIFF(start, end, DAY)` | Whole days between two dates. |
| `FORMAT(value, "00")` | Converts to text with a pattern (pads week 5 → `05`). |

> **Why `Year Quarter Sort` is year × 10 + quarter:** it keeps quarters in order across years (`20254 < 20261`) and lets us do arithmetic: `QUOTIENT(sort,10)*4 + MOD(sort,10)` turns any quarter into a running **quarter index** (used by `Is Prior Two Quarters`).

> **Week caveat:** `Week Label`/`Week Sort` combine the **calendar** `YEAR_NUM` with the warehouse's `WEEK_OF_YEAR_NUM`. If the warehouse uses ISO weeks, days like 29–31 Dec can carry week 1 (e.g. `W01 2026` sorting *before* `W52 2026`), and 1–3 Jan can carry week 52/53 of the previous year. Always sanity-check week rows around New Year before presenting.

### 5.3 The calculated table `Slicer Quarter`

A **calculated table** is a table defined by a DAX expression, evaluated at refresh. This one produces the list of quarters shown in the Quarter dropdown:

```dax
Slicer Quarter =
VAR _lastSale   = CALCULATE ( MAX ( FCT_SALES[SALE_DT] ) )
VAR _lastQSort  =
    CALCULATE (
        MAX ( DIM_DAY[Year Quarter Sort] ),
        TREATAS ( { _lastSale }, DIM_DAY[CALENDAR_DT] )
    )
RETURN
    SUMMARIZE (
        FILTER ( DIM_DAY, DIM_DAY[Year Quarter Sort] <= _lastQSort ),
        DIM_DAY[Year Quarter],
        DIM_DAY[Year Quarter Sort]
    )
```

Line by line:

1. `_lastSale` — the latest sale date in the whole fact table (no filters exist at refresh).
2. `_lastQSort` — the quarter sort key of the calendar day equal to `_lastSale`. `TREATAS({_lastSale}, DIM_DAY[CALENDAR_DT])` says "treat this one-value table as a filter on `CALENDAR_DT`".
3. `FILTER(DIM_DAY, … <= _lastQSort)` — keep only days up to and including the last trading quarter. No future (empty) quarters appear in the dropdown.
4. `SUMMARIZE(…, Year Quarter, Year Quarter Sort)` — collapse the days into **one row per quarter**.

**It is dynamic:** after each data refresh the table is rebuilt, so when the first sale of a new quarter lands the new quarter appears automatically. Nothing is hard-coded.

Then we mark `Year Quarter` as **Sort by column → `Year Quarter Sort`** so the list reads `2023 Q1 … 2026 Q4` not alphabetically.

**It has no relationships — on purpose.** See §7.4.

### 5.4 Sort-by-column

Text labels sort alphabetically (`April` before `January`). Setting *Sort by column* binds a text column to a numeric sort key. Without it, the matrix would show months in the wrong order. Used for: `Year Quarter` ← `Year Quarter Sort` (on both `DIM_DAY` and `Slicer Quarter`), `Month Label` ← `Month Sort`, `Week Label` ← `Week Sort`. The sort-key columns are hidden.

### 5.5 Hierarchies

A **hierarchy** is a named drill path stored in the model. `DIM_DAY` has two:

| Hierarchy | Levels |
|---|---|
| `Calendar` | `YEAR_NUM` → `QUARTER_NUM` → `MONTH_NM` → `CALENDAR_DT` (the plain warehouse calendar) |
| `Trading Calendar` | `Year Quarter` → `Month Label` → `Week Label` → `CALENDAR_DT` (**the one the matrices use**: Quarter → Month → Week → Day) |

The other dimensions have one each: `DIM_ITEM` **Product** (Department → Category → Subcategory → Item name) and `DIM_LOCN` **Location** (Division → Region → City → Location name).

Hierarchies let the matrix expand/collapse. In the report, `drillFilterOtherVisuals` is **true** (default) — drilling in one visual can filter others; interactions in §12 tune this.

(The report slicers use the individual flattened columns — Department, Category, Division, Region — not the hierarchies.)

---

## 6. Basic Power BI / DAX concepts used

### 6.1 Measure vs column vs implicit aggregation

- **Implicit measure:** dragging a numeric column onto a visual makes Power BI sum it silently. Fragile. We use **explicit measures** everywhere.
- **Explicit measure:** `Net Sales = SUM(FCT_SALES[NET_SALES_AMT])`. Named, formatted, reusable, referenced by other measures.
- Measures can call other measures (`ABV = DIVIDE([Net Sales], [Transactioncount])`) — this is the **layering** principle: write each base number once, build everything on top.

### 6.2 Filter context (the single most important idea)

Every cell in a visual is evaluated in a **filter context** — the set of filters active *for that cell*. Sources of filters:

1. Slicers
2. Row/column headers of the visual (e.g. the matrix row "Oct 2026")
3. Page/report/visual-level filters
4. Cross-highlighting from other visuals
5. Filters inside the measure itself (`CALCULATE`)

Example: the cell `Net Sales` in matrix row *"Oct 2026"*, with Department slicer = *Toys* has filter context `{Month Label = Oct 2026, Department = Toys, Quarter via our TREATAS…}`. `SUM(NET_SALES_AMT)` sums only the fact rows that survive all those filters.

### 6.3 Core functions in plain English

| Function | Meaning |
|---|---|
| `SUM(col)` | Add the column over the rows visible in the current filter context. |
| `DISTINCTCOUNT(col)` | Count different values. Used for transactions (a transaction has many lines). |
| `COUNTROWS(table)` | How many rows survive. |
| `MAX / MIN(col)` | Largest/smallest visible value. |
| `DIVIDE(a, b)` | Safe division. Returns BLANK (or an alternate result) instead of an error when `b` is 0 or BLANK. |
| `IF`, `ISBLANK`, `BLANK()` | Branching and missing values. |
| `SELECTEDVALUE(col, alt)` | The single selected value in `col`, or `alt`/BLANK if zero or several values are visible. |
| `VAR … RETURN` | Name an intermediate value; evaluated once, in the context where it's defined. |
| `FORMAT`, `UNICHAR` | Convert numbers to text; produce symbols (▲ = 9650, ▼ = 9660). |
| `&` | Text concatenation. |

### 6.4 BLANK is not zero

`BLANK()` means "no value". Visuals **hide** rows whose measures are all BLANK, and a line chart **does not draw** BLANK points. We use this deliberately:

- YoY for the first year of data is BLANK (there is no prior year) — not 0%, which would be a lie.
- Running-total lines are BLANK after the last sale date so lines stop instead of going flat.

### 6.5 Formatting and display

Number formats, units (thousands/millions), and font colours are set per field/visual — they do not change values. Conditional-format colours are covered in §12.3.

### 6.6 Slicers, cards, matrices — which job each does

| Visual | Job |
|---|---|
| **Slicer** | Let the user set filter context. |
| **Card (new card visual)** | Show one headline number + reference label. |
| **Matrix** | Pivot table: row hierarchy, many measures as columns, expandable. |
| **Line chart** | Trend over an ordered axis; here: two lines (CY vs PY). |
| **Table** | Flat list of rows with measures. |

---

## 7. Hard Power BI / DAX concepts used

### 7.1 Row context vs filter context

- **Filter context** — *which rows are visible?* (set by slicers, visuals, CALCULATE).
- **Row context** — *which single row am I standing on?* Created by calculated columns and by iterators (`FILTER`, `SUMX`, `ADDCOLUMNS`).

Calculated column `Day Of Quarter` has a row context (it refers to `[CALENDAR_DT]` of "this row"). A measure has **no** row context unless you create one.

### 7.2 `CALCULATE` — the engine

```dax
CALCULATE( <expression>, <filter1>, <filter2>, … )
```

Order of events:
1. Take the **current filter context**.
2. Apply each filter argument — **modifying** it (adds or *replaces* filters on those columns).
3. Evaluate the expression in the new context.

Filter arguments can be: a boolean (`DIM_DAY[Year] = 2026`, shorthand for `FILTER(ALL(col), …)`), a table (`TREATAS(…)`, `FILTER(…)`), or a modifier (`REMOVEFILTERS`, `ALL`, `KEEPFILTERS`).

Everything clever in this report is `CALCULATE` bending the filter context.

### 7.3 `REMOVEFILTERS`, `ALL`, `VALUES`

| Function | Behaviour | Where used |
|---|---|---|
| `REMOVEFILTERS()` (no args) | Removes **every** filter in the model — used inside `CALCULATE` only. | `First Sale Date`, `Last Sale Date`: "global" min/max of sale dates regardless of slicers. |
| `REMOVEFILTERS(DIM_DAY)` | Clears all filters on the calendar table. | `PY Net Sales`: the CY dates are removed then replaced by shifted PY dates. |
| `ALL(col or table)` | Returns the full column/table ignoring filters; as a `CALCULATE` argument it clears filters. | `RT …`: scan the whole calendar to find day-of-quarter rows. |
| `VALUES(col)` | The distinct values **currently visible** (respects filters). | `PY …`: the days present in the cell; `LFL`: the locations present. |

`ALL` vs `VALUES` is the classic pair: *"all possible"* vs *"currently visible"*.

### 7.4 Disconnected table + `TREATAS` (virtual relationship)

**Problem:** the visual cards must show data for the **selected quarter**. If `Slicer Quarter` had a relationship to `DIM_DAY`, the slicer would filter the calendar directly — that works for CY — but the PY measure must *replace* the calendar filter with shifted dates, and the *prior-two-quarters* matrix must show **other** quarters than the one selected. A real relationship would fight us.

**Solution:**
1. Keep `Slicer Quarter` **disconnected** (the slicer filters only that table).
2. Read the pick with `SELECTEDVALUE('Slicer Quarter'[Year Quarter])`.
3. Apply it manually where we want it:

```dax
CALCULATE ( [Net Sales], TREATAS ( { _q }, DIM_DAY[Year Quarter] ) )
```

`TREATAS(table, col)` takes the values of a table (here one value, `"2026 Q4"`) and **applies them as a filter on another column** — a *virtual relationship* created on the fly. `{ _q }` is a one-row, one-column **table constructor**.

Why this is powerful: *we* decide which measures obey the slicer. Cards obey it (via `… Sel` measures); the "prior two quarters" matrix uses it to compute *relative* quarters instead.

### 7.5 Context transition

Inside an iterator, when you reference a **measure** (or wrap an expression in `CALCULATE`), the current **row** is converted into **filters**. Example (from LFL):

```dax
FILTER( VALUES(DIM_LOCN[LOCN_ID]), [Net Sales] > 0 && [PY Net Sales] > 0 )
```

`FILTER` iterates locations. For each location row, `[Net Sales]` is evaluated with the filter "LOCN_ID = this location" (the row became a filter) — so it returns *that location's* sales. That's how one expression can test every location individually.

### 7.6 Iterators and table functions

| Function | Role |
|---|---|
| `FILTER(table, condition)` | Returns the rows where the condition is true (row-by-row). |
| `SELECTCOLUMNS(table, "Name", expr, …)` | Returns a table with only the columns/expressions you name; used to **shift** dates by −364. |
| `SUMMARIZE(table, cols…)` | Group-by: one row per distinct combination. |
| Table constructor `{ v1, v2 }` | Inline one-column table. |

### 7.7 Why the prior year is "date − 364", not "− 1 year"

Retail compares **like days**: a Saturday against a Saturday. 364 days = exactly 52 weeks, so weekday is preserved. Using `DATEADD(…, -1, YEAR)` shifts a Saturday to a Friday or Sunday and mismatches weekends (where most sales happen).

Trade-offs you must understand:
- The shift accumulates **one day per year** (two in leap years), so after a few years the calendar-date alignment drifts (e.g. **2024 Q1's prior year is not exactly 2023 Q1**: `2024-01-01 − 364 = 2023-01-02`; leap day 29 Feb 2024 pushes it another day). This is by design — 52-week retail calendars accept it (and typically add a 53rd week every 5–6 years).
- Our `PY` measures are **date-based**, so any filter on `DIM_DAY` (month, week, quarter, single day) works.

### 7.8 The "head-to-head" principle

If today the quarter is only 40 days old, comparing 40 days of this year with a **full** 92 days of last year makes every YoY look terrible. So PY measures only include shifted dates that correspond to CY dates **that have already traded**: `CALENDAR_DT <= Last Sale Date`. That is *QTD vs same-days-PYTD*, a fair, like-for-like time window.

### 7.9 The first-year guard

Without history, `PY = 0`, and `YoY = CY − 0 = CY` which paints every 2023 row as "+∞ %" growth. We guard: if the earliest visible day minus 364 is before the **first sale date in data**, the PY measures return **BLANK**, and all YoY measures return BLANK when PY is BLANK. 2023 therefore shows PY/YoY empty — correct.

### 7.10 `SELECTEDVALUE` and the "single selection" contract

`SELECTEDVALUE` only returns a value when **exactly one** value is visible. Our design relies on this contract: the Quarter slicer is **strict single-select** with "Select all" disabled, so `SELECTEDVALUE('Slicer Quarter'[Year Quarter])` is always one quarter. If you ever allow multi-select, `SELECTEDVALUE` returns BLANK and the `… Sel` measures fall back to their `ISBLANK` branch.

### 7.11 Conditional formatting by measure (and why hierarchies need special selectors)

In a matrix, a font colour can come from a rule on a measure. In the PBIR JSON the rule selects which cells it paints with:

```json
"selector": {
  "data": [ { "dataViewWildcard": { "matchingOption": 0 } } ],
  "metadata": "_Measures.YoY % Net Sales",
  "hierarchyMatching": 1
}
```

- `matchingOption: 0` = **identities + totals** — apply to leaf rows **and** subtotal/total rows.
- `hierarchyMatching: 1` = apply to **all levels** of the row hierarchy (Quarter, Month, Week), not just the deepest.

Without both, only the lowest level got coloured. (Lesson in §13.)

### 7.12 Visual interactions

Selecting a value in one visual normally filters or highlights the others. *Edit interactions* lets you set each target to **Filter**, **Highlight** or **None**. In PBIR this is `visualInteractions` on the page: `"type": "NoFilter"` means "this source does not affect that target"; `"DataFilter"` means filter. We use `NoFilter` to stop slicers from filtering each other and from re-filtering decorative/header shapes.

### 7.13 `valueFilterBehavior` and slicer defaults

Slicers have a saved default selection (`filter` in `general`). **Desktop rewrites this on Save** to whatever is selected at that moment. So always leave the Quarter slicer on the intended default *before* saving, or the next opener sees a different default (see §13).

---

## 8. Measure catalogue

Notation: `CY` = current year (the filter context as selected), `PY` = prior year (same days −364).
Each family below states **what it means**, **how it is calculated** and **why it is written that way**.

### 8.1 Family A — Base measures (the foundation)

All other measures are built from these. They contain no time logic.

| Measure | DAX | Meaning |
|---|---|---|
| `Net Sales` | `SUM(FCT_SALES[NET_SALES_AMT])` | Money actually earned after discounts. The primary KPI. (`NET_SALES_AMT` is pre-computed in Gold.) |
| `Gross Sales` | `SUM(FCT_SALES[SALES_AMT])` | Value at list price **before** discount. |
| `Discount` | `SUM(FCT_SALES[DISCOUNT_AMT])` | Money given away in discounts. |
| `Units` | `SUM(FCT_SALES[SOLD_QTY])` | Quantity of items sold. |
| `Transactioncount` | `DISTINCTCOUNT(FCT_SALES[TRANSACTION_ID])` | Number of customer baskets/receipts. Distinct, because each basket has several lines (rows). |

**Why `DISTINCTCOUNT` and not `COUNTROWS`?** `COUNTROWS(FCT_SALES)` counts **lines**. A basket with 5 items would be counted 5×. The business concept "transaction" = one receipt = distinct `TRANSACTION_ID`.

### 8.2 Family B — Ratios (derived KPIs)

| Measure | DAX | Meaning | Interpretation |
|---|---|---|---|
| `ABV` | `DIVIDE([Net Sales],[Transactioncount])` | **Average Basket Value** — money per receipt. | Higher = customers spend more per visit. |
| `UPT` | `DIVIDE([Units],[Transactioncount])` | **Units Per Transaction** — items per receipt. | Higher = more items per basket (cross-sell). |
| `ASP` | `DIVIDE([Net Sales],[Units])` | **Average Selling Price** — money per unit. | Falls with heavy discounting or mix shift to cheap items. |
| `Discount %` | `DIVIDE([Discount],[Gross Sales])` | Share of list value given away. | Higher = more promotional. |
| `Contribution %` | `DIVIDE([Net Sales], CALCULATE([Net Sales], REMOVEFILTERS(DIM_ITEM), REMOVEFILTERS(DIM_LOCN)))` | This row's share of sales vs total over **all items & locations** (still respects the calendar). | Mix / importance. |
| `Active Locations` | `COUNTROWS(FILTER(VALUES(DIM_LOCN[LOCN_ID]), [Net Sales] <> 0))` | Number of locations that actually sold something. | Network activity. Counted by **business** key to avoid SCD2 duplicates. |
| `Sales per Location` | `DIVIDE([Net Sales],[Active Locations])` | Average sales per trading location. | Productivity. |

**Key principle: ratios are measures, never averaged.** If you averaged each store's ABV you'd get the wrong answer (a small store would count as much as a big one). Always compute **sum / sum**, which is what `DIVIDE([Net Sales],[Transactioncount])` does at every level (row, subtotal, grand total) automatically.

**Why `DIVIDE`?** `a / b` errors on zero in some contexts and returns `Infinity`/`NaN` in others. `DIVIDE(a,b)` returns BLANK on zero/blank denominators — safe for empty weeks.

### 8.3 Family C — Date anchors

| Measure | DAX | Meaning |
|---|---|---|
| `First Sale Date` | `CALCULATE(MIN(FCT_SALES[SALE_DT]), REMOVEFILTERS())` | Earliest date with any sale in the data, **ignoring all slicers**. |
| `Last Sale Date` | `CALCULATE(MAX(FCT_SALES[SALE_DT]), REMOVEFILTERS())` | Latest date with any sale, ignoring all slicers. |

These are "data-edge" anchors. The PY logic needs them to know (a) where history starts (first-year guard) and (b) where trading stops (head-to-head cap). `REMOVEFILTERS()` is essential: without it a Department slicer could change the "last sale date", producing inconsistent comparison windows between visuals.

### 8.4 Family D — Prior-year (PY) measures

All six share one pattern. Understand `PY Net Sales` and you understand them all.

```dax
PY Net Sales =
VAR _last     = [Last Sale Date]
VAR _first    = [First Sale Date]
VAR _cy_start = MIN ( DIM_DAY[CALENDAR_DT] )
VAR _py       =
    SELECTCOLUMNS (
        FILTER ( VALUES ( DIM_DAY[CALENDAR_DT] ), DIM_DAY[CALENDAR_DT] <= _last ),
        "PY Date", DIM_DAY[CALENDAR_DT] - 364
    )
RETURN
    IF (
        _cy_start - 364 < _first,
        BLANK (),
        CALCULATE (
            [Net Sales],
            REMOVEFILTERS ( DIM_DAY ),
            TREATAS ( _py, DIM_DAY[CALENDAR_DT] )
        )
    )
```

Step by step (imagine the cell is **Week 3 of 2026 Q4**):

| Step | What happens |
|---|---|
| `_last`, `_first` | Global data edges. |
| `_cy_start` | Earliest calendar date visible in this cell (the Monday of that week). |
| `VALUES(DIM_DAY[CALENDAR_DT])` | The 7 days of that week. |
| `FILTER(… <= _last)` | Drop days beyond the last sale (head-to-head). |
| `SELECTCOLUMNS(… , "PY Date", date − 364)` | Build a one-column table of the 7 corresponding dates one 52-week cycle earlier. |
| `IF(_cy_start − 364 < _first, BLANK(), …)` | If PY would start before history begins → BLANK (first-year guard). |
| `REMOVEFILTERS(DIM_DAY)` | Throw away the CY calendar filter. |
| `TREATAS(_py, DIM_DAY[CALENDAR_DT])` | Apply the PY dates as the new calendar filter. |
| `[Net Sales]` | Evaluated with *PY days* + all other filters (department, location, …) intact. |

**Important property:** every non-calendar filter (Department, Region, etc.) is **kept**, so the PY comparison is automatically like-for-like on item/location selections.

The other five:

| Measure | Replaces `[Net Sales]` with | Meaning |
|---|---|---|
| `PY Units` | `[Units]` | Units in the same days last year |
| `PY Transactioncount` | `[Transactioncount]` | Baskets in the same days last year |
| `PY ABV` | `[ABV]` | ABV in PY window (sum/sum computed inside PY context) |
| `PY UPT` | `[UPT]` | UPT in PY window |
| `PY Discount %` | `[Discount %]` | Discount rate in PY window |

> Notice `PY ABV` calls `[ABV]` inside the PY filter — the ratio is *recomputed* with PY numerator and denominator. It is **not** `PY Net Sales / PY Transactions` assembled separately (although it would be equal).

### 8.5 Family E — YoY (difference) measures

```dax
YoY Net Sales = VAR _py = [PY Net Sales] RETURN IF ( ISBLANK ( _py ), BLANK (), [Net Sales] - _py )
```

| Measure | Formula (concept) | Unit |
|---|---|---|
| `YoY Net Sales` | `Net Sales − PY Net Sales` | currency |
| `YoY Units` | `Units − PY Units` | units |
| `YoY Transactioncount` | `Transactions − PY Transactions` | count |
| `YoY ABV` | `ABV − PY ABV` | currency |
| `YoY UPT` | `UPT − PY UPT` | units per basket |
| `YoY Discount %` | `Discount % − PY Discount %` | **percentage points** — stored as a fraction (0.013 = 1.3 pts) |
| `YoY % Net Sales` | `DIVIDE([YoY Net Sales],[PY Net Sales])` | % growth |
| `YoY % Units` | `DIVIDE([YoY Units],[PY Units])` | % growth |
| `YoY % Transactioncount` | `DIVIDE([YoY Transactioncount],[PY Transactioncount])` | % growth |
| `YoY % ABV` | `DIVIDE([YoY ABV],[PY ABV])` | % growth |
| `YoY % UPT` | `DIVIDE([YoY UPT],[PY UPT])` | % growth |

Why the `IF(ISBLANK(PY), BLANK(), …)` wrapper? See §7.9 — in the first year it prevents `CY − 0`.

**% vs points — the Discount % subtlety.** Discount % is already a percentage. If last year it was 12.0% and this year it is 14.0%:
- change in **percentage points** = 14.0 − 12.0 = **+2.0 pts**;
- relative change = 2.0 / 12.0 = **+16.7%**.
Confusing the two misleads readers, so for Discount % we show the difference in **points** (`YoY Discount %`). The raw value is a fraction (+0.02), so the label measure multiplies by 100: `FORMAT(ABS(v) * 100, "0.00") & " pts YoY"` → `▲ 2.00 pts YoY`.

Note two small details in `YoY Label Discount %`: the arrow is picked from the sign of `v`, but `ABS(v)` is displayed, so the number never shows a minus — the ▲/▼ carries the direction.

### 8.6 Family F — Running-total (RT) measures (Page 2)

**Idea:** at each *day of the quarter* (1, 2, 3 …) show the **cumulative** total from day 1 up to that day — current quarter vs the same days a year earlier — so the viewer sees whether we are *ahead or behind pace*.

```dax
RT Net Sales =
VAR _q     = SELECTEDVALUE ( 'Slicer Quarter'[Year Quarter] )
VAR _day   = MAX ( DIM_DAY[Day Of Quarter] )
VAR _last  = [Last Sale Date]
VAR _date  =
    CALCULATE (
        MIN ( DIM_DAY[CALENDAR_DT] ),
        FILTER ( ALL ( DIM_DAY ),
                 DIM_DAY[Year Quarter] = _q && DIM_DAY[Day Of Quarter] = _day )
    )
RETURN
    IF (
        ISBLANK ( _q ) || ISBLANK ( _date ) || _date > _last,
        BLANK (),
        CALCULATE (
            [Net Sales],
            FILTER ( ALL ( DIM_DAY ),
                     DIM_DAY[Year Quarter] = _q && DIM_DAY[Day Of Quarter] <= _day )
        )
    )
```

| Part | Why |
|---|---|
| `_q` | The selected quarter from the disconnected slicer. |
| `_day` | The x-axis point (a day-of-quarter number) in this cell. The axis is `Day Of Quarter`, which is *the same number for every quarter* — day 5 exists in all 12 quarters. |
| `_date` | The **actual calendar date** of that day-number inside the selected quarter. |
| `_date > _last → BLANK` | Stop the line at the last trading day (no flat tail). |
| `FILTER(ALL(DIM_DAY), …<= _day)` | A *cumulative* window: every day of the selected quarter from day 1 up to `_day`. `ALL` removes the axis filter first — that's what makes a running total possible (the axis normally limits each point to one day). |

`RT PY Net Sales` is identical except the aggregated expression is `[PY Net Sales]`. It evaluates PY inside the cumulative window: the visible dates are days 1…_day of the selected quarter, shifted back 364 days by the PY logic. `RT Units` / `RT PY Units` swap in `[Units]`/`[PY Units]`.

| Measure | Meaning |
|---|---|
| `RT Net Sales` | Cumulative Net Sales, selected quarter, up to this day. |
| `RT PY Net Sales` | Cumulative Net Sales for the matching days one year earlier. |
| `RT Units` | Cumulative units, selected quarter. |
| `RT PY Units` | Cumulative units for matching PY days. |
| `YoY RT Net Sales` | `RT Net Sales − RT PY Net Sales` (BLANK if PY blank) |
| `YoY RT Units` | `RT Units − RT PY Units` |
| `YoY % RT Net Sales` | `DIVIDE(YoY RT Net Sales, RT PY Net Sales)` |
| `YoY % RT Units` | `DIVIDE(YoY RT Units, RT PY Units)` |

**Why the line measures do not use `Is Selected Quarter`:** that measure compares the row's quarter to the slicer. On a Day-of-Quarter axis, a single point contains days from *every* quarter, so `SELECTEDVALUE(DIM_DAY[Year Quarter])` is BLANK → the filter would blank every point. The RT measures already restrict to the selected quarter through `_q`, so no visual filter is needed. (Bug history in §13.)

### 8.7 Family G — LFL (Like-For-Like) measures

**LFL** = compare only locations that traded in **both** periods, removing the effect of new openings and closures, which would otherwise inflate or deflate growth.

```dax
LFL Net Sales =
VAR _both = FILTER ( VALUES ( DIM_LOCN[LOCN_ID] ),
                     [Net Sales] > 0 && [PY Net Sales] > 0 )
RETURN CALCULATE ( [Net Sales], _both )

LFL PY Net Sales =
VAR _both = FILTER ( VALUES ( DIM_LOCN[LOCN_ID] ),
                     [Net Sales] > 0 && [PY Net Sales] > 0 )
RETURN CALCULATE ( [PY Net Sales], _both )

LFL YoY % = DIVIDE ( [LFL Net Sales] - [LFL PY Net Sales], [LFL PY Net Sales] )
```

How it works:
1. `VALUES(DIM_LOCN[LOCN_ID])` — locations visible in the cell.
2. `FILTER(… [Net Sales] > 0 && [PY Net Sales] > 0)` — **context transition** (§7.5): each location is tested separately; keep only those with sales in both CY and PY.
3. `CALCULATE([Net Sales], _both)` — evaluate sales with the location filter **replaced** by the survivors.

Result: **total growth** includes new stores; **LFL growth** shows underlying performance of mature stores.

### 8.8 Family H — The `… Sel` measures (cards respect the Quarter slicer)

**The problem:** the Quarter slicer is disconnected, so a plain `[Net Sales]` card ignores it (it shows all of history, and its PY is meaningless). We need a version that *reads the slicer and applies it*.

```dax
Net Sales Sel =
VAR _q = SELECTEDVALUE ( 'Slicer Quarter'[Year Quarter] )
RETURN
    IF (
        ISBLANK ( _q ),
        [Net Sales],
        CALCULATE ( [Net Sales], TREATAS ( { _q }, DIM_DAY[Year Quarter] ) )
    )
```

| Measure | Meaning |
|---|---|
| `Net Sales Sel` | Net Sales for the selected quarter. |
| `Units Sel` | Units for the selected quarter. |
| `Transactioncount Sel` | Transactions for the selected quarter. |
| `ABV Sel` | ABV for the selected quarter. |
| `Discount % Sel` | Discount % for the selected quarter. |
| `YoY % Net Sales Sel` | QTD growth % for the selected quarter vs PY. |
| `YoY % Units Sel` | same for Units |
| `YoY % Transactioncount Sel` | same for transactions |
| `YoY % ABV Sel` | same for ABV |
| `YoY Discount % Sel` | Discount % change in points for the selected quarter |

The YoY `Sel` measures have an additional branch for the "nothing selected" case:

```dax
YoY % Net Sales Sel =
VAR _q = SELECTEDVALUE ( 'Slicer Quarter'[Year Quarter] )
VAR _fairStart = [First Sale Date] + 364
RETURN
IF (
    ISBLANK ( _q ),
    CALCULATE ( [YoY % Net Sales],
        FILTER ( ALL ( DIM_DAY[CALENDAR_DT] ),
                 DIM_DAY[CALENDAR_DT] >= _fairStart && DIM_DAY[CALENDAR_DT] <= [Last Sale Date] ) ),
    CALCULATE ( [YoY % Net Sales], TREATAS ( { _q }, DIM_DAY[Year Quarter] ) )
)
```

- **Quarter selected (normal case):** apply the quarter and take the YoY% measure.
- **Nothing selected (only theoretical, because the slicer is strict single-select):** compare only the window where a PY exists (`first sale + 364` → `last sale`) so the number isn't polluted by the first year.

### 8.9 Family I — Label measures (text shown on the cards)

```dax
YoY Label Net Sales =
VAR v = [YoY % Net Sales Sel]
RETURN
    IF ( ISBLANK ( v ), BLANK (),
         IF ( v >= 0, UNICHAR ( 9650 ), UNICHAR ( 9660 ) )
         & " " & FORMAT ( v, "0.00%" ) & " YoY" )
```

Output: `▲ 4.82% YoY` or `▼ 1.20% YoY`.

| Measure | Display |
|---|---|
| `YoY Label Net Sales` | `▲/▼ x.xx% YoY` |
| `YoY Label Units` | same, for Units |
| `YoY Label Transactioncount` | same, for transactions |
| `YoY Label ABV` | same, for ABV |
| `YoY Label Discount %` | `▲/▼ x.xx pts YoY` (points, built from the Discount points measure) |

**Why text measures?** The new card visual's **reference label** can show any field. We feed it a pre-formatted string so arrow + number + "YoY" sit together. **Colour** is *not* in the text — it comes from a conditional-format rule on the numeric `YoY … Sel` measure (green if ≥ 0, red if < 0; inverted for Discount %, where *up* is bad).

### 8.10 Family J — Row selectors for tables

These are **filter measures** that return `1` (keep) or `0` (hide). Used as a **visual-level filter** (`Is … = 1`).

```dax
Is Selected Quarter =
VAR _sel  = SELECTEDVALUE ( 'Slicer Quarter'[Year Quarter] )
VAR _this = SELECTEDVALUE ( DIM_DAY[Year Quarter] )
RETURN IF ( ISBLANK ( _sel ), 1, IF ( NOT ISBLANK ( _this ) && _this = _sel, 1, 0 ) )
```

| Measure | Logic | Used on |
|---|---|---|
| `Is Selected Quarter` | 1 when the row's quarter equals the slicer pick (or no pick). | Matrix A (shows only the selected quarter and its months/weeks) |
| `Is Prior Two Quarters` | Converts both quarters into an index `QUOTIENT(sort,10)*4 + MOD(sort,10)` and returns 1 when `this ≥ selected − 2` and `this < selected`. | Matrix B (two quarters before the selection) |

Example: selection `2026 Q4` → index = 2026×4+4 = **8108**. Row `2026 Q3` = 8107 ✔, `2026 Q2` = 8106 ✔, `2026 Q1` = 8105 ✘, `2026 Q4` itself = 8108 ✘ (strictly less).

**Why a measure as a filter?** The matrix needs rows that depend on a **slicer pick that is not connected to the calendar**. A measure-based visual filter can evaluate that relationship at runtime.

### 8.11 Family K — Header text

| Measure | Meaning |
|---|---|
| `Selected Quarter Label` | `SELECTEDVALUE('Slicer Quarter'[Year Quarter], "All quarters")` — the picked quarter, or the text "All quarters" if none/many. |
| `Selected Quarter Dates` | `CALCULATE(MIN(DIM_DAY[CALENDAR_DT]), DIM_DAY[Year Quarter] = _q) & " – " & CALCULATE(MAX(…))` — first and last calendar date of the quarter (BLANK if no single quarter). |
| `Header Subtitle` | `"Quarter to date \| Selected quarter: " & [Selected Quarter Label] & " \| " & [Selected Quarter Dates]` — the subtitle line under the report title. |

The subtitle updates when the slicer changes, so the report always says *which* quarter and *which dates* you are looking at (QTD reports are meaningless without that). When a date is joined to text with `&`, DAX converts it using the model culture (`en-US`) default date format; to force ISO text wrap the dates in `FORMAT(date, "yyyy-mm-dd")`. Note that the dates show the quarter's **full** calendar span, whereas the numbers stop at the last sale date.

### 8.12 Measure dependency tree (read bottom-up)

```
Net Sales ─┬─ ABV ─┬─ PY ABV ──── YoY ABV ──── YoY % ABV ─── YoY % ABV Sel ─── YoY Label ABV
Units ─────┤       │
Transactions        └─ …
Discount ──┴─ Discount % ─ PY Discount % ─ YoY Discount % ─ YoY Discount % Sel ─ YoY Label Discount %

First/Last Sale Date ─┐
                      ├─► PY Net Sales ─► YoY Net Sales ─► YoY % Net Sales ─► …Sel ─► YoY Label Net Sales
Net Sales ────────────┘                    └─► LFL Net Sales / LFL PY / LFL YoY %
                                           └─► RT PY Net Sales ─► YoY RT ─► YoY % RT
Slicer Quarter ─► Net Sales Sel, Is Selected Quarter, Is Prior Two Quarters, RT …
```

Layering rule: *change a base measure once, everything above it updates.*

---

## 9. How the pieces fit — worked examples

### 9.1 What happens when the user picks "2026 Q4"

1. The slicer filters **only** `Slicer Quarter` → `SELECTEDVALUE` now returns `"2026 Q4"`.
2. The **KPI card** asks for `Net Sales Sel`. The measure reads `_q = "2026 Q4"` and runs `CALCULATE([Net Sales], TREATAS({"2026 Q4"}, DIM_DAY[Year Quarter]))`. The calendar now contains only the 92 days of 2026 Q4 (the other slicers — Department etc. — still filter normally through relationships).
3. The **YoY label** asks for `YoY % Net Sales Sel` → `YoY % Net Sales` evaluated for Q4 days → `PY Net Sales` shifts the visible days by −364 and caps at last sale date.
4. **Matrix A** is filtered by `Is Selected Quarter = 1`, so only the `2026 Q4` row (and its months and weeks) show up; every `PY` cell uses its own row's date window.
5. **Matrix B** is filtered by `Is Prior Two Quarters = 1`: `2026 Q3` and `2026 Q2` appear.

### 9.2 Numeric example — PY and YoY

Suppose last sale date = **2026-11-10** and the selected quarter is `2026 Q4` (starts 2026-10-01).

- Visible days in the card: 1 Oct → 31 Dec (92 days).
- `FILTER(… <= 2026-11-10)` keeps 1 Oct → 10 Nov (41 days).
- Minus 364 → **2 Oct 2025 → 11 Nov 2025**.
- Suppose Net Sales (CY, 41 days) = 1,200,000 and PY (same weekday window) = 1,000,000:
  - `YoY Net Sales` = 200,000
  - `YoY % Net Sales` = 200,000 / 1,000,000 = **+20.00%** → card shows `▲ 20.00% YoY` in green.

> Note that CY Net Sales itself is capped naturally at 10 Nov (no sales exist after that date) while PY is capped explicitly. That symmetry is what makes the comparison fair.

### 9.3 Numeric example — Discount points

2025 Q4 Discount % = 11.5%; 2026 Q4 = 12.8%.
- `YoY Discount %` = 0.128 − 0.115 = **+0.013** = **+1.30 pts**.
- Label: `▲ 1.30 pts YoY`. CF is **inverted**: ≥ 0 means more discounting → **red**.

### 9.4 Numeric example — Running total

Selected quarter `2026 Q4`, axis point `Day Of Quarter = 3`.
- `_date` = 3 Oct 2026 (the third day).
- Not beyond last sale → compute `Net Sales` over days 1–3 of 2026 Q4 (1–3 Oct).
- `RT PY Net Sales` = same for 2–4 Oct 2025 (days − 364).
- Each next day extends the window by one more day, giving a monotonically increasing line.

### 9.5 First-year behaviour (2023)

The first sale date is the start of history. For any 2023 cell, `_cy_start − 364 < _first` → PY = BLANK → YoY = BLANK → cards show no YoY label, matrix shows empty PY/YoY, lines show no PY series. It is not an error — there is nothing to compare to.

### 9.6 Leap-year note

2024 Q1: PY window = **2023-01-02 → 2023-04-02**, because 2024-01-01 − 364 = 2023-01-02 (2023 had no leap day, and 52 weeks is 364). Every 4 years the window drifts by an extra day; every 5–6 years retail calendars insert a 53rd week to realign. We accept the drift because weekday alignment matters more than exact calendar-date alignment for trading.

---

## 10. Page 1 — QTD Trading Dashboard

Canvas **1920 × 1080**, background `#FAF7F2`.

### 10.1 Layout map

```
┌───────────────────────────────────────────────────────────────────────────────┐
│ [logo]  QTD Trading Dashboard         Header Subtitle (dynamic)               │
├───────────────────────────────────────────────────────────────────────────────┤
│ [Quarter ▼] [Department ▼] [Category ▼] [Division ▼] [Region ▼] [Location Type ▼] [Clear all] │
├────────────┬────────────┬────────────┬────────────┬────────────┤
│ Net Sales  │ Units      │ Transactions│ ABV       │ Discount % │   ← 5 KPI cards
│ ▲ x% YoY   │ ▲ x% YoY   │ ▲ x% YoY   │ ▲ x% YoY   │ ▲ x pts YoY│
├───────────────────────────────────────────────────────────────────────────────┤
│ Matrix A — Current quarter (Quarter → Month → Week)                           │
├───────────────────────────────────────────────────────────────────────────────┤
│ Matrix B — Previous two quarters (Quarter → Month)                            │
└───────────────────────────────────────────────────────────────────────────────┘
```

### 10.2 Slicers (6)

| Slicer | Field | Behaviour |
|---|---|---|
| **Quarter** | `Slicer Quarter[Year Quarter]` | Dropdown, **single-select, strict**, "Select all" off. Default = latest quarter (saved filter). |
| **Department** | `DIM_ITEM[DEPARTMENT_NM]` | Standard dropdown. Filters facts via the item relationship. |
| **Category** | `DIM_ITEM[CATEGORY_NM]` | Narrows within department. |
| **Division** | `DIM_LOCN[DIVISION_NM]` | Top level of the location hierarchy. |
| **Region** | `DIM_LOCN[REGION_NM]` | Next level down. |
| **Location Type** | `DIM_LOCN[LOCN_TYPE]` | Type of location (e.g. store vs other formats). |

`singleSelect: true` + `strictSingleSelect: true` forces **exactly one** item always selected (cannot be cleared). This is what lets `SELECTEDVALUE` be reliable.

### 10.3 Clear-all-slicers button

A button with action type **`ClearAllSlicers`** clears every slicer on the page, returning the filter slicers (Department, Category, Division, Region, Location Type) to "all". The Quarter slicer is strict single-select, so it cannot be left empty; if it ever looks stale after a clear, re-pick the quarter. (If you want guaranteed reset-to-latest behaviour, that is what a bookmark is for — see §14.2.)

### 10.4 KPI cards (5)

Built with the **new Card visual** (`cardVisual`).

| Card | Value field | Reference-label field | CF colour driven by |
|---|---|---|---|
| Net Sales | `Net Sales Sel` | `YoY Label Net Sales` | `YoY % Net Sales Sel` (≥0 green, <0 red) |
| Units | `Units Sel` | `YoY Label Units` | `YoY % Units Sel` |
| Transactions | `Transactioncount Sel` | `YoY Label Transactioncount` | `YoY % Transactioncount Sel` |
| ABV | `ABV Sel` | `YoY Label ABV` | `YoY % ABV Sel` |
| Discount % | `Discount % Sel` | `YoY Label Discount %` | `YoY Discount % Sel` (**inverted**: ≥0 red, <0 green) |

Why `… Sel` fields and not the plain measures? → §8.8.
Why a separate label measure and a separate CF measure? Text (the arrow + formatted number) and colour (a rule on the numeric value) are two different mechanisms: a text field can't carry colour, and a rule needs a **number** to compare to 0.

### 10.5 Matrix A — "Table – Current Quarter (Quarter → Month → Week)"

| Setting | Value |
|---|---|
| Rows | `Year Quarter` → `Month Label` → `Week Label` (hierarchy) |
| Values | `Net Sales`, `PY Net Sales`, `YoY Net Sales`, `YoY % Net Sales`, `Units`, `Transactioncount`, `ABV`, `UPT`, `Discount %` |
| Visual filter | `Is Selected Quarter = 1` |
| Conditional formatting | Font colour on `YoY % Net Sales` and `YoY Net Sales`: ≥ 0 green `#2E7D32`, < 0 red `#C62828`; applied to all hierarchy levels and totals |
| Style | Banded rows (`#F3E8DC` secondary), thin horizontal gridlines, teal bold title |

Reading it: expand the quarter → months → weeks; each row's PY cells use that row's own date window (§8.4), so month and week PY values are correct at each level — that is why PY is date-driven and not "year − 1".

### 10.6 Matrix B — "previous two quarters"

Same structure, **Quarter → Month**, filtered by `Is Prior Two Quarters = 1`. Values: Net Sales, PY Net Sales, YoY, YoY %, Units, Transactions, ABV, Discount %. Purpose: *context* — "this quarter vs the two before it" without leaving the page.

### 10.7 Interactions on this page

- Slicers do **not** filter each other or the decorative/header shapes (`NoFilter`), only the data visuals.
- Matrices and cards respond to all slicers.
- Cross-filtering **between** cards/matrices is minimal — they are all driven by slicers.

---

## 11. Page 2 — Running Total

### 11.1 Layout

| Area | Visual |
|---|---|
| Header | Title + subtitle + logo |
| Slicers (5) | Quarter, Department, Division, Region, Location Type |
| Chart 1 | **Running Total – Net Sales (CY vs PY)** — line chart, X = `Day Of Quarter`, Y = `RT Net Sales` + `RT PY Net Sales` |
| Chart 2 | **Running Total – Units (CY vs PY)** — same with `RT Units` + `RT PY Units` |
| Table 1 | `CALENDAR_DT` rows with `RT Net Sales`, `RT PY Net Sales` (+ YoY) |
| Table 2 | `CALENDAR_DT` rows with `RT Units`, `RT PY Units` (+ YoY) |

### 11.2 Why `Day Of Quarter` is the axis

Dates (1 Oct 2026, 1 Oct 2025) differ by year; **day-of-quarter** gives both years the same x-position (day 1, day 2 …) so CY and PY overlay on one axis. That's the whole trick for a "this year vs last year" overlay chart.

### 11.3 How the line stops at "today"

The RT measures return BLANK when the point's real date is after the last sale date. Line charts skip BLANK points, so the CY line ends exactly at the last trading day, while the PY line continues only as far as the CY line does (also capped), giving an honest comparison. A dashed reference line labelled "Today" marks the current position.

### 11.4 Why the tables use `CALENDAR_DT`

The date-level tables list exact calendar days; the same RT measures run per day, giving auditable numbers to cross-check what the lines draw.

### 11.5 Slicers on this page

The Quarter slicer is the **same strict single-select** (default latest); slicer sync keeps it aligned with Page 1 when synced (see §12.2).

---

## 12. Interactions, slicers, conditional formatting, theme

### 12.1 Interaction rules

Defined as `visualInteractions` in `page.json`:

```json
{ "source": "<slicer id>", "target": "<shape id>", "type": "NoFilter" }
```

- `NoFilter` — the source never changes the target.
- `DataFilter` — normal cross-filter.

Why bother: slicers on the page should drive the data visuals only, not cause redundant evaluations or odd highlights on layout shapes.

### 12.2 Slicer synchronisation

*View → Sync slicers* links slicers that use the same field across pages. When Quarter is synced, choosing 2025 Q4 on Page 1 also selects it on Page 2. (Check *View → Sync slicers* in Desktop to confirm which slicers are currently grouped; this is stored in each slicer's `syncGroup`.) Even without sync, both pages work because every `RT`/`Sel` measure reads the same `Slicer Quarter` selection **per page**.

### 12.3 Conditional formatting — how it is configured

| Where | Field | Rule |
|---|---|---|
| Matrix `YoY % Net Sales` and `YoY Net Sales` cells | by **rules** on the measure itself | `≥ 0` → `#2E7D32` green, `< 0` → `#C62828` red |
| Cards' reference labels | by **rules** on `YoY … Sel` measures | same colours; Discount inverted |

PBIR comparison codes in the JSON: `2` = greater than or equal, `3` = less than. Hierarchy-level matching (`hierarchyMatching: 1`) + `matchingOption: 0` (§7.11) make the colours apply to **subtotals and totals**, not only leaf rows.

### 12.4 Theme and look

- Base theme: **Fluent2** (`Fluent2-CY26SU10`).
- Palette: background `#FAF7F2`, card/panel `#F7EDE3`, banding `#F3E8DC`, brand teal `#0F5C63`, grey text `#6B7280`.
- Titles: teal, bold, 17 pt on matrices.
- Card values: 26 pt teal; labels 12 pt grey.

### 12.5 Settings worth knowing

`useEnhancedTooltips: true`, `exportDataMode: AllowSummarized` (users can export summarised data from visuals), `defaultDrillFilterOtherVisuals: true`.

---

## 13. Problems we hit and how they were solved

Every item below is a real defect that taught a concept.

| # | Symptom | Root cause | Fix | Concept |
|---|---|---|---|---|
| 1 | KPI cards showed all-history numbers; quarter slicer did nothing | `Slicer Quarter` is disconnected, so plain measures ignore it | Created `… Sel` measures that read the slicer and apply it with `TREATAS` | §7.4 |
| 2 | Running-total lines were completely empty after adding `Is Selected Quarter` as a visual filter | On a Day-of-Quarter axis, `SELECTEDVALUE(DIM_DAY[Year Quarter])` is BLANK (many quarters share day N) → measure = 0 → everything filtered out | Removed the filter from line charts; RT measures use `_q` internally | §8.6, §7.10 |
| 3 | YoY colouring appeared only on week rows, not on quarter/month/total rows | CF selector matched only the deepest level | Added `hierarchyMatching: 1` + `matchingOption: 0` | §7.11 |
| 4 | 2023 (first year) showed huge "YoY growth" | PY was 0, so YoY = CY − 0 | First-year guard (`_cy_start − 364 < _first → BLANK`) + YoY returns BLANK when PY is BLANK | §7.9 |
| 5 | Quarter slicer default changed after saving in Desktop; icons/default lost | Desktop rewrites the saved slicer selection on Save | Set the slicer to the intended default before saving; avoid editing project files while Desktop is open | §7.13 |
| 6 | 2024 Q1 PY didn't match 2023 Q1 exactly | 364-day shift + leap day | Documented as by-design behaviour | §7.7, §9.6 |
| 7 | Discount YoY looked huge/misleading as a % | A % of a % confuses | Show Discount YoY in **percentage points**, colours inverted | §8.5 |
| 8 | Count of locations was inflated | Counted surrogate keys (SCD2 versions) | Count by `LOCN_ID` business key | §3.4 |
| 9 | Fair comparison failed mid-quarter (partial CY vs full PY) | PY used the whole prior quarter | Head-to-head cap at `Last Sale Date` | §7.8 |

**Current saved slicer default (as of this write-up):** the saved default for the Quarter slicer on Page 1 is `2025 Q4` in the project file. If you want the latest quarter (`2026 Q4`) as the default, close Power BI Desktop, select `2026 Q4` in the dropdown, and save once.

### 13.1 Debugging playbook

| Symptom | First thing to check |
|---|---|
| A measure shows the same number in every row | Is there a `REMOVEFILTERS`/`ALL` removing the row's filter? Is the relationship active? |
| A measure is BLANK everywhere | `SELECTEDVALUE` returning BLANK (several values visible)? A first-year guard? A visual-level measure filter evaluating to 0? |
| Totals don't add up | Ratios are **not additive**. Totals are recomputed from totals (sum/sum), not summed from rows. |
| Matrix hierarchy colours inconsistent | CF selector options (§7.11). |
| Slicer shows future quarters | `Slicer Quarter` cap — refresh the model. |
| Numbers differ from SQL | Check SCD2 key usage, date-window (−364), and which filters the SQL query applied. |

Useful tools: **Performance Analyzer** (what each visual's DAX query costs), **DAX Query View** (run `EVALUATE` queries), **DAX Studio** (profiles queries), **Table view** (inspect data), **Format Painter** (copy CF/formatting).

---

## 14. Design review

### 14.1 What's good

- **Layered measures:** base → ratio → PY → YoY → Sel → Label. Each concept is defined once.
- **Honest comparisons:** same-weekday, head-to-head, first-year guard.
- **Strict slicer contract:** single quarter always selected; `SELECTEDVALUE` is deterministic.
- **Star schema with SCD2 awareness:** correct counting by business key.
- **Text-based project:** diff-able, reviewable, rebuildable.

### 14.2 Trade-offs and known limits

| Limit | Impact | Option |
|---|---|---|
| Hard-coded **364** | Drifts one day a year versus calendar dates | Move the offset into a parameter / or add a retail-calendar table with a PY date column |
| The PY pattern is repeated in six measures | Maintenance cost | Use a **calculation group** (`Time Intelligence` item) or a helper measure that returns `_py` table (not possible as a measure) — calc group is the clean answer |
| `YoY` guard only checks the **start** of the visible window | A window that begins before history+364 but extends into valid data returns BLANK entirely | Acceptable for quarter/month/week views; for a custom range consider checking per-day |
| Auto date/time tables present | Slightly bigger model | Disable Auto date/time |
| Quarter slicer default is stored in the report | Desktop can overwrite it | Use a bookmark or a "latest quarter" measure-driven default; or just remember to save with the right default |
| `Slicer Quarter` is rebuilt on refresh only | Dropdown caps update after refresh | Fine for daily batch |

### 14.3 What to say in a demo (60-second pitch)

> "It's a QTD trading dashboard on a Snowflake Gold star schema, imported into Power BI. One strict single-select quarter slicer drives everything through a disconnected table and `TREATAS`, so we can show the selected quarter, its prior-year equivalent — shifted 364 days to keep weekdays aligned and capped at the last sale date for a fair comparison — and the two quarters before it. The cards show Net Sales, Units, Transactions, ABV and Discount % with YoY arrows and colour rules; Discount is shown in points with inverted colours. The second page overlays cumulative sales by day of quarter, current year against prior year. First-year data deliberately shows no YoY."

---

## 15. Self-test

**Q1. Why is `Transactioncount` a `DISTINCTCOUNT` and not `COUNTROWS`?**
A: `FCT_SALES` is at line level; a basket has many lines. Distinct `TRANSACTION_ID` counts baskets.

**Q2. Why is `Slicer Quarter` disconnected?**
A: So the slicer does not filter `DIM_DAY` directly. Measures read the selection with `SELECTEDVALUE` and decide how to apply it (`TREATAS` for CY, shifted dates for PY, relative quarters for the "previous two" matrix).

**Q3. What does `TREATAS({ _q }, DIM_DAY[Year Quarter])` do?**
A: Creates a one-value table and applies it as a filter to `DIM_DAY[Year Quarter]` — a virtual relationship.

**Q4. What is the difference between `ALL` and `VALUES`?**
A: `ALL` ignores current filters (all possible values); `VALUES` respects them (currently visible values).

**Q5. Why subtract 364 days?**
A: 52 weeks — preserves weekday so weekends compare to weekends.

**Q6. Why does PY use `FILTER(VALUES(date), date <= _last)`?**
A: To compare only days that have already traded (head-to-head).

**Q7. Why `REMOVEFILTERS(DIM_DAY)` in PY?**
A: To discard the CY calendar filter before applying the shifted PY dates, otherwise the two date filters would intersect to nothing.

**Q8. Why return BLANK for first-year YoY?**
A: There is no prior-year data; showing `CY − 0` would be a false growth number.

**Q9. Why does `Is Selected Quarter` break a line chart on `Day Of Quarter`?**
A: Because one axis point spans many quarters, `SELECTEDVALUE(DIM_DAY[Year Quarter])` returns BLANK, so the measure returns 0 for every point.

**Q10. What does `hierarchyMatching: 1` do?**
A: Makes the conditional-format rule apply at all hierarchy levels, not only the deepest.

**Q11. Why is Discount YoY in points?**
A: Discount % is already a ratio; the difference between two ratios is best shown in percentage points to avoid "percent of a percent".

**Q12. Why count locations with `LOCN_ID`?**
A: SCD2 creates multiple `LOCN_KY` rows per location; the business key counts each real store once.

**Q13. What is context transition and where is it used?**
A: Row context converted to filter context when a measure/`CALCULATE` is evaluated in a row. Used in LFL (`FILTER(VALUES(LOCN_ID), [Net Sales] > 0 && …)`) and `Active Locations`.

**Q14. What is the quarter index in `Is Prior Two Quarters`?**
A: `QUOTIENT(sort,10)*4 + MOD(sort,10)` — turns `20264` into `8108` so quarters become consecutive integers and "two before" is simple arithmetic.

**Q15. Would the slicer dropdown show `2027 Q1` next year automatically?**
A: Yes — after the first sale of that quarter is loaded and the model is refreshed, `Slicer Quarter` is rebuilt up to the last sale quarter.

**Exercises**

1. Add `LFL YoY Units` using the LFL pattern. Which two measures does it need?
2. Create `Discount per Transaction = DIVIDE([Discount],[Transactioncount])` and add it to Matrix A. Do the totals add up? Why / why not?
3. Change PY from 364 to a calendar-year shift using `DATEADD`. What happens to weekday alignment? Which is better for a retail trading review and why?
4. Temporarily allow multi-select on the Quarter slicer. Which measures change behaviour, and what do the cards show?
5. Add a card for `Active Locations` with a `Sel` version. What changes are needed to respect the slicer?

---

## 16. Function cheat sheet (every DAX function used in Report 1)

| Function | Category | One-line meaning | Where it appears |
|---|---|---|---|
| `SUM` | Aggregation | Add a column | Base measures |
| `DISTINCTCOUNT` | Aggregation | Count different values | `Transactioncount` |
| `COUNTROWS` | Aggregation | Count rows | `Active Locations` |
| `MIN`, `MAX` | Aggregation | Smallest / largest | Date anchors, `_cy_start`, `_day` |
| `DIVIDE` | Math | Safe division | All ratios |
| `QUOTIENT`, `MOD` | Math | Integer division, remainder | `Is Prior Two Quarters` |
| `ABS` | Math | Absolute value | Discount points labels |
| `IF`, `NOT`, `&&`, `||` | Logic | Branching / boolean | Everywhere |
| `ISBLANK`, `BLANK` | Logic | Test / create no-value | YoY guards, line truncation |
| `VAR … RETURN` | Syntax | Named intermediate values | Everywhere |
| `SELECTEDVALUE` | Filter info | Single selected value | Slicer reads |
| `VALUES` | Filter info | Visible distinct values | PY, LFL |
| `ALL` | Filter modifier | All values, ignore filters | RT, `Sel` fallback |
| `REMOVEFILTERS` | Filter modifier | Clear filters | Date anchors, PY, Contribution % |
| `CALCULATE` | Context | Evaluate with modified filters | PY, RT, Sel, LFL |
| `FILTER` | Table | Row-wise filtered table | PY, RT, LFL, Active Locations |
| `SELECTCOLUMNS` | Table | Project/compute columns | PY date shift |
| `SUMMARIZE` | Table | Group-by | `Slicer Quarter` |
| `TREATAS` | Table/filter | Apply a table as a filter on other column(s) | PY, Sel, Slicer Quarter |
| `{ … }` | Table | Table constructor | `TREATAS({ _q }, …)` |
| `DATE`, `EOMONTH`, `DATEDIFF` | Date | Date building / diff | DIM_DAY columns |
| `YEAR`, `QUARTER`-style fields | Date | Date parts | DIM_DAY columns |
| `FORMAT` | Text | Number/date → text | Labels |
| `UNICHAR` | Text | Unicode char from code | ▲ ▼ |
| `&` | Text | Concatenate | Labels, subtitle |

M functions used: `Table.NestedJoin`, `Table.ExpandTableColumn`, `Table.RemoveColumns`, `Snowflake.Databases` (connector), `JoinKind.LeftOuter`.

---

## 17. Glossary

| Term | Meaning |
|---|---|
| **ABV** | Average Basket Value = Net Sales / Transactions. |
| **ASP** | Average Selling Price = Net Sales / Units. |
| **Calculated column / table** | Column/table computed by DAX at refresh. |
| **CY / PY** | Current / prior year (here the aligned window 364 days earlier). |
| **Context transition** | Row context turned into filter context by `CALCULATE` / a measure call. |
| **Dimension / Fact** | Descriptive table / event table in a star schema. |
| **Disconnected table** | A table with no relationships; used for selectors/parameters. |
| **Filter context** | The filters in effect for a calculation. |
| **Gold layer** | Business-ready tables in the Medallion architecture. |
| **Head-to-head** | Comparing only equivalent elapsed periods (QTD vs PYTD). |
| **Import mode** | Data copied into Power BI's in-memory engine. |
| **LFL** | Like-for-like: only locations that traded in both periods. |
| **M** | Power Query's formula language. |
| **Measure** | DAX formula evaluated at query time in the current filter context. |
| **Medallion** | Bronze (raw) → Silver (clean) → Gold (business) layering. |
| **PBIP / PBIR / TMDL** | Power BI Project / Report definition JSON / Tabular Model Definition Language. |
| **QTD** | Quarter-to-date. |
| **Query folding** | Power Query pushing a step down to the source as SQL. |
| **RT** | Running total (cumulative from day 1 of the quarter). |
| **SCD2** | Slowly Changing Dimension type 2 — history kept as new rows with new surrogate keys. |
| **Sel (suffix)** | A measure that reads the Quarter slicer and applies it manually. |
| **Star schema** | Facts in the middle, dimensions around, single-direction 1:* relationships. |
| **Surrogate vs business key** | Version-unique key (`*_KY`) vs stable real-world key (`*_ID`). |
| **TREATAS** | Applies a table's values as a filter on other columns (virtual relationship). |
| **UPT** | Units Per Transaction. |
| **VertiPaq** | Power BI's compressed in-memory columnar engine. |
| **YoY** | Year over year; absolute difference or % growth vs PY. |

---

## Appendix — Where to look in the project files

| Want to see… | Open |
|---|---|
| Every measure's DAX | `Report.SemanticModel/definition/tables/_Measures.tmdl` |
| Calendar columns | `…/tables/DIM_DAY.tmdl` |
| Quarter dropdown table | `…/tables/Slicer Quarter.tmdl` |
| Relationships | `…/relationships.tmdl` |
| Snowflake connection, staging lookups (`DIM_CATEGORY`, `DIM_DIVISION`, …) | `…/expressions.tmdl` |
| The merge steps (M code) | the `partition` block at the bottom of `…/tables/DIM_ITEM.tmdl` and `DIM_LOCN.tmdl` |
| Page 1 layout and interactions | `Report.Report/definition/pages/cc754cef1cf1de611fa3/page.json` |
| A KPI card | `…/pages/cc754cef1cf1de611fa3/visuals/<id>/visual.json` |
| Matrix A (current quarter) | `…/visuals/d850a365bcb135a0d4cb/visual.json` |
| Matrix B (previous two quarters) | `…/visuals/4c589f9837d0ea704dcf/visual.json` |
| Page 2 line charts | `…/pages/784005914c920fb88160/visuals/…` |
| Theme / report settings | `Report.Report/definition/report.json` |

Next step in the learning path: `report2_guide.md` builds on every concept here (adds dynamic segmentation, field parameters, bookmarks and drill-through).
