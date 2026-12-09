# Report 2 — Item and Location Distribution

**Goal:** Show buyers and store ops how items fall into **Performance Bands A–D**, how that mix looks by product and location attributes, and how bands **shift over the last four quarters**.

**Database:** `MEDALLION_HIST_DB.GOLD` only (same as Report 1).  
**Snowflake host:** `kflgvnl-hwb40045.snowflakecomputing.com` · Desktop login `PBI_READER` / `PBI_READER_ROLE`.  
**You will practise:** field parameters, bookmarks, shapes/buttons, Dimension vs Drill-path charts, drill through, **dynamic** ABC banding in DAX, ranking + cumulative share.

**Wireframes (your four screenshots):**

| # | Screen | Used for |
|---|--------|----------|
| 1 | Item Performance Distribution – **Count** | Page 1, Count mode |
| 2 | Item Performance Distribution – **Percentage** | Page 1, % mode (same layout, different numbers/titles) |
| 3 | Quarterly Distribution Report (Count / %) | Page 2 (screenshots 3 and 4 are the same layout; the toggle shows **%** in the capture) |
| — | Drill through – Item Sales Detail | Hidden page — **no screenshot**; build from the brief (§13) |

**Related:** Report 1 [`report_guide.md`](report_guide.md) · HIST [`history_bulk_guide.md`](history_bulk_guide.md) · inventory [`final_state.md`](final_state.md) §19.6 · Gold contract [`schema.md`](schema.md) / [`rules.md`](rules.md) / [`metrics.md`](metrics.md) · **validate** [`report2_validation_guide.md`](report2_validation_guide.md) → results [`../report/Sammit_Poudyal_Item_Location_Distribution/validation.md`](../report/Sammit_Poudyal_Item_Location_Distribution/validation.md) · account move [`snowflake_migration_guide.md`](snowflake_migration_guide.md).

> **Sample numbers in the wireframe will not match yours.** The wireframe shows 5 departments and ~850 items. Your HIST data has **6 departments** and **~199 items**, so band counts will be smaller. Match the **structure and behaviour**, not the digits.

---

## Read this first — Power BI Desktop map and click recipes

Every build step later in this guide says things like "do **Recipe R4**". The recipes are the exact mouse clicks. Learn them once; the rest of the guide is then just *what* to put in them.

> Menu names move slightly between Power BI Desktop releases. If a label is not exactly where this guide says, use the **search box at the top of the window** (Tell me / Search) and type the name, or hover the icons in the left rail.

### Screen map

```
┌──────────────────────────────────────────────────────────────────────────────────────┐
│ File  Home  Insert  Modeling  View  Optimize  Help   [Table tools] [Column tools]    │ ← ribbon tabs
│                                                      [Measure tools] [Format]         │   (the bracketed tabs appear only when
├────┬─────────────────────────────────────────────────┬────────┬───────────┬──────────┤    you select a table / column / measure / visual)
│ 📊 │                                                 │Filters │Visualiza- │  Data    │
│ ▦  │            CANVAS (the page)                     │  pane  │tions pane │  pane    │
│ ⛓  │                                                 │        │ Build /   │ (tables, │
│ ⌨  │                                                 │        │ Format    │ columns, │
│    │                                                 │        │ visual    │ measures)│
├────┴─────────────────────────────────────────────────┴────────┴───────────┴──────────┤
│ [Page 1] [Page 2] [Item Sales Detail] [+]                                    ← page tabs │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

| Where | What it is |
|-------|------------|
| **Left rail** (icons, top to bottom) | **Report view** (bar-chart icon — where you build pages), **Table view** (grid icon — see raw rows), **Model view** (diagram icon — relationships), **DAX query view** (only if enabled). Hover to see names. |
| **Ribbon** | **Home** (New measure, Transform data, Refresh, Publish, Format painter), **Insert** (visuals, Text box, Buttons, Shapes, Image), **Modeling** (New table, New column, New parameter, Sort, Make date table), **View** (Themes, Page view, **Selection**, **Bookmarks**, **Sync slicers**, **Performance analyzer**, Gridlines/Snap to grid). |
| **Right panes** | **Filters** pane (page/visual filters, drill-through), **Visualizations** pane (top: visual icons; below: two tabs — **Build visual** (the wells) and **Format visual** (the paintbrush)), **Data** pane (your tables). Collapse/expand any pane with its small arrow. |
| **Bottom** | Page tabs and the **+** to add a page. |
| **Contextual ribbons** | Click a **table** in the Data pane → **Table tools**. Click a **column** → **Column tools**. Click a **measure** → **Measure tools**. Click a **visual** on the canvas → **Format** tab appears (Edit interactions, Align, Group, Bring forward). |

**"Wells"** = the drop areas under the Build visual tab (X-axis, Y-axis, Legend, Values, Rows, Columns, Tooltips…). You fill a well by dragging a field from the Data pane onto it, or by clicking the field's checkbox (Power BI guesses the well — always check it).

**"Click empty canvas"** = click on the page background, away from any visual. The Format tab then shows **page** settings instead of visual settings.

### The click recipes

**R1 — Open a project.** File → **Open report** → **Browse this device** → pick `Report.pbip` in the folder → Open. (Or double-click `Report.pbip` in Windows Explorer.) Wait for the "Loading model" spinner to finish before you click anything.

**R2 — Pages (add / rename / delete / hide).**

- **Add:** click the **+** to the right of the last page tab (bottom of the window).
- **Rename:** **double-click** the tab → type the new name → Enter.
- **Delete:** **right-click** the tab → **Delete page** → confirm **Delete**.
- **Hide (for the drill-through page):** **right-click** the tab → **Hide page** (a small eye-slash icon appears on the tab).
- **Reorder:** drag the tab left/right.

**R3 — Page size and background.** Click **empty canvas** → Visualizations pane → **Format page** (the page icon, next to the Build icon) → expand **Canvas settings** → **Type: Custom** → **Width 1920**, **Height 1080** (pixels). Then expand **Canvas background** → **Color** → pick *Custom colour* → enter `#FAFAFA` → **Transparency 0%**. Repeat for **Wallpaper** if you see grey margins (set wallpaper to the same colour). Do this on all three pages.

**R4 — Create a measure.**

1. In the **Data** pane, **right-click** the table `_Measures` → **New measure**. (Doing it from this table puts the measure in `_Measures`. If you use Home → New measure with a different table selected, the measure lands there.)
2. A **formula bar** opens above the canvas with `Measure =`  pre-filled. **Select all** (Ctrl+A) in the bar and **paste the whole block from this guide, including the name and the** `=` (e.g. `Sel Q Idx = VAR _y = …`).
3. New line inside the bar: **Shift+Enter**. Format code: **Alt+Shift+F**.
4. Press **Enter** (or click the ✓ at the left of the bar) to commit. A red squiggle means a typo — hover for the message.
5. The measure appears in `_Measures` with a calculator icon. Rename later: select it → **F2**.

**R5 — Set a measure's number format.** Click the measure in the Data pane → **Measure tools** tab → **Format** dropdown → choose **Whole number**, **Decimal number**, **Percentage** or **Currency**; use the small boxes next to it for decimal places and the thousands separator.

- **Dynamic format string** (used for `Band Items Value` and `Cell Total`): select the measure → Measure tools → **Format** dropdown → **Dynamic**. The formula bar now shows the measure on top and a second dropdown/expression named **Format** below it. Replace the second expression with `IF ( [Is Percent Mode], "0.0%", "#,0" )` and press Enter.

**R6 — Create a calculated column.** In the Data pane **click the table** (e.g. `DIM_ITEM`) → **Table tools** tab → **New column** → in the formula bar replace the whole text with the block from the guide (e.g. `Total = "Total"`) → Enter. The column appears in that table with a column icon.

**R7 — Create a calculated table.** Ribbon → **Modeling** → **New table** → in the formula bar paste the block (e.g. `Band = DATATABLE(…)`) → Enter. A new table appears in the Data pane. (Use **Home → Enter data** only for tiny manual tables — this guide uses DAX instead.)

**R8 — Sort by column.** In the Data pane **click the text column** (e.g. `Band[Band Label]`) → **Column tools** tab → **Sort by column** → choose the numeric column (e.g. `Band Sort`). You do **not** see a change in the Data pane; you see it in visuals.

**R9 — Hide a table / column from Report view.** Data pane → **right-click** → **Hide in report view**. A hidden item is greyed out; you can still use it in DAX. (Tick *View hidden* from the Data pane's ⋯ menu if you need to see them.)

**R10 — Insert a visual and fill its wells.**

1. **Click empty canvas** first (so the new visual is not placed inside another one).
2. In the **Visualizations** pane click the visual's icon — or from **Insert** tab → Visuals. Hover icons for names: *Clustered column chart*, *Stacked bar chart*, *100% stacked column chart*, *Table*, *Matrix*, *Card*, *Slicer*.
3. With the new visual selected, open **Build visual** (the first tab under the icons).
4. **Drag** a field from the Data pane onto the right **well**. Fields from the Data pane are listed as `Table > Field`; measures have a calculator icon.
5. Remove a field: click the **×** on its chip in the well, or drag it out.
6. To show "Sum of …" vs the value itself: for a *measure* nothing is needed; for a *column* in Values choose **Don't summarize** from the chip's dropdown arrow.

**R11 — Change visual type.** Select the visual → click a different icon in the Visualizations pane. Matching wells keep their fields.

**R12 — Exact size and position.** Select the visual → **Format visual** tab (paintbrush) → **General** sub-tab → expand **Properties** → **Size**: *Height* and *Width*; **Position**: *Horizontal* (x) and *Vertical* (y). Type the numbers from the position tables. (Do this before fine-tuning looks so everything lines up on the 1920×1080 canvas.) Turn on **View → Gridlines** and **Snap to grid** if you want help aligning.

**R13 — Title (static) and title from a measure (dynamic).** Select visual → Format visual → **General** → expand **Title** → toggle **On** → **Text** box: type the title. For a **dynamic** title: click the **fx** button at the right of the Text box → *Format style* **Field value** → *What field should we base this on?* → expand `_Measures` → pick the title measure (e.g. `Clustered Title`) → **OK**. Colour/size are in the same Title card (**Font color**, **Text size**, **Bold**, **Alignment**).

**R14 — Rename a column header (for one visual only).** Select visual → Build visual → in the well, **double-click** the field chip → type the new name → Enter. (Or right-click the chip → **Rename for this visual**.)

**R15 — Visual-level filter (including on a measure).** Select the visual → open the **Filters** pane (View → Filters if hidden). Under **Filters on this visual**, drag the measure/field from the Data pane into **Add data fields here** (or onto the existing list).

- For a measure like `Is Last 4 Quarters`: set **Filter type** = *Advanced filtering* → **Show items when the value**: **is** → type `1` → **Apply filter**. Measures cannot use Basic filtering.
- For a column like `DIM_DAY[Year Quarter]` you could use Basic filtering and tick values.
- A filter on a measure that is `1` or blank behaves as "keep rows where measure = 1".

**R16 — Make a slicer a dropdown / tiles and force single selection.**

- Insert slicer (R10) and drop the field into **Field**.
- Format visual → **Visual** sub-tab → **Slicer settings** → **Options** → **Style**: choose **Dropdown**, **Tile** (buttons) or **List**. For tiles: **Orientation** → **Horizontal** (it's in the same *Options* group).
- **Slicer settings → Selection**: toggle **Single select** On. Turn **Show "Select all" option** Off. If you also see **Require single selection** (strict), turn it On — it makes the slicer impossible to clear, which `SELECTEDVALUE` relies on.
- **Default value:** just click the value you want selected (e.g. 2026) — that selection is saved as the slicer default. *Save the report with the intended defaults visible* (Desktop writes whatever is selected at save time).
- **Appearance:** Format visual → Visual → **Slicer header** (title text/fill), **Values** (text/fill; use **Selected items** fill for the active tile), **Items** (padding).

**R17 — Edit interactions (stop a slicer filtering another visual).**

1. **Click the slicer** that you want to control.
2. **Format** tab (top ribbon, appears when a visual is selected) → **Edit interactions**.
3. Over **every other visual** two small icons appear at the top-right: **Filter** (funnel) and **None** (⊘). Click **None** on the ones this slicer must *not* affect; click **Filter** on the ones it must affect.
4. Click **Edit interactions** again to leave the mode.
5. Repeat for each slicer.

**R18 — Sync slicers across pages.** **View** tab → **Sync slicers** (opens a pane). **Click the slicer** on the canvas. In the pane you see a grid: one row per page, two columns — **sync** (circular arrows) and **visible** (eye). Tick **sync** on the pages you want kept equal and **visible** on the pages where a copy of the slicer should exist. Ticking *visible* creates the copy on the other page automatically; position it with R12.

**R19 — Shapes, text boxes, images, lines.** **Insert** tab:

- **Text box** → click-drag on canvas → type; select text to change font/size/colour (a mini-toolbar appears).
- **Shapes** → **Rectangle** / **Line** → drag. Format visual → **Style**: **Fill** (colour, transparency), **Border/Line** (colour, width/weight), **Rounded corners**.
- **Image** → browse to the logo file.
- Order: **Format** tab → **Bring forward / Send backward**, or use the Selection pane (R22).

**R20 — Buttons and button actions.** **Insert** → **Buttons** → **Blank** (or **Back** for the drill-through return). Select the button → Format button → **Style** → **Text** On → type the label, set font colour; **Fill**, **Border** as needed. For hover colours: at the top of **Style** open the state drop-down (*Default / On hover / On press / Disabled / Selected*) → choose **On hover** → set a different **Fill** and **Font color**. → **Action** card On → **Type**:

- **Bookmark** → pick the bookmark (Reset filters, panel on/off).
- **Page navigation** → pick the destination page (Next / Back between Page 1 and Page 2 — §12.5).
- **Back** → only for the drill-through page (§13).
Tip: **Ctrl+click** the button in Desktop to follow the action; a plain click only selects it.

**R21 — Bookmarks.** **View** → **Bookmarks** (opens the pane).

1. Put the page in the exact state you want to remember (slicers, visible/hidden visuals).
2. Pane → **Add** → a bookmark appears; **double-click** to rename (or ⋯ → Rename).
3. ⋯ next to the bookmark → switch options: **Data** (slicers/filters), **Display** (visual visibility, spotlight), **Current page** (only this page), and *All visuals* vs *Selected visuals*.
4. After you change the state again, ⋯ → **Update** to overwrite.
5. Click the bookmark name to test it.

**R22 — Selection pane (show/hide, rename, group, reorder).** **View** → **Selection**. Each visual is a row. **Eye icon** hides/shows it on the canvas (design-time and for bookmarks). **Double-click** a name to rename it (rename to meaningful names: `Chart – Quarter Mix`, `Table – Last 4 Quarters`). **Ctrl+click** several rows → **right-click** → **Group**. **Drag** to change the z-order (top = in front).

**R23 — Conditional formatting (colour from a measure).** Select the table/matrix → Build visual → in **Values** well click the **dropdown arrow on the field** → **Conditional formatting** → **Font color** (or **Background color**). In the dialog set **Format style: Field value** → **What field should we base this on?** pick a measure that returns a hex colour (e.g. `Move Font Color` for font, `Move Fill Color` for background) → OK. Text columns offer only *Field value*; the colour logic lives in the measure (§7.9). Repeat for the second target (font, then background).

**R24 — Drill through (set up and use).**

- *Set up (on the target page):* select **empty canvas** → Filters pane → **Drill through** section → drag each field you want to accept into **Add drill-through fields here** → toggle **Keep all filters** On.
- *Use:* on the source page **right-click a bar/row/cell** → **Drill through** → **Item Sales Detail**. A **Back** button on the target page returns you (R20).
- A page with fields in its Drill-through well is automatically a drill-through page; hide it with R2.

**R25 — Save.** **File** → **Save** (Ctrl+S). Before saving, set every slicer to its default (see R16). If a prompt appears about "Apply changes" (yellow bar), click **Apply changes** first.

**R26 — Field parameter.** **Modeling** → **New parameter** → **Fields**. In the dialog: **Name** = `Dimension`; drag fields from the list on the right into the **Fields** list (order = button order); tick **Add slicer to this page**; **Create**. Rename display labels afterwards by editing the table's DAX (see §6.7).

**R27 — Format painter.** Select a finished visual → **Home** → **Format painter** → click the target visual. Copies style (colours, borders), not fields. Saves a lot of time for 6 slicers.

**R28 — Copy a visual.** Select → **Ctrl+C** → click the target page → **Ctrl+V**. The copy keeps fields and format; position it with R12.

**R29 — Check what a visual is doing.** Select → **View** → **Performance analyzer** → **Start recording** → **Refresh visuals** → expand a visual to see *DAX query* time. Use when the table is slow (§13).

---

## 0. Copy Report 1 or start blank?

| Option | Verdict |
|--------|---------|
| Blank `.pbip` + re-import Gold | Waste — star fold, Size/Colour, Product hierarchy, HIST binding already exist |
| Add Report 2 pages inside Report 1 | Works but muddles two briefs |
| **Copy Report 1 → new folder → delete old pages → build Report 2** | **Do this** |

### Do once — detailed clicks

**A. Make the copy (Windows Explorer, not Power BI).**

1. **Close Power BI Desktop completely** (File → Exit; check the taskbar so no window is left).
2. Open **File Explorer** → navigate to `Desktop\Bootcamp\copied\report\`.
3. **Right-click** the folder `Sammit_Poudyal_Sales_Performance_Dashboard` → **Copy**, then right-click in an empty area of `report\` → **Paste**. Windows creates `… - Copy`.
4. **Rename** the copy (select → **F2**) to `Sammit_Poudyal_Item_Location_Distribution`.
5. Open that new folder. You should see `Report.pbip`, `Report.SemanticModel`, `Report.Report` (and maybe a hidden `.pbi` folder). **Delete the hidden** `.pbi` **folder inside the copy if it exists** (View → Show → Hidden items) — it holds a cache of Report 1.

**B. Open it and clear Report 1's pages.**

1. Double-click the **new** `Report.pbip` (R1). Wait for load.
2. Bottom page tabs: you will see **QTD Trading Dashboard** and **Running Total**.
3. First **add** a new blank page with the **+** (R2) and rename it `Item Performance Distribution` — a report must always keep at least one page, so add before deleting.
4. **Right-click** `QTD Trading Dashboard` → **Delete page** → confirm. Repeat for `Running Total`.
5. Add two more pages with **+** and name them `Quarterly Distribution` and `Item Sales Detail`.
6. **File → Save** (R25). Power BI may ask nothing; the title bar should show the new folder name.

**C. Confirm the model came across.** Left rail → **Model view**. You should see `FCT_SALES`, `DIM_ITEM`, `DIM_LOCN`, `DIM_DAY`, `FCT_INVENTORY`, `DIM_CUSTOMER`, `_Measures` and `Slicer Quarter`. Back to **Report view**. In the Data pane, click `FCT_SALES` → tick `NET_SALES_AMT` — a card showing roughly the same total as Report 1 proves the data link is alive (delete the card afterwards). If values are empty: **Home → Refresh**.

**D. Optional cleanup of Report 1 leftovers (do not skip the keep list).** The Report 1 measures (`Net Sales`, `Units`, `Discount`, `Discount %`, `Gross Sales`, `Transactioncount`, `Is Selected Quarter` …) stay — Report 2 reuses `Net Sales`, `Units` and `Discount`. You can leave `Slicer Quarter` and the other Report 1 measures; they do no harm.

### Do once — short version

1. Close Power BI Desktop.
2. Copy `report/Sammit_Poudyal_Sales_Performance_Dashboard` → `report/Sammit_Poudyal_Item_Location_Distribution`.
3. Open the **new** `Report.pbip`.
4. Delete Report 1 pages (**QTD Trading Dashboard**, **Running Total**). Create three pages (names in §5).
5. Keep the semantic model. You will **add** a few tables, columns, and measures — no Snowflake work.

**Desktop rule:** close Desktop before agent edits to the `.pbip`. Save with Year **2026** and Quarter **Q4** selected.

---

## 1. Wireframe → requirement map

### 1.1 Page 1 — Item Performance Distribution (screenshots 1 & 2)

Read the page top to bottom:

| Zone | What the wireframe shows | What you build |
|------|--------------------------|----------------|
| Header | Logo left, centred **title** + subtitle “ABC banding of items by Net Sales, recalculated in the current filter context”, orange rule under header | Image + **Card** (dynamic title) + text box + line |
| Row 1 | **Year**, **Quarter**, Department, Subclass, Region, Location Type — each a labelled dropdown/chip (“Department: All”) | 6 dropdown slicers (§8) |
| Row 2 | Label **Dimension**; button row: **Total, Department, Class, Subclass, Size, Colour, Region, District**; then **Count / %** toggle (dark teal = active); **Reset filters** link bottom-right of this row | Field-parameter slicer (tile style) + `Mode Toggle` slicer + Reset button |
| Left chart | **Clustered Column – {Dimension} vs Performance Band ({Count\|Percentage})**; Axis = dimension; Legend = Band A–D | Two overlapping clustered columns (§9.6): Dimension view + Drill path (`Product`) |
| Right chart | **Stacked Bar – Sales Mix % and Discount Penetration**; categories on Y; stacked A–D along X; X-axis title **Sales Mix %** (0–100) | Stacked bar (not 100% stacked — values already sum to 100%) |
| Bottom | **Table Grid – {Dimension} vs Performance Band ({Count\|Percentage})**; columns Dimension, Band A–D, **Total**, **Sales Mix %**; caption “Drill up / down: Department → Class → Subclass → Item” | Flat **Table** on `Dimension` (§9.4). Drill lives on a second clustered column with `Product` (§9.6). Toggle **By Dimension** / **Drill path**. |

**Reading the numbers (so your DAX matches):**

| Observation | Meaning |
|-------------|---------|
| Count mode, Apparel: 42 / 78 / 131 / 19, Total **270** | Items per band for that department; Total = items with sales |
| % mode, Apparel: 15.6% / 28.9% / 48.5% / 7.0%, Total **100.0%** | **% of items** in that row (`42 ÷ 270 = 15.6%`) |
| **Sales Mix %** column stays **61.0%** in both modes | Net Sales share of **Band A** in that row (matches the dark Band A segment on the stacked bar, which ends at ~61) |
| Band A only ~49–66% of sales by department (not ~80%) | **Bands are calculated once for the whole page filter, then split by the row dimension.** They are **not** re-ranked inside each department |
| Total row: 124 / 235 / 431 / 61 → **851**; 58.4% | Page-level totals |

> **Key rule:** Rank items using **slicer + period filters only**. The dimension on the axis (Department, Region, …) only **slices the result**. A **District** slicer *does* change who is Band A (brief: “Band A for the chain may be Band C inside one district”).

**Period on Page 1:** **selected quarter only** (Year + Quarter slicers). “Last 4 Quarters” is Page 2.

### 1.2 Page 2 — Quarterly Distribution Report (screenshots 3 & 4)

| Zone | Wireframe | Build |
|------|-----------|-------|
| Header | Title **Quarterly Distribution Report**; subtitle “Performance band migration across the last 4 quarters” | Same header style as Page 1 |
| Row | **Quarter: 2026 Q1**, Department: All, Region: All, Location Type: All; right: **Count / %** | Synced slicers + synced Mode toggle |
| Left | **100% Stacked Column – Performance Band by Quarter**; 4 quarters on X (e.g. 2025 Q2 … 2026 Q1); legend at bottom; Y title **% of Items** | 100% stacked column |
| Right 1 | **Selected Quarter – {label}**: columns Band, Items, % Items, Net Sales (`3.02M`), Mix % | Table with Band on rows |
| Right 2 | **Last 4 Quarters – Band Distribution**: rows = 4 quarters, columns Band A–D (% in % mode, counts in Count mode) | Table |
| Right 3 | **Items that moved band between {first Q} and {last Q}**: Item, Subclass, From, To | Table filtered to moved items |
| Footer | “Right-click any row to drill through to Item Sales Detail” | Text box |

> The sample list shows **C → C**. That row is a wireframe slip; your table must show only **From ≠ To**.

### 1.3 Hidden page — Item Sales Detail

No screenshot. Use the field list and rules in §13 (table, filter summary at top, record count, Back button).

---

## 2. Brief name → column

| Brief | Column | Table |
|-------|--------|--------|
| Year | `YEAR_NUM` (slicer: `Slicer Period[Year]`) | `DIM_DAY` / new table |
| Quarter | `Slicer Period[Quarter]` (+ `Year Quarter` on axes) | |
| Department | `DEPARTMENT_NM` | `DIM_ITEM` |
| Class | `CATEGORY_NM` | `DIM_ITEM` |
| Subclass | `SUBCATEGORY_NM` | `DIM_ITEM` |
| Size / Colour | `SIZE_NM` / `COLOUR_NM` | `DIM_ITEM` |
| Region | `DIVISION_NM` | `DIM_LOCN` |
| District | `REGION_NM` | `DIM_LOCN` |
| Location | `LOCN_NM` | `DIM_LOCN` |
| Location Type | `LOCN_TYPE` | `DIM_LOCN` |
| Item | `ITEM_ID` (key), `ITEM_NM`, `ITEM_DESC` | `DIM_ITEM` |
| Txn ID / Line | `TRANSACTION_ID` / `LINE_NUM` | `FCT_SALES` |
| Txn date | `SALE_DT` | `FCT_SALES` |
| Units / Gross / Discount / Net | `SOLD_QTY` / `SALES_AMT` / `DISCOUNT_AMT` / `NET_SALES_AMT` | `FCT_SALES` |

**Rules:** count and band items by `**ITEM_ID`** (never `ITEM_KY` — SCD2 splits one item). Use **transaction date** (`SALE_DT` / `DAY_KY`), never load timestamps. The wireframe **Dimension** row omits **Location Type**; the brief lists it — add it as a ninth button.

---

## 3. Concepts (why)

| Concept | Why |
|---------|-----|
| **Dynamic band (measure)** | Band must change with slicers; a stored column cannot |
| **Page-level ranking, row-level split** | Matches the wireframe numbers (§1.1) and keeps Mix % summing to 100% per category |
| **Field parameter** | One chart definition, many “group by” attributes |
| **Disconnected tables** (`Band`, `Mode Toggle`, `Slicer Period`, `Band Metric`) | Stable legends/toggles; no relationship to facts |
| **Quarter Index** (`Year × 4 + Quarter`) | “Last 4 quarters” works across year boundaries |
| **Bookmarks** | Reset filters (both pages), show/hide extra filter panel (optional) |
| **Drill through** | From band bars/rows to the lines behind them |

**ABC rule:** rank positive-sales items by Net Sales (high → low). An item is **A** if the cumulative share **before** it is below 80%; **B** if below 95%; otherwise **C**. Items with Net Sales ≤ 0 are **D**. Ties share a band.

---

## 4. Build order

| Step | Do | Pass when |
|------|-----|-----------|
| A | Project copy + pages (§5) | File opens; three pages exist |
| B | Model objects (§6) | Tables/columns exist; slicer works in a test table |
| C | Measures in order (§7) | Matrix test passes (§7.8) |
| D | Page 1 (§8–9) | Matches screenshot 1 & 2 |
| E | Duplicate Page 1, then edit it (§10–11) | Matches screenshot 3 |
| F | Bookmarks + page nav (§12) | Reset works; Next/Back move between Page 1 and Page 2 |
| G | Drill through (§13) | Right-click → detail → Back |
| H | Verify + Snowflake checks + save (§14–§14.3) | Checklist and Snowsight totals pass |

Do **not** build charts until the test matrix in §7.8 shows correct bands.

**How to follow this guide:** each step has (1) **what and why** (tables/DAX), then (2) a **Click path** or **Detailed clicks** list with the exact menus. If a click path says "R12", look it up in *Read this first — click recipes* at the top of the file. Do the steps in order; after each **Check:** line, confirm before moving on.

---

## 5. Step A — Pages

| Page | Name |
|------|------|
| 1 | `Item Performance Distribution` |
| 2 | `Quarterly Distribution` |
| 3 | `Item Sales Detail` (hide later) |

Canvas **1920 × 1080**, page background `#FAFAFA` (wireframe is white/very light grey). Reuse Report 1 logo image if you still have it (Insert → Image).

**Palette (approximate from screenshots — use the eyedropper in Desktop on the PPT if you want exact):**

| Use | Hex |
|-----|-----|
| Header/table header dark teal | `#0F4C5C` |
| Band A | `#18687B` |
| Band B | `#4F98AB` |
| Band C | `#FFA62B` |
| Band D | `#5C666D` |
| Card/slicer cream | `#FFF8EC` |
| Accent rule | `#F2A33A` |
| Selected tile | `#18687B` (white text) |

Set these four band colours on **every** chart legend (Format → Visual → Columns/Bars → Colors → per series).

### 5.1 Click path — set up each page

For **each** of the three pages:

1. Click the page tab at the bottom.
2. **Click empty canvas** (the grey/white area, away from visuals).
3. Visualizations pane → **Format page** (page icon) → **Canvas settings** → **Type** = **Custom** → **Width** `1920`, **Height** `1080` (R3).
4. Same pane → **Canvas background** → **Color** → **More colours…** → **Custom** → hex `FAFAFA` → **Transparency** `0%`.
5. View tab → tick **Page view → Fit to page** so the whole 1920×1080 is visible, and tick **Gridlines** + **Snap to grid** (these two help alignment; they do not print).
6. Add the **logo** (Page 1 and Page 2 only): **Insert → Image** → browse to the Report 1 logo file (look under `report/<new folder>/Report.Report/StaticResources/RegisteredResources/`, or the original logo on disk) → Open → drag to the top-left → R12: Width `200`, Height `66`, Horizontal `56`, Vertical `18`. Format visual → **General → Properties → Lock aspect** On. Format → **General → Alt text**: `Company logo`.

### 5.2 Click path — theme colours (optional, saves time)

Use the theme's **Data colors** (up to 8 colours). This is the right place: the theme colours become the default series colours for every new visual, so the legends pick up Band A–D automatically.

1. Click the **Design** tab on the ribbon (in your build the **Themes** group lives there).
2. In the **Themes** group, open the theme dropdown → **Customize theme** (or **Customize current theme**).
3. Find the **Data colors** section. It shows up to eight numbered colour slots.
4. Set the first four slots to the band colours, in this order (click a slot → enter the hex value in the picker's **Hex** box → Enter):
   - Slot 1 → `18687B` (Band A)
   - Slot 2 → `4F98AB` (Band B)
   - Slot 3 → `FFA62B` (Band C)
   - Slot 4 → `5C666D` (Band D)
   - Slot 5 → `0F4C5C` (header teal, optional)
5. Leave the other slots and the **Other colors** groups (Data, Structural, Sentiment, Divergent) at their defaults.
6. Click **Apply** (or **Save**) and close the dialog.
7. **Check:** add a clustered column chart with a `Band` legend (§9.2). The legend should read Band A–D in the colours above without any per-series colour changes. If a series still shows a default colour, the visual was created before the theme change; re-create it or set that one colour manually (§9.2 step 7).
8. **Optional:** the theme can be saved as a JSON file (theme dropdown → **Save current theme**) so you can re-apply it to other reports.

**Why keep §9.2 step 7 anyway:** a visual that already exists keeps its colours when the theme changes, so per-visual colours are the fallback.

---

## 6. Step B — Model additions

Home → **Transform data** is **not** needed. Use **Modeling → New table / New column**. Keep new objects in `_Measures` only for measures.

### 6.1 `DIM_ITEM[Total]` (for the “Total” dimension)

```DAX
Total = "Total"
```

Table: `DIM_ITEM`, New column. **Why:** a field parameter needs a real column; one constant column makes “Total” = one bar/row for the whole filtered estate.

**Click path:**

1. Left rail → **Report view**.
2. Data pane (right) → click the table name `**DIM_ITEM**` once (it highlights; the **Table tools** tab appears).
3. Ribbon → **Table tools** → **New column**.
4. In the formula bar, **select everything** (Ctrl+A) and type `Total = "Total"` → **Enter**.
5. The column `Total` appears inside `DIM_ITEM`. Click it → **Column tools** → **Data type: Text**, **Summarization: Don't summarize**.
6. **Check:** Left rail → **Table view** → pick `DIM_ITEM` → scroll right: every row shows `Total`.

### 6.2 `DIM_DAY[Quarter Index]`

```DAX
Quarter Index = DIM_DAY[YEAR_NUM] * 4 + DIM_DAY[QUARTER_NUM]
```

**Why:** `2025 Q4` and `2026 Q1` differ by 1, not by 7 (`20254` vs `20261`).

**Click path:**

1. Data pane → click table `**DIM_DAY**` → **Table tools → New column**.
2. Formula bar → replace with the `Quarter Index = …` line → **Enter**.
3. Click the new column → **Column tools** → **Data type: Whole number**, **Format: General**, **Summarization: Don't summarize**.
4. **Check (Table view):** left rail → **Table view** → `DIM_DAY` → find the rows for 2025-12-31 and 2026-01-01. `Quarter Index` must read **8104** (2025 Q4: 2025×4+4) and **8105** (2026 Q1: 2026×4+1) — they differ by **1**. If not, re-read the formula.

### 6.3 `Slicer Period` (disconnected Year + Quarter)

```DAX
Slicer Period =
SELECTCOLUMNS (
    FILTER (
        SUMMARIZE (
            DIM_DAY,
            DIM_DAY[YEAR_NUM],
            DIM_DAY[QUARTER_NUM],
            DIM_DAY[Year Quarter],
            DIM_DAY[Year Quarter Sort]
        ),
        DIM_DAY[Year Quarter Sort] <= 20264
    ),
    "Year", DIM_DAY[YEAR_NUM],
    "Quarter", "Q" & DIM_DAY[QUARTER_NUM],
    "Quarter No", DIM_DAY[QUARTER_NUM],
    "Year Quarter", DIM_DAY[Year Quarter],
    "Year Quarter Sort", DIM_DAY[Year Quarter Sort]
)
```

**Why separate Year and Quarter:** the wireframe has **Year: 2026** and **Quarter: Q1** chips. **Do not** create a relationship to `DIM_DAY`. Cap `20264` = 2026 Q4 (same as Report 1); raise it if history extends.

Sort **Year Quarter** by **Year Quarter Sort** (Column tools → Sort by column).

**Click path:**

1. **Modeling** tab → **New table** (R7).
2. Formula bar → paste the whole `Slicer Period = …` block → **Enter**. A table icon appears named `Slicer Period` with 5 columns: `Year`, `Quarter`, `Quarter No`, `Year Quarter`, `Year Quarter Sort`.
3. Click `Slicer Period[Year Quarter]` → **Column tools → Sort by column → Year Quarter Sort** (R8).
4. Click `Slicer Period[Quarter]` → **Column tools → Sort by column → Quarter No** (otherwise Q1…Q4 sort alphabetically — fine here, but explicit is safer).
5. Click `Slicer Period[Year]` → **Column tools → Summarization: Don't summarize**, **Data type: Whole number**, **Format: Whole number**, and turn the **thousands separator off** (the comma button). It must read `2026`, not `2,026.00`. Do the same for `Quarter No` and `Year Quarter Sort`.
6. Left rail → **Model view** → confirm **no line** touches `Slicer Period`. If Power BI auto-created one, **right-click the line → Delete**.
7. **Check (Table view):** `Slicer Period` has one row per quarter from the first quarter of data to 2026 Q4.

### 6.4 `Band`

```DAX
Band =
DATATABLE (
    "Band", STRING,
    "Band Label", STRING,
    "Band Sort", INTEGER,
    {
        { "A", "Band A", 1 },
        { "B", "Band B", 2 },
        { "C", "Band C", 3 },
        { "D", "Band D", 4 }
    }
)
```

Sort **Band Label** by **Band Sort**. **Use** `Band Label` **on visuals**; DAX uses `Band[Band]` (letter).

**Click path:**

1. **Modeling → New table** → paste the `Band = DATATABLE(…)` block → **Enter**.
2. Data pane → expand `Band` → click `Band Label` → **Column tools → Sort by column → Band Sort**.
3. Click `Band Sort` → **Column tools → Summarization: Don't summarize**.
4. Model view → leave `Band` with no relationships for now. §7.8 adds a one-row link so a visual can show `Band` beside `DIM_ITEM`. Do not delete that link once it exists.
5. **Check:** Report view → insert a **Slicer** with `Band[Band Label]` → it must list **Band A, Band B, Band C, Band D** in that order. Delete the test slicer.

### 6.5 `Band Metric` (hidden helper)

```DAX
Band Metric =
DATATABLE (
    "Metric", STRING,
    { { "Items" }, { "Net Sales" }, { "Units" }, { "Discounted Net Sales" }, { "Lines" }, { "Label" } }
)
```

Hide table from Report view. **Why:** one `Band Engine` measure, many wrappers (§7).

**Click path:**

1. **Modeling → New table** → paste `Band Metric = DATATABLE(…)` → Enter.
2. Data pane → **right-click** `Band Metric` → **Hide in report view** (R9).
3. Model view → confirm no relationships.

### 6.6 `Mode Toggle`

```DAX
Mode Toggle =
DATATABLE ( "Mode", STRING, "Mode Sort", INTEGER, { { "Count", 1 }, { "%", 2 } } )
```

Sort `Mode` by `Mode Sort`.

**Click path:**

1. **Modeling → New table** → paste `Mode Toggle = DATATABLE(…)` → Enter.
2. Click `Mode Toggle[Mode]` → **Column tools → Sort by column → Mode Sort**.
3. Click `Mode Sort` → **Summarization: Don't summarize**.
4. Model view → no relationships.

### 6.7 Field parameter `Dimension`

**Modeling → New parameter → Fields.** Name: **Dimension**. Add in this order:

| Display | Field |
|---------|--------|
| Total | `DIM_ITEM[Total]` |
| Department | `DIM_ITEM[DEPARTMENT_NM]` |
| Class | `DIM_ITEM[CATEGORY_NM]` |
| Subclass | `DIM_ITEM[SUBCATEGORY_NM]` |
| Size | `DIM_ITEM[SIZE_NM]` |
| Colour | `DIM_ITEM[COLOUR_NM]` |
| Region | `DIM_LOCN[DIVISION_NM]` |
| District | `DIM_LOCN[REGION_NM]` |
| Location Type | `DIM_LOCN[LOCN_TYPE]` |

**Do not** put a hierarchy in the parameter — Power BI cannot. Drill uses a separate clustered column on `Product`; the Dimension chart and Table stay flat (§9.6).

**Click path:**

1. Click the tab **Item Performance Distribution** (the slicer you add in step 6 lands on the page that is open).
2. **Modeling** tab → **New parameter** → **Fields**.
3. In the dialog:
   - **Name:** type `Dimension`.
   - Right-hand list shows all tables → expand `DIM_ITEM` → **drag** `Total` into the **Fields** list on the left (or tick it). Expand and add in this order: `DEPARTMENT_NM`, `CATEGORY_NM`, `SUBCATEGORY_NM`, `SIZE_NM`, `COLOUR_NM`; then `DIM_LOCN` → `DIVISION_NM`, `REGION_NM`, `LOCN_TYPE`.
   - **Add slicer to this page:** look for this checkbox at the bottom of the dialog. **If you cannot see it, skip it** — your Desktop build does not offer it in this dialog. You will add the slicer by hand in step 6.
   - Click **Create**.
4. Power BI creates a table `Dimension` with three columns: `Dimension` (the label), `Dimension Fields` (hidden internal), and `Dimension Order`. It does **not** place a slicer on the page for you.
5. **Rename the labels.** The labels default to the raw column names (`DEPARTMENT_NM` …). Click the table `Dimension` in the Data pane → click the column `Dimension` → the formula bar shows the table's DAX. Replace it with:

```DAX
Dimension = {
    ( "Total",         NAMEOF ( 'DIM_ITEM'[Total] ),           0 ),
    ( "Department",    NAMEOF ( 'DIM_ITEM'[DEPARTMENT_NM] ),   1 ),
    ( "Class",         NAMEOF ( 'DIM_ITEM'[CATEGORY_NM] ),     2 ),
    ( "Subclass",      NAMEOF ( 'DIM_ITEM'[SUBCATEGORY_NM] ),  3 ),
    ( "Size",          NAMEOF ( 'DIM_ITEM'[SIZE_NM] ),         4 ),
    ( "Colour",        NAMEOF ( 'DIM_ITEM'[COLOUR_NM] ),       5 ),
    ( "Region",        NAMEOF ( 'DIM_LOCN'[DIVISION_NM] ),     6 ),
    ( "District",      NAMEOF ( 'DIM_LOCN'[REGION_NM] ),       7 ),
    ( "Location Type", NAMEOF ( 'DIM_LOCN'[LOCN_TYPE] ),       8 )
}
```

   Press **Enter**. The three columns keep their names (`Dimension`, `Dimension Fields`, `Dimension Order`). If Desktop instead shows `Value1 / Value2 / Value3`, press **Ctrl+Z** and re-do the step on the **table** `Dimension` (not on a visual).
6. **Add the slicer by hand:** click the **Item Performance Distribution** tab → click **empty canvas** → Visualizations pane → **Slicer** icon → Build visual → **Field** well ← expand the table `Dimension` → drag the column `**Dimension`** (not `Dimension Fields`) in. Then R12 position (§8.4).
7. **Check with a DAX query (instead of clicking the slicer):**

1. Left rail → **DAX query view** (the bottom icon, a code window). If you cannot see it, enable it under **File → Options and settings → Options → Preview features** (or check the **View** tab), then restart Desktop.
2. Select everything in the query editor (Ctrl+A) and paste:

```DAX
EVALUATE
SELECTCOLUMNS (
    'Dimension',
    "Label", 'Dimension'[Dimension],
    "Sort No", 'Dimension'[Dimension Order]
)
ORDER BY [Sort No] ASC
```

   *(Why the earlier version failed:* `Order` *is a reserved word in DAX queries, so* `[Order]` *could not be resolved. The alias is now* `Sort No`*, and sorting uses the* `ORDER BY` *clause.)*

3. Click **Run**. The result grid must show nine rows in this order:

| Sort No | Label |
|-------|-------|
| 0 | Total |
| 1 | Department |
| 2 | Class |
| 3 | Subclass |
| 4 | Size |
| 5 | Colour |
| 6 | Region |
| 7 | District |
| 8 | Location Type |

4. If the labels show the raw column names (`DEPARTMENT_NM`…) or the rows are out of order, the rename DAX in step 5 was not applied. Re-do step 5.
5. The query view only reads data; it changes nothing in the report. Close it by clicking the **Report view** icon in the left rail.

> The label "Region" is `DIVISION_NM` and "District" is `REGION_NM` — the brief's names differ from the warehouse's. That mapping is deliberate (§2).

### 6.8 Model checks

- `Slicer Period`, `Band`, `Band Metric`, `Mode Toggle` have **no** relationships.  
- Seven original star relationships unchanged.

**How to check (Model view):** left rail → **Model view** (diagram icon). You see boxes for each table. Lines = relationships.

- `Slicer Period`, `Band`, `Band Metric`, `Mode Toggle`, `Dimension` should be **floating boxes with no lines**. If a line exists: **right-click the line → Delete**.
- Click an existing line (e.g. `DIM_ITEM` to `FCT_SALES`) → the **Properties** pane (right) must show **Cardinality: One to many**, **Cross filter direction: Single**, **Make this relationship active: ✓**.
- **Layout tip:** drag the five floating tables into a row at the bottom so they do not hide the star.

---

## 7. Step C — Measures (in this order)

Create all in `_Measures`. Paste, then verify with §7.8 before moving on.

### 7.0A Fast path — create all §7 measures with one DAX query

Instead of typing 44 measures one by one, paste this single script into **DAX query view** and push it into the model. Order does not matter inside the script (DAX resolves the dependencies). The manual route in §7.0 below still works if you prefer it.

**Before you start:** §6 must be finished (tables `Slicer Period`, `Band`, `Band Metric`, `Mode Toggle`, `Dimension`, columns `DIM_ITEM[Total]` and `DIM_DAY[Quarter Index]` exist), and the Report 1 measures `Net Sales`, `Units`, `Discount` still exist in `_Measures`.

**Clicks:**

1. Left rail → **DAX query view** (code-window icon).
2. Open a fresh tab (**+** next to the query tab). **Ctrl+A**, delete anything in it.
3. Copy the whole script below, paste it, click **Run**. A one-row result (`Defined = 1`) means the syntax is valid. Red squiggles = a table/column name does not exist yet (fix §6 first).
4. Look **above the word** `DEFINE` (and above each `MEASURE` line): small grey links appear (CodeLens). Click **Update model: Add all new measures** (wording can be *Update all measures* / *Add new measures*). If only per-measure links appear, click **Update model: Add new measure** on each; no copying needed.
5. Confirm the prompt if Desktop asks. The measures are written into the table named in the script, `_Measures`.
6. Left rail → **Report view** → Data pane → expand `_Measures`: you should see the new names (e.g. `Band Engine`, `Cell A`, `Moved Title`).
7. **Formats do not travel with a query.** Now apply the formats in the §7.0 table (R5), including the **Dynamic** format on `Band Items Value` and `Cell A–D`/`Cell Total`.
8. If you re-run the script later, the CodeLens will say **Overwrite measure** — that is how you update a measure after editing it.

```DAX
// =====================================================================
// Report 2 — all §7 measures (paste in DAX query view, then
// "Update model: Add all new measures")
// =====================================================================
DEFINE
    // ---- 7.1 Period helpers -------------------------------------------
    MEASURE _Measures[Sel Q Idx] =
        VAR _y = SELECTEDVALUE ( 'Slicer Period'[Year] )
        VAR _q = SELECTEDVALUE ( 'Slicer Period'[Quarter No] )
        RETURN
            IF ( NOT ISBLANK ( _y ) && NOT ISBLANK ( _q ), _y * 4 + _q )

    MEASURE _Measures[Selected Period Label] =
        SELECTEDVALUE ( 'Slicer Period'[Year Quarter], "—" )

    MEASURE _Measures[Is Last 4 Quarters] =
        VAR _sel = [Sel Q Idx]
        VAR _this = SELECTEDVALUE ( DIM_DAY[Quarter Index] )
        RETURN
            IF ( NOT ISBLANK ( _sel ) && NOT ISBLANK ( _this ) && _this >= _sel - 3 && _this <= _sel, 1, 0 )

    // ---- 7.2 Page-level helpers ---------------------------------------
    MEASURE _Measures[Item NS Page] =
        VAR _item = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
        RETURN
            CALCULATE (
                [Net Sales],
                ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                REMOVEFILTERS ( FCT_SALES ),
                FILTER ( ALL ( DIM_ITEM[ITEM_ID] ), ISBLANK ( _item ) || DIM_ITEM[ITEM_ID] = _item )
            )

    MEASURE _Measures[Item Lines Page] =
        VAR _item = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
        RETURN
            CALCULATE (
                COUNTROWS ( FCT_SALES ),
                ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                REMOVEFILTERS ( FCT_SALES ),
                FILTER ( ALL ( DIM_ITEM[ITEM_ID] ), ISBLANK ( _item ) || DIM_ITEM[ITEM_ID] = _item )
            )

    MEASURE _Measures[Items With Sales] =
        COUNTROWS (
            FILTER ( VALUES ( DIM_ITEM[ITEM_ID] ), CALCULATE ( COUNTROWS ( FCT_SALES ) ) > 0 )
        )

    // ---- 7.3 Band Engine (core) ---------------------------------------
    MEASURE _Measures[Band Engine] =
        VAR _metric = SELECTEDVALUE ( 'Band Metric'[Metric] )
        VAR _bandKey = SELECTEDVALUE ( Band[Band] )
        -- Days of the period being banded (from Band Value / the slicers). REMOVEFILTERS ( FCT_SALES ) below also clears DIM_DAY, so these days are re-applied by TREATAS.
        VAR _days = VALUES ( DIM_DAY[DAY_KY] )
        -- Stores in the slicer scope (Region, Location Type, District, Location). REMOVEFILTERS ( FCT_SALES ) also clears DIM_LOCN, so they are re-applied by TREATAS.
        VAR _locns = CALCULATETABLE ( VALUES ( DIM_LOCN[LOCN_KY] ), ALLSELECTED ( DIM_LOCN ) )
        VAR _items =
            CALCULATETABLE (
                VALUES ( DIM_ITEM[ITEM_ID] ),
                ALLSELECTED ( DIM_ITEM[ITEM_ID] ),
                ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                ALLSELECTED ( FCT_SALES )
            )
        VAR _scope =
            FILTER (
                ADDCOLUMNS (
                    _items,
                    "@id", DIM_ITEM[ITEM_ID],
                    "@ns",
                        VAR _id = DIM_ITEM[ITEM_ID]
                        RETURN
                            CALCULATE (
                                [Net Sales],
                                ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                                ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                                REMOVEFILTERS ( FCT_SALES ),
                                TREATAS ( _days, FCT_SALES[DAY_KY] ),
                                TREATAS ( _locns, FCT_SALES[LOCN_KY] ),
                                DIM_ITEM[ITEM_ID] = _id
                            ),
                    "@ln",
                        VAR _id = DIM_ITEM[ITEM_ID]
                        RETURN
                            CALCULATE (
                                COUNTROWS ( FCT_SALES ),
                                ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                                ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                                REMOVEFILTERS ( FCT_SALES ),
                                TREATAS ( _days, FCT_SALES[DAY_KY] ),
                                TREATAS ( _locns, FCT_SALES[LOCN_KY] ),
                                DIM_ITEM[ITEM_ID] = _id
                            )
                ),
                [@ln] > 0
            )
        VAR _pairs =
            SELECTCOLUMNS ( _scope, "ITEM_ID", [@id], "NS", [@ns] )
        -- Separate copy, built before the row loop, so each item is compared with the others.
        VAR _nsOnly = SELECTCOLUMNS ( _pairs, "NS2", [NS] )
        VAR _total = SUMX ( FILTER ( _nsOnly, [NS2] > 0 ), [NS2] )
        VAR _banded =
            ADDCOLUMNS (
                _pairs,
                "@band",
                    VAR _n = [NS]
                    VAR _before = SUMX ( FILTER ( _nsOnly, [NS2] > _n ), [NS2] )
                    RETURN
                        IF (
                            _n <= 0,
                            "D",
                            SWITCH (
                                TRUE (),
                                _before < 0.80 * _total, "A",
                                _before < 0.95 * _total, "B",
                                "C"
                            )
                        )
            )
        VAR _hasBand = HASONEVALUE ( Band[Band] )
        VAR _picked =
            FILTER ( _banded, IF ( _hasBand, [@band] = _bandKey, TRUE () ) )
        VAR _ids = SELECTCOLUMNS ( _picked, "ITEM_ID", [ITEM_ID] )
        RETURN
            SWITCH (
                _metric,
                "Items", CALCULATE ( [Items With Sales], KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
                "Net Sales", CALCULATE ( [Net Sales], KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
                "Units", CALCULATE ( [Units], KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
                "Discounted Net Sales",
                    CALCULATE ( [Net Sales], FCT_SALES[DISCOUNT_AMT] > 0, KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
                "Lines", CALCULATE ( COUNTROWS ( FCT_SALES ), KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
                "Label",
                    VAR _cur = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
                    RETURN
                        MAXX (
                            FILTER ( _banded, [ITEM_ID] = _cur ),
                            SWITCH ( [@band], "A", 1, "B", 2, "C", 3, 4 )
                        )
            )

    // ---- 7.4 Period wrapper -------------------------------------------
    MEASURE _Measures[Band Value] =
        VAR _idx = [Sel Q Idx]
        VAR _hasQuarter =
            ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] )
        RETURN
            IF ( _hasQuarter, [Band Engine], CALCULATE ( [Band Engine], DIM_DAY[Quarter Index] = _idx ) )

    // ---- 7.5 Named metrics --------------------------------------------
    MEASURE _Measures[Items By Band] = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Items" )
    MEASURE _Measures[Net Sales By Band] = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Net Sales" )
    MEASURE _Measures[Units By Band] = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Units" )
    MEASURE _Measures[Discounted Net Sales By Band] = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Discounted Net Sales" )
    MEASURE _Measures[Detail Rows] = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Lines" )
    MEASURE _Measures[Band Code (Item)] = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Label" )
    MEASURE _Measures[Items All Bands] = CALCULATE ( [Items By Band], REMOVEFILTERS ( Band ) )

    // ---- 7.6 Mix and penetration --------------------------------------
    MEASURE _Measures[Sales Mix %] =
        DIVIDE (
            [Net Sales By Band],
            CALCULATE ( [Net Sales By Band], REMOVEFILTERS ( Band ) )
        )

    MEASURE _Measures[Units Mix %] =
        DIVIDE (
            [Units By Band],
            CALCULATE ( [Units By Band], REMOVEFILTERS ( Band ) )
        )

    MEASURE _Measures[Discount Penetration By Band] =
        DIVIDE ( [Discounted Net Sales By Band], [Net Sales By Band] )

    MEASURE _Measures[Discount Penetration] =
        DIVIDE ( CALCULATE ( [Net Sales], FCT_SALES[DISCOUNT_AMT] > 0 ), [Net Sales] )

    // ---- 7.7 Count / % toggle, cells and titles -----------------------
    MEASURE _Measures[Is Percent Mode] =
        SELECTEDVALUE ( 'Mode Toggle'[Mode], "Count" ) = "%"

    MEASURE _Measures[Band Items Value] =
        IF (
            [Is Percent Mode],
            DIVIDE ( [Items By Band], [Items All Bands] ),
            [Items By Band]
        )

    MEASURE _Measures[Cell A] = CALCULATE ( [Band Items Value], Band[Band] = "A" )
    MEASURE _Measures[Cell B] = CALCULATE ( [Band Items Value], Band[Band] = "B" )
    MEASURE _Measures[Cell C] = CALCULATE ( [Band Items Value], Band[Band] = "C" )
    MEASURE _Measures[Cell D] = CALCULATE ( [Band Items Value], Band[Band] = "D" )

    MEASURE _Measures[Cell Total] =
        IF (
            [Is Percent Mode],
            IF ( [Items All Bands] > 0, 1 ),
            [Items All Bands]
        )

    MEASURE _Measures[Sales Mix % Band A] = CALCULATE ( [Sales Mix %], Band[Band] = "A" )

    MEASURE _Measures[Dimension Name] =
        VAR _rows =
            SUMMARIZE (
                'Dimension',
                'Dimension'[Dimension],
                'Dimension'[Dimension Fields]
            )
        RETURN
            IF ( COUNTROWS ( _rows ) = 1, MAXX ( _rows, 'Dimension'[Dimension] ), "Total" )
    MEASURE _Measures[Mode Name] = IF ( [Is Percent Mode], "Percentage", "Count" )
    MEASURE _Measures[Page 1 Title] = "Item Performance Distribution – " & [Mode Name]
    MEASURE _Measures[Clustered Title] =
        "Clustered Column – " & [Dimension Name] & " vs Performance Band (" & [Mode Name] & ")"
    MEASURE _Measures[Table Title] =
        "Table Grid – " & [Dimension Name] & " vs Performance Band (" & [Mode Name] & ")"

    // ---- 7.9 Page 2 measures ------------------------------------------
    MEASURE _Measures[Items Pct] = DIVIDE ( [Items By Band], [Items All Bands] )

    MEASURE _Measures[Last Q Idx] = [Sel Q Idx]
    MEASURE _Measures[First Q Idx] = [Sel Q Idx] - 3

    MEASURE _Measures[First Q Label] =
        VAR _i = [First Q Idx]
        RETURN CALCULATE ( SELECTEDVALUE ( DIM_DAY[Year Quarter] ), DIM_DAY[Quarter Index] = _i )

    MEASURE _Measures[Band Code First Q] =
        VAR _i = [First Q Idx]
        RETURN CALCULATE ( [Band Code (Item)], DIM_DAY[Quarter Index] = _i )

    MEASURE _Measures[Band Code Last Q] =
        VAR _i = [Last Q Idx]
        RETURN CALCULATE ( [Band Code (Item)], DIM_DAY[Quarter Index] = _i )

    MEASURE _Measures[Band From] =
        SWITCH ( [Band Code First Q], 1, "Band A", 2, "Band B", 3, "Band C", 4, "Band D" )

    MEASURE _Measures[Band To] =
        SWITCH ( [Band Code Last Q], 1, "Band A", 2, "Band B", 3, "Band C", 4, "Band D" )

    MEASURE _Measures[Band Moved] =
        VAR _f = [Band Code First Q]
        VAR _l = [Band Code Last Q]
        RETURN IF ( NOT ISBLANK ( _f ) && NOT ISBLANK ( _l ) && _f <> _l, 1, 0 )

    MEASURE _Measures[Band Move Direction] =
        VAR _f = [Band Code First Q]
        VAR _l = [Band Code Last Q]
        RETURN IF ( _l < _f, 1, IF ( _l > _f, -1, 0 ) )

    MEASURE _Measures[Move Font Color] =
        VAR _d = [Band Move Direction]
        RETURN SWITCH ( _d, 1, "#2E7D32", -1, "#C62828", "#5C666D" )

    MEASURE _Measures[Move Fill Color] =
        VAR _d = [Band Move Direction]
        RETURN SWITCH ( _d, 1, "#E3F2E5", -1, "#FBE4E4", "#FFFFFF" )

    MEASURE _Measures[Moved Title] =
        VAR _sel = [Sel Q Idx]
        VAR _firstData = CALCULATE ( MINX ( FCT_SALES, RELATED ( DIM_DAY[Quarter Index] ) ), REMOVEFILTERS () )
        VAR _earliest = CALCULATE ( SELECTEDVALUE ( DIM_DAY[Year Quarter] ), REMOVEFILTERS ( DIM_DAY ), DIM_DAY[Quarter Index] = _firstData + 3 )
        RETURN
            SWITCH (
                TRUE (),
                ISBLANK ( _sel ), "Items that moved band – select a Year and Quarter",
                _sel - 3 < _firstData,
                    "Items that moved band – not available for " & [Selected Period Label]
                        & " (needs 4 quarters of history; pick " & _earliest & " or later)",
                "Items that moved band between " & [First Q Label] & " and " & [Selected Period Label]
            )

    MEASURE _Measures[Selected Quarter Title] = "Selected Quarter – " & [Selected Period Label]

EVALUATE
ROW ( "Defined", 1 )
```

**Part 2 — the three Item Sales Detail measures (§13).** Run this later, at §13, the same way (new query tab → paste → Run → *Add all new measures*):

```DAX
DEFINE
    MEASURE _Measures[Item Band (Detail)] =
        IF (
            ISEMPTY ( FCT_SALES ),
            BLANK (),
            VAR _sel = [Sel Q Idx]
            VAR _hasPeriod =
                ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] ) || NOT ISBLANK ( _sel )
            RETURN
                IF (
                    NOT _hasPeriod,
                    BLANK (),
                    IF (
                        HASONEVALUE ( Band[Band] ),
                        SELECTEDVALUE ( Band[Band Label] ),
                        VAR _code =
                            CALCULATE (
                                [Band Code (Item)],
                                REMOVEFILTERS ( FCT_SALES[SALE_DT], FCT_SALES[TRANSACTION_ID], FCT_SALES[LINE_NUM] ),
                                ALLSELECTED ( DIM_ITEM[ITEM_DESC] ),
                                ALLSELECTED ( DIM_LOCN[LOCN_NM] )
                            )
                        RETURN
                            SWITCH ( _code, 1, "Band A", 2, "Band B", 3, "Band C", 4, "Band D" )
                    )
                )
        )

    MEASURE _Measures[Detail Line In Scope] =
        IF (
            ISEMPTY ( FCT_SALES ),
            BLANK (),
            VAR _sel = [Sel Q Idx]
            VAR _hasPeriod =
                ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] ) || NOT ISBLANK ( _sel )
            VAR _inPeriod =
                IF (
                    NOT _hasPeriod,
                    0,
                    IF (
                        ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] ),
                        1,
                        IF ( CALCULATE ( COUNTROWS ( FCT_SALES ), DIM_DAY[Quarter Index] = _sel ) > 0, 1, 0 )
                    )
                )
            RETURN
                IF (
                    _inPeriod = 1,
                    IF (
                        HASONEVALUE ( Band[Band] ),
                        VAR _code =
                            CALCULATE (
                                [Band Code (Item)],
                                REMOVEFILTERS ( FCT_SALES[SALE_DT], FCT_SALES[TRANSACTION_ID], FCT_SALES[LINE_NUM] ),
                                ALLSELECTED ( DIM_ITEM[ITEM_DESC] ),
                                ALLSELECTED ( DIM_LOCN[LOCN_NM] )
                            )
                        RETURN
                            IF ( _code = SWITCH ( SELECTEDVALUE ( Band[Band] ), "A", 1, "B", 2, "C", 3, 4 ), 1 ),
                        1
                    )
                )
        )

    MEASURE _Measures[Filter Summary] =
        "Quarter: " & [Selected Period Label]
            & " | Band: "
            & IF ( HASONEVALUE ( Band[Band] ), SELECTEDVALUE ( Band[Band Label], "Multiple" ), "All" )
            & " | Department: "
            & IF ( ISFILTERED ( DIM_ITEM[DEPARTMENT_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[DEPARTMENT_NM] ), DIM_ITEM[DEPARTMENT_NM], ", " ), "All" )
            & " | Class: "
            & IF ( ISFILTERED ( DIM_ITEM[CATEGORY_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[CATEGORY_NM] ), DIM_ITEM[CATEGORY_NM], ", " ), "All" )
            & " | Subclass: "
            & IF ( ISFILTERED ( DIM_ITEM[SUBCATEGORY_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[SUBCATEGORY_NM] ), DIM_ITEM[SUBCATEGORY_NM], ", " ), "All" )
            & " | Region: "
            & IF ( ISFILTERED ( DIM_LOCN[DIVISION_NM] ), CONCATENATEX ( VALUES ( DIM_LOCN[DIVISION_NM] ), DIM_LOCN[DIVISION_NM], ", " ), "All" )
            & " | District: "
            & IF ( ISFILTERED ( DIM_LOCN[REGION_NM] ), CONCATENATEX ( VALUES ( DIM_LOCN[REGION_NM] ), DIM_LOCN[REGION_NM], ", " ), "All" )
            & " | Location Type: "
            & IF ( ISFILTERED ( DIM_LOCN[LOCN_TYPE] ), CONCATENATEX ( VALUES ( DIM_LOCN[LOCN_TYPE] ), DIM_LOCN[LOCN_TYPE], ", " ), "All" )            & " | Size: "
            & IF ( ISFILTERED ( DIM_ITEM[SIZE_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[SIZE_NM] ), DIM_ITEM[SIZE_NM], ", " ), "All" )
            & " | Colour: "
            & IF ( ISFILTERED ( DIM_ITEM[COLOUR_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[COLOUR_NM] ), DIM_ITEM[COLOUR_NM], ", " ), "All" )
            & " | Location: "
            & IF ( ISFILTERED ( DIM_LOCN[LOCN_NM] ), CONCATENATEX ( VALUES ( DIM_LOCN[LOCN_NM] ), DIM_LOCN[LOCN_NM], ", " ), "All" )

EVALUATE
ROW ( "Defined", 1 )
```

**Common errors when running the script:**

| Message | Fix |
|---------|-----|
| *Cannot find table 'Slicer Period' / 'Band' / 'Mode Toggle' / 'Dimension'* | §6 step for that table is not done yet. |
| *Column 'Quarter Index' cannot be found* | §6.2 not done. |
| *Cannot find name '[Net Sales]'* | The Report 1 measure was deleted. Re-create it: `Net Sales = SUM ( FCT_SALES[NET_SALES_AMT] )` (and `Units = SUM ( FCT_SALES[SOLD_QTY] )`). |
| *Multiple columns cannot be converted to a scalar value* in `Band Engine` | `IF` cannot return a table. Use the `FILTER` form of `_picked` in the script (already corrected). |
| *Cannot find name 'Order' / reserved word* | Do not name a column or alias `Order`; this script does not. |
| No CodeLens links appear | Click once inside the `DEFINE` line, wait 2 seconds, or re-run. If still missing, update Desktop (DAX query view "Update model" needs a recent version) or use the manual route in §7.0. |
| Measures appear in a different table | You pasted a script with a different table name. This script writes to `_Measures`; if you want another home, change the prefix everywhere. |

---

### 7.0 How to enter every measure (read once) — manual alternative

For **each** DAX block below that starts with a name and `=` (for example `Sel Q Idx = …`):

1. Report view → Data pane → **right-click** `_Measures` → **New measure** (R4).
2. Click in the formula bar → **Ctrl+A** → **paste the entire block** (the first line `Name =` is the measure name).
3. If a single block contains several measures (e.g. the `Items By Band = …` group of six lines), **paste and commit one measure at a time** — the formula bar accepts only one measure per commit.
4. **Enter** to commit. No red squiggle = OK.
5. Set its **format** (R5) using the table below.
6. Move on. **Order matters**: a measure that references another one will show a red error until the referenced measure exists. If you hit "Cannot find name '[X]'", create X first.

**Formats to apply (Measure tools → Format).** Grouped by data type. Names inside each group are alphabetical.

| Measure | Format |
|---------|--------|
| `Band Move Direction`, `Band Moved`, `Detail Line In Scope`, `Is Last 4 Quarters`, `Sel Q Idx` | Whole number |
| `Band From`, `Band To`, `Move Font Color`, `Move Fill Color`, `Clustered Title`, `Dimension Name`, `Filter Summary`, `First Q Label`, `Item Band (Detail)`, `Mode Name`, `Moved Title`, `Page 1 Title`, `Selected Period Label`, `Selected Quarter Title`, `Table Title` | Text (nothing to set) |
| `Discounted Net Sales By Band`, `Item NS Page`, `Net Sales By Band` | Currency, 0 decimals (`Item NS Page` and `Net Sales By Band` may use custom `0.00,,"M"`) |
| `Band Code (Item)`, `Band Code First Q`, `Band Code Last Q`, `Detail Rows`, `First Q Idx`, `Item Lines Page`, `Items All Bands`, `Items By Band`, `Items With Sales`, `Last Q Idx`, `Units By Band` | Whole number, thousands separator on |
| `Discount Penetration`, `Discount Penetration By Band`, `Items Pct`, `Sales Mix %`, `Sales Mix % Band A`, `Units Mix %` | Percentage, **1 decimal** |
| `Is Percent Mode` | True/False (nothing to set) |
| `Band Items Value`, `Cell A`, `Cell B`, `Cell C`, `Cell D`, `Cell Total` | **Dynamic**, one measure at a time. Measure tools → **Format** → **Dynamic**. The formula bar splits in two. **Keep** the measure DAX in the top box (do not replace it). In the lower box, the dropdown says **Format** — replace only that expression with `IF ( [Is Percent Mode], "0.0%", "#,0" )` and press Enter. `"0.0%"` is the display when Mode is %. `"#,0"` is the display when Mode is Count. Paste that same Format expression on all six measures. |
| `Band Engine`, `Band Value` | General (helpers — not placed on a visual) |

`Item Band (Detail)`, `Detail Line In Scope`, and `Filter Summary` are created at §13; set their format then.

**Organise (optional but tidy):** select several measures in the Data pane (Ctrl+click) → Measure tools → **Display folder** → type e.g. `1 Period`, `2 Band engine`, `3 Mix`, `4 Page 1 cells`, `5 Page 2`, `6 Detail` → Enter.

### 7.1 Period helpers

```DAX
Sel Q Idx =
VAR _y = SELECTEDVALUE ( 'Slicer Period'[Year] )
VAR _q = SELECTEDVALUE ( 'Slicer Period'[Quarter No] )
RETURN
    IF ( NOT ISBLANK ( _y ) && NOT ISBLANK ( _q ), _y * 4 + _q )
```

```DAX
Selected Period Label =
SELECTEDVALUE ( 'Slicer Period'[Year Quarter], "—" )
```

```DAX
Is Last 4 Quarters =
VAR _sel = [Sel Q Idx]
VAR _this = SELECTEDVALUE ( DIM_DAY[Quarter Index] )
RETURN
    IF ( NOT ISBLANK ( _sel ) && NOT ISBLANK ( _this ) && _this >= _sel - 3 && _this <= _sel, 1, 0 )
```

Use as a **visual filter = 1** on Page 2 visuals that have `DIM_DAY[Year Quarter]` on rows/axis.

### 7.2 Page-level helpers (ignore the dimension on the axis)

```DAX
Item NS Page =
VAR _item = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
RETURN
    CALCULATE (
        [Net Sales],
        ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
        ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
        REMOVEFILTERS ( FCT_SALES ),
        FILTER ( ALL ( DIM_ITEM[ITEM_ID] ), ISBLANK ( _item ) || DIM_ITEM[ITEM_ID] = _item )
    )
```

```DAX
Item Lines Page =
VAR _item = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
RETURN
    CALCULATE (
        COUNTROWS ( FCT_SALES ),
        ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
        ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
        REMOVEFILTERS ( FCT_SALES ),
        FILTER ( ALL ( DIM_ITEM[ITEM_ID] ), ISBLANK ( _item ) || DIM_ITEM[ITEM_ID] = _item )
    )
```

**Why** `ALLSELECTED` **on those columns:** it removes the **visual’s** Department/Region/… grouping but **keeps slicers**. If the Department slicer is set to Apparel, only Apparel items stay in scope. Do **not** use `ALLSELECTED ( FCT_SALES )` here. That gives every item the same page total, so the rank puts them all in Band A. The `FILTER` puts the current item back.

```DAX
Items With Sales =
COUNTROWS (
    FILTER ( VALUES ( DIM_ITEM[ITEM_ID] ), CALCULATE ( COUNTROWS ( FCT_SALES ) ) > 0 )
)
```

### 7.3 `Band Engine` (core)

```DAX
Band Engine =
VAR _metric = SELECTEDVALUE ( 'Band Metric'[Metric] )
VAR _bandKey = SELECTEDVALUE ( Band[Band] )
-- Days of the period being banded (from Band Value / the slicers). REMOVEFILTERS ( FCT_SALES ) below also clears DIM_DAY, so these days are re-applied by TREATAS.
VAR _days = VALUES ( DIM_DAY[DAY_KY] )
-- Stores in the slicer scope (Region, Location Type, District, Location). REMOVEFILTERS ( FCT_SALES ) also clears DIM_LOCN, so they are re-applied by TREATAS.
VAR _locns = CALCULATETABLE ( VALUES ( DIM_LOCN[LOCN_KY] ), ALLSELECTED ( DIM_LOCN ) )
VAR _items =
    CALCULATETABLE (
        VALUES ( DIM_ITEM[ITEM_ID] ),
        ALLSELECTED ( DIM_ITEM[ITEM_ID] ),
        ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
        ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
        ALLSELECTED ( FCT_SALES )
    )
VAR _scope =
    FILTER (
        ADDCOLUMNS (
            _items,
            "@id", DIM_ITEM[ITEM_ID],
            "@ns",
                VAR _id = DIM_ITEM[ITEM_ID]
                RETURN
                    CALCULATE (
                        [Net Sales],
                        ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                        ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                        REMOVEFILTERS ( FCT_SALES ),
                        TREATAS ( _days, FCT_SALES[DAY_KY] ),
                        TREATAS ( _locns, FCT_SALES[LOCN_KY] ),
                        DIM_ITEM[ITEM_ID] = _id
                    ),
            "@ln",
                VAR _id = DIM_ITEM[ITEM_ID]
                RETURN
                    CALCULATE (
                        COUNTROWS ( FCT_SALES ),
                        ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                        ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                        REMOVEFILTERS ( FCT_SALES ),
                        TREATAS ( _days, FCT_SALES[DAY_KY] ),
                        TREATAS ( _locns, FCT_SALES[LOCN_KY] ),
                        DIM_ITEM[ITEM_ID] = _id
                    )
        ),
        [@ln] > 0
    )
VAR _pairs =
    SELECTCOLUMNS ( _scope, "ITEM_ID", [@id], "NS", [@ns] )
-- Separate copy, built before the row loop, so each item is compared with the others.
VAR _nsOnly = SELECTCOLUMNS ( _pairs, "NS2", [NS] )
VAR _total = SUMX ( FILTER ( _nsOnly, [NS2] > 0 ), [NS2] )
VAR _banded =
    ADDCOLUMNS (
        _pairs,
        "@band",
            VAR _n = [NS]
            VAR _before = SUMX ( FILTER ( _nsOnly, [NS2] > _n ), [NS2] )
            RETURN
                IF (
                    _n <= 0,
                    "D",
                    SWITCH (
                        TRUE (),
                        _before < 0.80 * _total, "A",
                        _before < 0.95 * _total, "B",
                        "C"
                    )
                )
    )
VAR _hasBand = HASONEVALUE ( Band[Band] )
VAR _picked =
    FILTER ( _banded, IF ( _hasBand, [@band] = _bandKey, TRUE () ) )
VAR _ids = SELECTCOLUMNS ( _picked, "ITEM_ID", [ITEM_ID] )
RETURN
    SWITCH (
        _metric,
        "Items", CALCULATE ( [Items With Sales], KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
        "Net Sales", CALCULATE ( [Net Sales], KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
        "Units", CALCULATE ( [Units], KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
        "Discounted Net Sales",
            CALCULATE ( [Net Sales], FCT_SALES[DISCOUNT_AMT] > 0, KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
        "Lines", CALCULATE ( COUNTROWS ( FCT_SALES ), KEEPFILTERS ( TREATAS ( _ids, DIM_ITEM[ITEM_ID] ) ) ),
        "Label",
            VAR _cur = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
            RETURN
                MAXX (
                    FILTER ( _banded, [ITEM_ID] = _cur ),
                    SWITCH ( [@band], "A", 1, "B", 2, "C", 3, 4 )
                )
    )
```

**How it works (say this in a demo):**

1. Build the list of items for the **page** (slicers + period).
2. Compute each item’s Net Sales; sort mentally high → low.
3. For each item, add up Net Sales of items **strictly higher**; compare to 80% / 95% of positive-sales total → A / B / C; ≤ 0 → D.
4. If `Band[Band]` is on the visual, keep only that band’s items; otherwise keep all.
5. Re-apply those item IDs on top of the **row’s** filters (`KEEPFILTERS`) and sum the chosen metric.

`_days` **and** `_locns`**:** `REMOVEFILTERS ( FCT_SALES )` clears every table around the fact (day, item, location), not only the fact. The item is put back by `DIM_ITEM[ITEM_ID] = _id`; the quarter by `TREATAS ( _days … )`; the slicer's stores (Region, Location Type, District, Location) by `TREATAS ( _locns … )`. Without `_locns`, picking **Business** in Location Type still ranks items on **all** stores' sales, so the bands barely move (only the final item count drops if an item never sold in those stores).

> If Desktop complains about mixed types in `SWITCH`, split **Label** into its own measure; the other metrics are numeric.

### 7.4 Period wrapper (uses selected quarter when no quarter is on the axis)

```DAX
Band Value =
VAR _idx = [Sel Q Idx]
VAR _hasQuarter =
    ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] )
RETURN
    IF ( _hasQuarter, [Band Engine], CALCULATE ( [Band Engine], DIM_DAY[Quarter Index] = _idx ) )
```

**Rule:** quarter on the axis (Page 2 charts/tables) → use that quarter. No quarter on the visual (Page 1, Page 2 “Selected Quarter” table) → use the **Year/Quarter slicers**.

### 7.5 Named metrics

```DAX
Items By Band = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Items" )
Net Sales By Band = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Net Sales" )
Units By Band = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Units" )
Discounted Net Sales By Band = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Discounted Net Sales" )
Detail Rows = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Lines" )
Band Code (Item) = CALCULATE ( [Band Value], 'Band Metric'[Metric] = "Label" )
```

```DAX
Items All Bands = CALCULATE ( [Items By Band], REMOVEFILTERS ( Band ) )
```

### 7.6 Mix and penetration (must sum to 100% within a category)

```DAX
Sales Mix % =
DIVIDE (
    [Net Sales By Band],
    CALCULATE ( [Net Sales By Band], REMOVEFILTERS ( Band ) )
)
```

```DAX
Units Mix % =
DIVIDE (
    [Units By Band],
    CALCULATE ( [Units By Band], REMOVEFILTERS ( Band ) )
)
```

```DAX
Discount Penetration By Band =
DIVIDE ( [Discounted Net Sales By Band], [Net Sales By Band] )
```

```DAX
Discount Penetration =
DIVIDE ( CALCULATE ( [Net Sales], FCT_SALES[DISCOUNT_AMT] > 0 ), [Net Sales] )
```

Brief: **Discount Penetration = Net Sales on discounted lines ÷ Net Sales.** Put `Discount Penetration By Band` in the **stacked bar tooltips** (the wireframe title mentions it but the bar shows only mix).

### 7.7 Count / % toggle and chart/table cells

```DAX
Is Percent Mode =
SELECTEDVALUE ( 'Mode Toggle'[Mode], "Count" ) = "%"
```

```DAX
Band Items Value =
IF (
    [Is Percent Mode],
    DIVIDE ( [Items By Band], [Items All Bands] ),
    [Items By Band]
)
```

**Dynamic format:** Measure tools → Format → **Dynamic** →  
`IF ( [Is Percent Mode], "0.0%", "#,0" )`

**Table grid columns (one measure each):**

```DAX
Cell A = CALCULATE ( [Band Items Value], Band[Band] = "A" )
Cell B = CALCULATE ( [Band Items Value], Band[Band] = "B" )
Cell C = CALCULATE ( [Band Items Value], Band[Band] = "C" )
Cell D = CALCULATE ( [Band Items Value], Band[Band] = "D" )
```

```DAX
Cell Total =
IF (
    [Is Percent Mode],
    IF ( [Items All Bands] > 0, 1 ),
    [Items All Bands]
)
```

Format Cell Total with the same dynamic format.

```DAX
Sales Mix % Band A = CALCULATE ( [Sales Mix %], Band[Band] = "A" )
```

Header text on the table: **Sales Mix %** (matches the wireframe).

**Dynamic titles:**

```DAX
Dimension Name =
VAR _rows =
    SUMMARIZE (
        'Dimension',
        'Dimension'[Dimension],
        'Dimension'[Dimension Fields]
    )
RETURN
    IF ( COUNTROWS ( _rows ) = 1, MAXX ( _rows, 'Dimension'[Dimension] ), "Total" )
Mode Name = IF ( [Is Percent Mode], "Percentage", "Count" )
Page 1 Title = "Item Performance Distribution – " & [Mode Name]
Clustered Title = "Clustered Column – " & [Dimension Name] & " vs Performance Band (" & [Mode Name] & ")"
Table Title = "Table Grid – " & [Dimension Name] & " vs Performance Band (" & [Mode Name] & ")"

-- Drill-path chart only (§9.6). Shows hierarchy level when Desktop supports ISINSCOPE on titles;
-- also shows the parent name when you drill into one bar (ISFILTERED).
Drill Chart Title =
VAR _level =
    SWITCH (
        TRUE (),
        ISINSCOPE ( DIM_ITEM[ITEM_NM] ), "Item",
        ISINSCOPE ( DIM_ITEM[SUBCATEGORY_NM] ), "Subclass",
        ISINSCOPE ( DIM_ITEM[CATEGORY_NM] ), "Class",
        ISINSCOPE ( DIM_ITEM[DEPARTMENT_NM] ), "Department",
        "Department"
    )
VAR _focus =
    SWITCH (
        TRUE (),
        HASONEVALUE ( DIM_ITEM[ITEM_NM] ), SELECTEDVALUE ( DIM_ITEM[ITEM_NM] ),
        HASONEVALUE ( DIM_ITEM[SUBCATEGORY_NM] ), SELECTEDVALUE ( DIM_ITEM[SUBCATEGORY_NM] ),
        HASONEVALUE ( DIM_ITEM[CATEGORY_NM] ), SELECTEDVALUE ( DIM_ITEM[CATEGORY_NM] ),
        HASONEVALUE ( DIM_ITEM[DEPARTMENT_NM] ), SELECTEDVALUE ( DIM_ITEM[DEPARTMENT_NM] ),
        BLANK ()
    )
RETURN
    "Clustered Column – "
        & _level
        & IF ( NOT ISBLANK ( _focus ), " · " & _focus, "" )
        & " vs Performance Band (" & [Mode Name] & ")"
```

### 7.8 Test matrix (do this before any chart)

**Do this once before the matrix.** `Band` has no column in common with `DIM_ITEM`, so Desktop refuses the visual with *InvalidUnconstrainedJoin* / “Not showing data… not clear how these fields are related.” Add a one-row bridge. Every `Link` value is `1`, so the relationship does **not** filter sales. `Band Engine` still decides which items are A, B, C, or D.

1. **Modeling → New table** (R7). Paste and Enter:

```DAX
Band Link =
DATATABLE ( "Link", INTEGER, { { 1 } } )
```

2. Data pane → click table `**Band**` → **Table tools → New column**. Paste and Enter:

```DAX
Link = 1
```

3. Data pane → click table `**FCT_SALES**` → **Table tools → New column**. Paste and Enter:

```DAX
Link = 1
```

4. Left rail → **Model view**. If Desktop drew its own line between `Band` and `FCT_SALES`, **right-click that line → Delete**.
5. Drag `**Band[Link]**` onto `**Band Link[Link]**`. In the dialog: Cardinality **Many to one** (`*` on `Band`, `1` on `Band Link`), Cross-filter direction **Single** (`Band Link` filters `Band`), Make this relationship active **On** → **Save**.
6. Drag `**FCT_SALES[Link]**` onto `**Band Link[Link]**`. Cardinality **Many to one** (`*` on `FCT_SALES`, `1` on `Band Link`), Cross-filter direction **Single** (`Band Link` filters `FCT_SALES`), active **On** → **Save**. **Single, not Both.** Both sends every band back through `Link = 1`, so Band A, B, C, D and the bold Total all show the same number.
7. Right-click table `**Band Link**` → **Hide in report view**. Right-click column `**Band[Link]`** → **Hide**. Right-click column `**FCT_SALES[Link]`** → **Hide**.

You should see two lines only: `Band` — `Band Link` — `FCT_SALES`. Then build the matrix below.

On a scratch matrix on Page 1:

| Place | Field |
|-------|--------|
| Rows | `DIM_ITEM[DEPARTMENT_NM]` |
| Columns | `Band[Band Label]` |
| Values | `Items By Band`, `Net Sales By Band`, `Sales Mix %` |

**Click path to build the test matrix:**

1. Click tab **Item Performance Distribution** → click **empty canvas**.
2. Visualizations pane → click the **Matrix** icon (grid with headers). Drag its corner handles so it fills most of the canvas (size does not matter for the test).
3. **Build visual** → drag fields:
   - **Rows** ← `DIM_ITEM` → `DEPARTMENT_NM`
   - **Columns** ← `Band` → `Band Label`
   - **Values** ← `_Measures` → `Items By Band`, then `Net Sales By Band`, then `Sales Mix %`.
4. Create **two test slicers**: click empty canvas → **Slicer** icon → drag `Slicer Period` → `Year` into **Field** → Format visual → **Slicer settings → Options → Style: List**. Repeat with `Slicer Period` → `Quarter`. (R16 — you will restyle them properly in §8.) If Year shows `2,026.00`, click `Slicer Period[Year]` in the Data pane → **Column tools** → **Data type: Whole number**, **Format: Whole number**, thousands separator **off**.
5. **Click** `2026` in the Year slicer and `**Q4`** in the Quarter slicer. (Use **Ctrl+click** only if you want several — do not for this test.) The matrix is blank until both are selected. That is expected.
6. Read the matrix: **before** the slicers are picked the cells are blank on purpose (`Sel Q Idx` is blank). After the picks you must see numbers.
7. Add a **District** slicer (temporary): slicer icon → `DIM_LOCN` → `REGION_NM` (the brief's *District*) → used for the "District changes Band A" test below.

Delete the test matrix when §7.8 passes (select it → **Delete**), but **keep the two slicers** — you will restyle them in §8.

**Tick-and-tie:**

| Check | Pass |
|-------|------|
| Sum of the four bands’ items in a row = items with sales in that department | Yes |
| Sum of `Sales Mix %` across A–D in one row ≈ **100%** | Yes |
| Grand-total Net Sales across bands ≈ `Net Sales` for that quarter | Yes |
| Band A share overall ≈ 70–85% of sales | Roughly (rule uses “items **before** crossing 80%”) |
| Change **District** slicer: Band A item count changes | Yes (dynamic band) |
| Change Dimension rows to Region: band counts do **not** reset to 80% per region | Yes (page-level bands) |

If bands look like “~80% inside every department”, ALLSELECTED is not removing the visual dimension — recheck the column lists in `Item NS Page` and `Band Engine`.

**Troubleshooting the test matrix (what to click):**

| Symptom | What to do |
|---------|-----------|
| Matrix is empty | Year **and** Quarter must each have exactly one value picked (click them). Then in the matrix Values well make sure the fields are measures from `_Measures` (calculator icon), not columns. |
| Only `Total` row, no departments | Rows well holds the wrong field. Drag `DIM_ITEM[DEPARTMENT_NM]` in, not `Dimension`. |
| Error icon, *InvalidUnconstrainedJoin* / “not clear how these fields are related” | The `Band Link` bridge above is missing or was deleted. Redo those 7 steps. Do not relate `Band` directly to `DIM_ITEM`. |
| Error icon (⚠ top-left of visual) | Hover it. "Cannot find column/table" → a name/typo in a measure; open the measure (click it in Data pane) and fix. |
| Slow (> 10 s) | See R29 (Performance analyzer). Filter first: pick one Department in a slicer. |
| Band column headers sorted A,C,B,D | `Band Label` not sorted — redo R8 for `Band Label` by `Band Sort`. |
| Year shows `2,026.00` (slicer or Table view) | `Slicer Period[Year]` → Column tools → Data type **Whole number**, Format **Whole number**, thousands separator **off**. Same for `Quarter No` and `Year Quarter Sort` if they show `.00`. |
| Every band column repeats the same number, Total is the same number in bold | Model view → double-click each `Band Link` line → Cross-filter direction **Single** → Save. **Both** is what repeats the values. The bold **Total** column is normal; it adds the four bands. |
| Only **Band A** appears, and its numbers match **Total** with Sales Mix % = 100% | Every item received the same sales total, so none ranked above the others. Replace `Band Engine` with the §7.3 formula again (it now calculates each item’s own Net Sales and ranks a separate `NS2` list). You should then see Band A, B, C, and D. Band A’s sales share should be roughly 70–85%, not 100%. |

### 7.9 Page 2 measures

```DAX
Items Pct = DIVIDE ( [Items By Band], [Items All Bands] )
```

```DAX
Last Q Idx = [Sel Q Idx]
First Q Idx = [Sel Q Idx] - 3
```

```DAX
First Q Label =
VAR _i = [First Q Idx]
RETURN CALCULATE ( SELECTEDVALUE ( DIM_DAY[Year Quarter] ), DIM_DAY[Quarter Index] = _i )
```

```DAX
Band Code First Q =
VAR _i = [First Q Idx]
RETURN CALCULATE ( [Band Code (Item)], DIM_DAY[Quarter Index] = _i )
```

```DAX
Band Code Last Q =
VAR _i = [Last Q Idx]
RETURN CALCULATE ( [Band Code (Item)], DIM_DAY[Quarter Index] = _i )
```

```DAX
Band From =
SWITCH ( [Band Code First Q], 1, "Band A", 2, "Band B", 3, "Band C", 4, "Band D" )

Band To =
SWITCH ( [Band Code Last Q], 1, "Band A", 2, "Band B", 3, "Band C", 4, "Band D" )
```

```DAX
Band Moved =
VAR _f = [Band Code First Q]
VAR _l = [Band Code Last Q]
RETURN IF ( NOT ISBLANK ( _f ) && NOT ISBLANK ( _l ) && _f <> _l, 1, 0 )
```

```DAX
Band Move Direction =
VAR _f = [Band Code First Q]
VAR _l = [Band Code Last Q]
RETURN IF ( _l < _f, 1, IF ( _l > _f, -1, 0 ) )
```

Use for green (up) / red (down) conditional formatting on **To**.

`To` is a text column, so the formatting dialog offers only **Field value** (no *Rules → Based on field*). Field value reads a colour code from a measure. Create two measures that return hex colours:

```DAX
Move Font Color =
VAR _d = [Band Move Direction]
RETURN SWITCH ( _d, 1, "#2E7D32", -1, "#C62828", "#5C666D" )
```

```DAX
Move Fill Color =
VAR _d = [Band Move Direction]
RETURN SWITCH ( _d, 1, "#E3F2E5", -1, "#FBE4E4", "#FFFFFF" )
```

Green = moved up (e.g. C → B), red = moved down. Leave both as **Text** (nothing to format). Do not drop them on a visual.

```DAX
Moved Title =
VAR _sel = [Sel Q Idx]
-- First quarter that has sales (2023 Q1 in this data). A move needs that quarter as "From".
VAR _firstData = CALCULATE ( MINX ( FCT_SALES, RELATED ( DIM_DAY[Quarter Index] ) ), REMOVEFILTERS () )
VAR _earliest = CALCULATE ( SELECTEDVALUE ( DIM_DAY[Year Quarter] ), REMOVEFILTERS ( DIM_DAY ), DIM_DAY[Quarter Index] = _firstData + 3 )
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( _sel ), "Items that moved band – select a Year and Quarter",
        _sel - 3 < _firstData,
            "Items that moved band – not available for " & [Selected Period Label]
                & " (needs 4 quarters of history; pick " & _earliest & " or later)",
        "Items that moved band between " & [First Q Label] & " and " & [Selected Period Label]
    )
```

With 2023 Q1–Q3 selected the table is empty (there is no quarter 3 back to compare with), and the title now says so: *"Items that moved band – not available for 2023 Q2 (needs 4 quarters of history; pick 2023 Q4 or later)"*. From 2023 Q4 onward it reads as before.

```DAX
Selected Quarter Title = "Selected Quarter – " & [Selected Period Label]
```

---

## 8. Step D1 — Page 1 slicers (Row 1 and Row 2)

### 8.1 Canvas positions (1920×1080 — scaled from the 1024×576 wireframe)

| Element | x | y | w | h |
|---------|---|---|---|---|
| Logo | 56 | 18 | 200 | 66 |
| Title card (`Page 1 Title`) | 520 | 18 | 880 | 52 |
| Subtitle text box | 520 | 70 | 880 | 36 |
| Orange rule (line) | 40 | 112 | 1840 | 13 |
| Year slicer | 56 | 130 | 290 | 38 |
| Quarter slicer | 362 | 130 | 290 | 38 |
| Department | 666 | 130 | 277 | 38 |
| Subclass | 960 | 130 | 292 | 38 |
| Region | 1269 | 130 | 285 | 38 |
| Location Type | 1571 | 130 | 285 | 38 |
| “Dimension” label | 50 | 200 | 130 | 32 |
| Dimension buttons (9) | 185 | 196 | 1450 | 40 |
| Count / % toggle | 1663 | 196 | 220 | 40 |
| Reset filters | 1760 | 250 | 120 | 28 |
| Clustered column | 41 | 285 | 915 | 380 |
| Stacked bar | 982 | 285 | 897 | 380 |
| Table grid | 41 | 690 | 1838 | 340 |

**How to type the positions (every row of the table above):**

1. Select the visual (click it once; handles appear).
2. Visualizations pane → **Format visual** (paintbrush) → **General** sub-tab (the cog icon beside *Visual*).
3. Expand **Properties** → **Size** → set **Width** and **Height**; **Position** → set **Horizontal** (= x) and **Vertical** (= y). Press **Tab** after each number.
4. Next visual. (Tip: build slicers first, then charts; set sizes right after inserting each visual.)

Reuse the same grid on Page 2 where applicable. **Order of work on Page 1:** header (§9.1) → slicers Row 1 (§8.2) → Row 2 (§8.4–8.5) → charts (§9.2–9.4) → table.

### 8.2 Row 1 — six dropdown slicers

**Build the first slicer (Year) fully, then clone it five times.**

*Year slicer — step by step:*

1. Page tab **Item Performance Distribution** → **click empty canvas**. (Re-use the test Year slicer from §7.8: click it. Otherwise: **Slicer** icon in Visualizations.)
2. Build visual → **Field** well: `Slicer Period` → `Year` (only one field in the well).
3. **R12:** Width `290`, Height `38`, Horizontal `56`, Vertical `130`.
4. Format visual → **Visual** tab → **Slicer settings → Options → Style = Dropdown**.
5. **Slicer settings → Selection → Single select = On; Show "Select all" option = Off** (and *Require single selection* On if shown) — R16.
6. **Slicer header**: toggle **On** → **Title text**: `Year` → **Font** Segoe UI Semibold, **Size** 11, **Font color** `#0F4C5C`. (This replaces the optional "Department: All" trick; see step 9 if you want the chip text.)
7. **Values** card: **Font color** `#0F4C5C`, **Size** 11.
8. **General → Effects**: **Background** On → colour `#FFF8EC`, transparency 0%. **Border** On → colour `#E5E5E5`, **radius** 4. (A 3-px *top* border in orange cannot be applied to a slicer on its own — instead add the thin orange rectangle in §9.5.)
9. *Optional chip text:* **General → Title → Text → fx** → *Field value* → pick a measure you create like:

   `Department Chip = "Department: " & IF ( ISFILTERED ( DIM_ITEM[DEPARTMENT_NM] ), SELECTEDVALUE ( DIM_ITEM[DEPARTMENT_NM], "Multiple" ), "All" )`
     and hide the **Slicer header** so the title is the only label. (Skip this on Year/Quarter.)
10. In the slicer click **2026** (default).

*Clone it:*
11. **Ctrl+C**, **Ctrl+V** five times (or **Home → Format painter**, R27, if you inserted fresh slicers).
12. For each copy: select it → Build visual → **Field** → drag out the old field, drag in the new one (see table below) → R12 position → rename the Slicer header text.

| Slicer | Field | Selection |
|--------|--------|-----------|
| Year | `Slicer Period[Year]` | **Single select**, default **2026**, “Select all” off |
| Quarter | `Slicer Period[Quarter]` | **Single select**, default **Q4**, “Select all” off |
| Department | `DIM_ITEM[DEPARTMENT_NM]` | Multi |
| Subclass | `DIM_ITEM[SUBCATEGORY_NM]` | Multi |
| Region | `DIM_LOCN[DIVISION_NM]` | Multi |
| Location Type | `DIM_LOCN[LOCN_TYPE]` | Multi |

Dark teal “selected” look for Year/Quarter: Format → Values → **Selected items** fill `#18687B`, text white (works best in **Tile** style; dropdown closed state is cream — either is acceptable if behaviour is right).

**Per-slicer click summary (what changes from the Year slicer):**

| Slicer | Build visual → Field | Header text | Single select | Position (x, y) |
|--------|---------------------|-------------|---------------|-----------------|
| Year | `Slicer Period[Year]` | Year | **On**, Select all Off | 56, 130 |
| Quarter | `Slicer Period[Quarter]` | Quarter | **On**, Select all Off | 362, 130 |
| Department | `DIM_ITEM[DEPARTMENT_NM]` | Department | Off (multi) | 666, 130 |
| Subclass | `DIM_ITEM[SUBCATEGORY_NM]` | Subclass | Off | 960, 130 |
| Region | `DIM_LOCN[DIVISION_NM]` | Region | Off | 1269, 130 |
| Location Type | `DIM_LOCN[LOCN_TYPE]` | Location Type | Off | 1571, 130 |

For the four multi-select slicers: **Slicer settings → Selection → Single select = Off**, and keep **Show "Select all" option = On** (so users can clear). Leave them with **nothing selected** = All.

**Check:** pick Year 2026 + Quarter Q4; open the Department dropdown → all six departments tick-able; close; nothing greys out unexpectedly.

**Delete** the temporary District slicer from §7.8 now (District goes in the optional panel, §8.3/§12.2).

**Why Year + Quarter are single-select and strict:** Band, Sel Q Idx, and Last-4 maths all need exactly one quarter.

### 8.3 Extra filters from the brief (Class, Size, Colour, District, Location)

The wireframe row has room for six chips only. The brief still lists these as filters. Do **both**:

1. **Filters pane** (page-level): add `DIM_ITEM[CATEGORY_NM]`, `SIZE_NM`, `COLOUR_NM`, `DIM_LOCN[REGION_NM]`, `LOCN_NM` — users can use the pane.
2. **“More filters” panel** (optional, §12.2): five dropdown slicers on a rectangle, shown/hidden with a bookmark.

**Click path for the Filters pane (option 1):**

1. Page 1 → **click empty canvas** → open the **Filters** pane (View → Filters if hidden).
2. Under **Filters on this page**, drag in from the Data pane: `DIM_ITEM[CATEGORY_NM]`, `DIM_ITEM[SIZE_NM]`, `DIM_ITEM[COLOUR_NM]`, `DIM_LOCN[REGION_NM]`, `DIM_LOCN[LOCN_NM]`.
3. Leave each as **Basic filtering** with *(All)* — users tick values here. Hover a filter card and click the **eye** icon to hide it from viewers if you prefer the slicer panel instead.
4. **Why page level:** these then filter every visual on Page 1, exactly like a slicer, but cost no canvas space.

### 8.4 Row 2 — Dimension buttons

1. Page 1 has the Dimension slicer you added in §6.7 step 6. **Click it.** If it is missing, add it again: click empty canvas → **Slicer** icon → **Field** ← `Dimension` table → the column `Dimension` (not `Dimension Fields`).
2. **R12:** Horizontal `185`, Vertical `196`, Width `1450`, Height `40`.
3. Format visual → **Visual** → **Slicer settings → Options**: **Style = Tile**, **Orientation = Horizontal**. (Orientation sits next to Style in the same *Options* group; if not shown, switch Style to Tile first.)
4. **Slicer settings → Selection**: **Single select = On**, **Show "Select all" = Off**.
5. **Slicer header**: **Off** (the text box "Dimension" acts as the label).
6. **Values** card → **Font color** `#0F4C5C`, **Size** 11. **Background** `#FFFFFF`. **Border** → colour `#18687B`.
7. **Values → Selected items** (or *Selected state*): **Background** `#18687B`, **Font color** `#FFFFFF`. If that control is not in this Desktop build, leave the tile as it is and continue. Selected-tile colour can be done later with a Button slicer.
8. **Tile spacing:** *Items → Padding* 6 so 9 tiles fit one row; if they wrap onto two lines, widen the visual (max 1450) or reduce font to 10.
9. Click **Department** tile → it becomes the default (selected).
10. **Insert → Text box** → type `Dimension` → colour `#5C666D`, bold, size 12 → R12: x `50`, y `200`, W `130`, H `32`.
11. **Order of tiles:** if they do not follow Total → Location Type, the field parameter order column is wrong: Data pane → table `Dimension` → click `Dimension` column → **Column tools → Sort by column → Dimension Order**.

### 8.5 Count / % toggle

1. **Easiest:** click the Dimension slicer → **Ctrl+C → Ctrl+V**, drag the copy to the right. Build visual → **Field**: drag `Dimension` out, drag `**Mode Toggle` → `Mode`** in. (Or use **Format painter**, R27.)
2. **R12:** Horizontal `1663`, Vertical `196`, Width `220`, Height `40`.
3. Format visual → Slicer settings: **Style = Tile**, **Orientation = Horizontal**; **Selection → Single select On**, **Select all Off**.
4. Click **Count** tile → default. (Tiles appear in the order Count, % because `Mode` is sorted by `Mode Sort`.)
5. Same colours as Row 2 (active tile `#18687B` / white text). If Selected items is not available, skip the colour.
6. **Check:** click `%` → that tile is the only one selected. Nothing else changes yet (no visual uses `Mode` until §9).

### 8.6 Interactions

**Format → Edit interactions:** for each slicer, set **None** on **other slicers** (same rule as Report 1) and **Filter** on the three chart/table visuals. Exception: Year ↔ Quarter may stay default (they share `Slicer Period`).

**Sync slicers** (View → Sync slicers): sync Year, Quarter, Mode Toggle, Department, Region, Location Type, Subclass to Page 2 (visible on both).

**Click path — Edit interactions** *(do this after §9 visuals exist, otherwise there is nothing to switch off)*:

1. Select the **Year** slicer → ribbon **Format** tab → **Edit interactions**.
2. On each **other slicer** click the **None** icon (⊘) in its top-right corner.
3. On each of the three Page 1 data visuals (clustered column, stacked bar, table) make sure **Filter** (funnel) is selected.
4. Click **Edit interactions** again to exit. Repeat for Quarter, Department, Subclass, Region, Location Type, Dimension and Mode.
   - **Exception:** Year and Quarter do **not** need *None* between them; they do not filter each other (they belong to a disconnected table, but the row is harmless).
   - **Dimension and Mode slicers** must stay on **Filter** for the three data visuals (they work through the field parameter and `Mode Toggle`), but still set them to **None** on the *other slicers*.

**Click path — Sync slicers** *(do this after Page 2 slicers are created, §10.2)*:

1. Page 1 → **View → Sync slicers** → the pane opens on the right.
2. Click the **Year** slicer on the canvas. The pane shows two pages with tick boxes under **Sync** and **Visible**.
3. Tick **Sync** for **Quarterly Distribution** and tick **Visible** (a Year slicer will appear on Page 2). Leave **Item Sales Detail** unticked.
4. Repeat with **Quarter**, **Mode Toggle**, **Department**, **Subclass**, **Region**, **Location Type**.
5. Test: change Year on Page 1, go to Page 2 — it follows.

---

## 9. Step D2 — Page 1 visuals

### 9.1 Header card

**Click path:**

1. Page 1 → **click empty canvas** → Visualizations pane → **Card** icon (the **new Card** icon, a rounded rectangle with a number; if you see an older "123" icon it works as well).
2. Build visual → drag `_Measures` → `Page 1 Title` into the **Field** well (new Card) / **Fields** well (old card).
3. R12: x `520`, y `18`, W `880`, H `52`.
4. Format visual → **Visual** tab: **Callout value** (or *Data label*) → **Font** Segoe UI Semibold, **Size** `26`, **Color** `#0F4C5C`, **Horizontal alignment** Center. **Label / Category label** → **Off**. **Reference labels** (new card) → Off.
5. **General → Effects**: **Background** Off (transparent), **Border** Off.
6. **Insert → Text box** → type: `ABC banding of items by Net Sales, recalculated in the current filter context` → select the text → size `14`, colour `#5C666D`, centre-aligned (mini-toolbar). R12: x `520`, y `70`, W `880`, H `36`.
7. **Insert → Shapes → Line** (horizontal) → R12: x `40`, y `112`, W `1840`. Desktop rejects a line **Height of 12 or less**, so set **Height** `13` (or the smallest number it accepts). The orange thickness is not Height. Format → **Style → Line color** `#F2A33A`, **Weight** `3` px. Weight is the visible stroke.
8. **Check:** header shows "Item Performance Distribution – Count" (and "… – Percentage" when you click `%`; this works only after §7.7 measures exist and the `%` tile of the Mode slicer is clicked).

Card → `Page 1 Title`. No category label, font ~26 bold `#0F4C5C`, centred.  
Text box under it: “ABC banding of items by Net Sales, recalculated in the current filter context”.

### 9.2 Clustered column

**Click path:**

1. Page 1 → click empty canvas → Visualizations → **Clustered column chart** icon.
2. Build visual wells:
   - **X-axis**: drag the `**Dimension`** field (from the table `Dimension` — expand it, use the column `Dimension`, not `Dimension Fields`). The chip shows the parameter name.
   - **Legend**: drag `Band` → `Band Label`.
   - **Y-axis**: drag `_Measures` → `Band Items Value`.
3. R12: x `41`, y `285`, W `915`, H `380`.
4. **Check before styling:** click the **Department** tile on the Dimension slicer. You should see 6 groups of 4 coloured columns. **Business** and **Warehouse** are `Location Type`, the last button. The chart shows only the one dimension that button has selected. Click **Region** or **Total** and the groups change. Total shows 4 columns (A–D).
5. **Title:** click `Dimension Name` in the Data pane and replace the formula with the block in §7.7 (it must list both `Dimension` and `Dimension Fields`). Then Format visual → General → Title → **On** → **fx** → *Field value* → `Clustered Title` (R13). Font colour `#0F4C5C`, **Bold**, size 14. `SELECTEDVALUE` on `Dimension` alone fails: that column is only half of the field parameter’s key.
6. **Legend:** Visual → **Legend** → **Position: Top right**; text size 10.
7. **Band colours (do this once):** Visual → **Columns** → **Colors** → you see one colour swatch per legend entry: **Band A** `#18687B`, **Band B** `#4F98AB`, **Band C** `#FFA62B`, **Band D** `#5C666D`. Click each swatch → **Custom color** → type the hex → Done. (If you set the theme colours in §5.2 this is already right.)
8. **X-axis:** Visual → **X axis** → **Title** Off (the field parameter label would repeat); font size 10. **Y-axis:** **Title** Off (the chart title already says Count/Percentage), show **gridlines** light grey `#E5E5E5`.
9. **Data labels (optional):** Visual → **Data labels** → On; **Font size** 9; **Display units: None**.
10. **Interaction:** none yet; interactions are set in §8.6.
11. **Why not a Y-axis title?** The wireframe says "Items" / "% of Items", but one chart cannot switch an axis title with the mode through the UI. The dynamic **chart title** carries the unit instead.

| Well   | Field                             |
| ------ | --------------------------------- |
| X-axis | `**Dimension**` (field parameter) |
| Legend | `Band[Band Label]`                |
| Y-axis | `Band Items Value`                |

Format:

- Title (fx) → measure `Clustered Title`.  
- Y-axis title: show; set text via two options — simplest: **Items** if you leave it static, or use bookmark text; recommended: **hide** axis title and put units in the chart title (the dynamic title already says Count/Percentage).  
- Legend top right; band colours §5.  
- Data labels optional.

### 9.3 Stacked bar (Sales Mix % + Discount Penetration)

**Click path:**

1. Click empty canvas → Visualizations → **Stacked bar chart** (horizontal bars, **not** "100% stacked bar").
2. Build visual wells: **Y-axis** ← `Dimension`; **Legend** ← `Band[Band Label]`; **X-axis** ← `_Measures` → `Sales Mix %`; **Tooltips** ← `Discount Penetration By Band`, `Items By Band`, `Net Sales By Band` (drag each into the Tooltips well).
3. R12: x `982`, y `285`, W `897`, H `380`.
4. **Title:** Format → General → Title **On**, text `Stacked Bar – Sales Mix % and Discount Penetration` (static).
5. **X axis:** Visual → **X axis** → **Range → Minimum 0, Maximum 1** (the measure is a fraction, 1 = 100%) → **Values → Display units: None**; **Title On**, text `Sales Mix %`.
6. **Y axis:** **Title Off**; font 10. Turn **Y axis → Reverse order** On if you want Total/first category at the top.
7. **Legend / colours:** same four colours as §9.2 (Visual → **Bars** → **Colors**). **Legend** Off if you want fewer repeated legends (the left chart shows it).
8. **Data labels:** On, **Display units: None**, 0% format (inherits from the measure).
9. **Check:** each bar's four segments end at exactly 100%. Hover a segment: tooltip shows **Discount Penetration By Band**.

| Well | Field |
|------|--------|
| Y-axis | `Dimension` |
| Legend | `Band[Band Label]` |
| X-axis | `Sales Mix %` |
| Tooltips | `Discount Penetration By Band`, `Items By Band`, `Net Sales By Band` |

Chart type: **Stacked bar chart** (not 100%). X-axis 0–100%, title **Sales Mix %**. Title static: **Stacked Bar – Sales Mix % and Discount Penetration**.

### 9.4 Table grid (flat)

**Click path:**

1. Click empty canvas → Visualizations → **Table** icon.
2. Build visual → **Columns** well (called *Columns* in Table). Drag in this order:
   1. `Dimension` (the field-parameter column)
   2. `Cell A`
   3. `Cell B`
   4. `Cell C`
   5. `Cell D`
   6. `Cell Total`
   7. `Sales Mix % Band A`
3. **Rename headers (R14):** double-click each chip → `Dimension`, `Band A`, `Band B`, `Band C`, `Band D`, `Total`, `Sales Mix %`.
4. R12: x `41`, y `690`, W `1838`, H `340`.
5. **Title:** General → Title **On** → **fx** → `Table Title`; colour `#0F4C5C`, bold.
6. **Header style:** Format visual → Visual → **Column headers** → **Background** `#0F4C5C`, **Font color** `#FFFFFF`, **Bold**, **Size** 12.
7. **Rows:** Visual → **Grid** → **Row padding** 4; **Values** → **Alternate background color** On → `#FFF8EC`; text `#0F4C5C`, size 11.
8. **Totals:** Visual → **Totals** → **On**; **Label**: `Total`; make it bold with fill `#E8F1F4`.
9. **Column widths:** Visual → **Column headers** (or *Specific column*) → drag column edges in the visual; make *Dimension* wider.
10. **Check:** the **Total** row at the bottom shows the page-level totals; in Count mode `Cell A + B + C + D = Cell Total` on each row.

**Bottom note:** Insert → **Text box** → type `Drill up / down: Department → Class → Subclass → Item` → italic, grey `#5C666D` → place under the table (y ≈ 1040). That caption points at the **Drill path** clustered column in §9.6 — keep this grid as a **flat Table**.

**Keep this visual as a Table** with `Dimension` only (no Class/Subclass/Item underneath). Do **not** convert it to a Matrix. Drill is on a second chart (§9.6), so Size/Colour never expand into Class here.

| Column order | Field | Header (rename) |
|--------------|--------|-----------------|
| 1 | `Dimension` | **Dimension** |
| 2–5 | `Cell A` … `Cell D` | **Band A** … **Band D** |
| 6 | `Cell Total` | **Total** |
| 7 | `Sales Mix % Band A` | **Sales Mix %** |

Format: header fill `#0F4C5C`, white bold text; alternating cream rows; **Totals ON** (label “Total”). Title fx → `Table Title`.

### 9.5 Formatting touches from the wireframe

**How to get a 3-px orange top border on each container (Power BI has no "top border only"):**

1. **Insert → Shapes → Rectangle** → R12: width = the visual's width, height `3`, x = the visual's x, y = the visual's y − 3 (e.g. for the clustered column: W `915`, H `3`, x `41`, y `282`).
2. Format → **Style** → **Fill** `#F2A33A`, **Border** Off.
3. Select the rectangle → Format → **Bring forward** (or use Selection pane order) so it sits above the visual's top edge.
4. Repeat for the stacked bar (x `982`, y `282`, W `897`) and the table (x `41`, y `687`, W `1838`).
5. **Container look for each chart/table:** Format visual → **General → Effects** → **Background** On `#FFFFFF`; **Border** On `#E5E5E5`, width 1; **Shadow** Off.

- Cards/containers: white fill, 1 px `#E5E5E5`, **top border 3 px** `#F2A33A`.  
- Chart titles dark teal bold.  
- Footnote text box under the table: `Drill up / down: Department → Class → Subclass → Item` (italic, grey) — refers to the Drill path chart (§9.6).

### 9.6 Two clustered columns + flat Table (recommended)

**Idea in one sentence:** keep your current Dimension chart and flat Table; **duplicate** the clustered column; change the **copy** into a drill chart on `Product`; use two buttons so only one chart shows at a time.

| Button | What you see on the left | Table | Dimension tiles |
|--------|--------------------------|-------|-----------------|
| **By Dimension** | Original clustered column (`Dimension` on X-axis) | Flat Table | Visible — change Size/Colour/… |
| **Drill path** | Duplicated clustered column (`Product` on X-axis) | Same Table stays visible | Hidden (drill does not use them) |

Stacked bar: leave as-is (always on `Dimension`). Page filters and Count/% always apply.

**Do not rename** anything in the Selection pane (on your build that also overwrites the chart title / breaks fx titles). Tell the two charts apart by title and X-axis field.

---

#### 9.6.1 Clean the Dimension chart and Table (5 minutes)

**A — Clustered column you already built (§9.2)**

1. Click the left clustered column chart.
2. Open **Build visual → X-axis**.
3. You must see **only one chip**: `Dimension`.
4. If you also see `CATEGORY_NM`, `SUBCATEGORY_NM`, or `ITEM_NM` (or `Product`): click the **X** on each of those chips and remove them.
5. Check: **Legend** = `Band Label`, **Y-axis** = `Band Items Value`.
6. Format visual → **General → Title**: still **On**, still **fx** → `Clustered Title` (dynamic). If the title is plain text by mistake, set **fx** again to `Clustered Title`.

**B — Table grid (§9.4)**

1. Click the bottom grid.
2. If it is a **Matrix**: Visualizations pane → click the **Table** icon to convert it back.
3. **Columns** well must be only: `Dimension`, `Cell A`, `Cell B`, `Cell C`, `Cell D`, `Cell Total`, `Sales Mix % Band A`.
4. Remove any Class / Subclass / Item fields from the table.
5. Title still **fx** → `Table Title`.

**C — Stacked bar:** no change.

**Check:** click Dimension **Size**, then **Colour**. Both the left chart and the table must regroup. No Class under a Size row.

---

#### 9.6.2 Duplicate the clustered column (this creates the drill chart)

Yes — **duplicate** the chart. Do not start from a blank visual if you can avoid it (copy keeps colours and size).

1. Click the **Dimension** clustered column (the one with fx title).
2. **Ctrl+C**, then **Ctrl+V**. A second clustered column appears (slightly offset).
3. Drag the **copy** so it sits exactly on top of the original:
   - Format → **General → Properties → Position**: x `41`, y `285`
   - **Size**: width `915`, height `380`
   - (Same numbers as §9.2.)
4. You now have two charts in the same rectangle. You will hide one with bookmarks later.

**Change only the copy into the drill chart:**

5. Click the **copy** (the one you will turn into drill — if unsure, click the topmost chart in the stack; or temporarily drag one aside, edit it, then put it back).
6. Build visual → **X-axis**:
   - Click **X** on the `Dimension` chip to remove it.
   - From Data pane → `DIM_ITEM` → drag the **`Product`** hierarchy (the hierarchy icon, not a single column) into **X-axis**.
7. Leave **Legend** = `Band Label`, **Y-axis** = `Band Items Value` (already there from the copy).
8. **Dynamic title (current drill level):**
   1. Data pane → right-click `_Measures` → **New measure**. Paste `Drill Chart Title` from §7.7 (ISINSCOPE for level + optional parent name + Count/%). Enter.
   2. Click the **drill chart copy** → Format → **General → Title** → **On** → **fx** → *Field value* → `_Measures` → `Drill Chart Title` → OK.
   3. **Test:** at the top (departments) the title should read like *Clustered Column – Department vs Performance Band (Count)*. **Go to next level** once → expect *Class*; again → *Subclass*; again → *Item*. Count/% should still flip the ending.
   4. **If the level word never changes** (stays on Department): that is a Power BI limit — chart **titles** often do not get hierarchy row context, so `ISINSCOPE` stays false. Fallbacks:
      - **A (simple):** set a static title `Clustered Column – Department → Class → Subclass → Item vs Performance Band` and keep Count/% out of this title, **or**
      - **B (still dynamic for Count/% only):**  
        `Drill Chart Title = "Clustered Column – Department → Item vs Performance Band (" & [Mode Name] & ")"`
      - **C (level always works):** put a **Card** just above the chart with `Drill Chart Title`, turn the chart Title **Off**, and set **Format → Edit interactions** so the drill chart **filters** the card (funnel on). Cards can pick up drill filters better on some builds; if the card also sticks, use A or B.
9. Format visual → **General → Header icons → Icons**: turn **On** Drill up, Drill down, Go to next level / Show next level, Expand all (names vary slightly by version).
10. Hover the copy → click **Drill up** (↑) until the X-axis shows **department** names (Apparel, …).
11. Optional: drag the copy 20 px right so you can see both charts for a moment, confirm:
    - Original: fx title still uses `Clustered Title`; X-axis = `Dimension`.
    - Copy: fx title uses `Drill Chart Title`; X-axis = `Product`.
    Then put the copy back to x `41`, y `285`.

---

#### 9.6.3 Bookmarks (show one chart at a time)

1. Ribbon **View** → tick **Selection** and **Bookmarks** (both panes open).
2. In **Selection**, find the two clustered column rows (same default names like “Clustered column chart” / “Clustered column chart 2”). Click each row once: the matching chart highlights on the canvas so you know which is which. Remember:
   - Chart whose Build well shows **`Dimension`** = Dimension chart.
   - Chart whose Build well shows **`Product`** = Drill chart.

**Bookmark 1 — By Dimension**

3. In Selection, set eyes like this:
   - Dimension chart (`Dimension` on axis) → **eye open** (visible)
   - Drill chart (`Product` on axis) → **eye closed** (hidden)
   - Dimension slicer (the Total/Department/Size tiles) → **eye open**
   - “Dimension” **text box** (the label next to the tiles) → **eye open**
   - Table → **eye open**
4. Click **empty canvas** (nothing selected).
5. Bookmarks pane → **Add**.
6. Double-click the new bookmark → rename `View – Dimension` → Enter.
7. Click **⋯** next to that bookmark:
   - **Data** → **Off** (unticked) — view buttons must not clear filters
   - **Display** → **On**
   - **Current page** → **On**
   - Prefer **Selected visuals**: in Selection, Ctrl+click only the two clustered columns + Dimension slicer + Dimension text box → then **⋯ → Update**. (Keeps More filters panel / other eyes alone.)
8. Click **⋯ → Update** once more so the eye state is stored.

**Bookmark 2 — Drill path**

9. In Selection, set eyes like this:
   - Dimension chart → **eye closed**
   - Drill chart → **eye open**
   - Dimension slicer → **eye closed**
   - “Dimension” text box → **eye closed**
   - Table → **eye open** (still shows last Dimension grouping — fine)
10. Empty canvas → Bookmarks → **Add** → rename `View – Hierarchy`.
11. **⋯** → Data **Off**, Display **On**, Current page **On**, **Selected visuals** = the **same** set as step 7 → **Update**.

**Test the bookmarks (before buttons):** click `View – Dimension` in the pane, then `View – Hierarchy`. The left chart should swap; Dimension tiles + label show only in By Dimension.

**Important — Reset vs Drill path:** `Reset – Page 1` used to be **Display Off**, so it only cleared filters and **left** the slicer/label hidden if you were on Drill path. That is wrong. After the two view bookmarks exist, **re-update Reset** so it also restores the By Dimension layout (§12.1 and the fix table in §9.6.6).

---

#### 9.6.4 Buttons

1. **Insert → Buttons → Blank**.
2. Position near Count/% (adjust if needed): x `1180`, y `250`, W `120`, H `28`.
3. Format button → **Style → Text** On → `By Dimension`; font white; **Fill** `#0F4C5C`.
4. **Action** On → **Type: Bookmark** → **Bookmark: View – Dimension**.
5. Insert a second Blank button: x `1310`, y `250`, W `110`, H `28`.
6. Text `Drill path`; Fill `#FFF8EC`; Border `#0F4C5C`; font `#0F4C5C`.
7. **Action** → Bookmark → `View – Hierarchy`.
8. In Desktop, **Ctrl+click** each button to test (plain click only selects the button).
9. Leave the page on **By Dimension**. **Ctrl+S**.

---

#### 9.6.5 How to use Drill path (after it works)

1. Ctrl+click **Drill path**.
2. Hover the left chart → use:
   - **Drill down** (single ↓) then click a department bar → that department’s classes
   - **Go to next level** → every bar becomes Class, then Subclass, then Item
   - **Drill up** (↑) → go back
3. Path: **Department → Class → Subclass → Item**.
4. Year / Location Type / etc. still filter and recalculate bands.
5. Ctrl+click **By Dimension** to return to Size/Colour/Total tiles and the original chart.

---

#### 9.6.6 If something looks wrong

| Problem | Fix |
|---------|-----|
| Both charts visible at once | Update both bookmarks with the correct eye open/closed states; Data must be **Off**, Display **On**. |
| Button does nothing | Use **Ctrl+click** in Desktop; check Action → Bookmark is set. |
| Fx title became static after duplicate | Click the **Dimension** chart (not the copy) → Title → set **fx** → `Clustered Title` again. |
| Drill chart still has `Dimension` on axis | You edited the wrong chart. Remove `Dimension`, add `Product` on the copy. |
| Table is still a Matrix with Class under rows | Convert to Table; columns = Dimension + measures only. |
| After **Reset filters**, Dimension slicer / “Dimension” text stay hidden | You were on Drill path; Reset had **Display Off** so it did not unhide them. Fix: §9.6.6 *Re-update Reset* below (or click **By Dimension** once). |
| Page 2 later | Delete the drill chart and the two view buttons on the Page 2 copy (§10.1). |

**Re-update Reset – Page 1 (do this once after §9.6 bookmarks exist):**

1. Ctrl+click **By Dimension** (or manually: show Dimension chart + slicer + “Dimension” text; hide drill chart).
2. Set default filters (Year 2026, Quarter Q4, Dimension = Department, Count, other slicers All) as in §12.1.
3. If you use More filters panel (§12.2), leave it **closed**.
4. Empty canvas → Bookmarks → **⋯** on `Reset – Page 1`:
   - **Data** → **On**
   - **Display** → **On** (this is the change)
   - **Current page** → **On**
   - **All visuals** (so every slicer resets)
5. **⋯ → Update**.
6. Test: go to **Drill path** (slicer hidden) → change a filter → Ctrl+click **Reset filters**. You must get default filters **and** Dimension slicer + label + Dimension chart back.

---

## 10. Step E1 — Duplicate Page 1, then change it

Finish Page 1 (§8 and §9) first. Do not build Page 2 from an empty canvas. Duplicate the finished page, then edit the copy. The canvas size, logo, orange line, slicers, colours, and header style come with the copy.

### 10.0 Make the copy

1. Bottom of the window → right-click the page tab **Item Performance Distribution** → **Duplicate page**.
2. A new tab appears, usually named `Item Performance Distribution (2)`. **Double-click** that tab → type `Quarterly Distribution` → Enter.
3. You are now on the copy. Page 1 is unchanged. Click around the copy: it still shows the Page 1 title, the Dimension buttons, both charts, and the table. The next steps change only what Page 2 needs.

### 10.1 Keep, change, or delete

| Object on the copy | What to do |
|--------------------|------------|
| Logo, orange line, page background | **Keep.** Do not move them. |
| Title card | **Change** the text to Quarterly Distribution Report (§10.2). |
| Subtitle text box | **Change** the sentence (§10.2). |
| Year, Quarter, Department, Region, Location Type | **Keep**, move them into one row, then sync with Page 1 (§10.3). |
| Subclass slicer | **Delete.** Page 2 does not show it. |
| “Dimension” text box, Dimension slicer, `By Dimension` / `Drill path` buttons | **Delete** on this page. |
| Count / % toggle | **Keep**, move it to the right end of the slicer row, then sync (§10.3). |
| Dimension clustered column (fx title) | **Change** into the 100% stacked column (§11.1). |
| Drill-path clustered column (*Department → Item* title) | **Delete.** |
| Stacked bar chart | **Delete.** Page 2 has no mix bar. |
| Table grid | **Change** into the Selected Quarter table (§11.2). Then duplicate twice (§11.3, §11.4). |

Target positions after the edits (same 1920×1080 canvas):

| Element | x | y | w | h |
|---------|---|---|---|---|
| Header block (logo, title, subtitle, rule) | same as Page 1 | | | |
| Year | 56 | 130 | 160 | 38 |
| Quarter | 226 | 130 | 160 | 38 |
| Department | 400 | 130 | 340 | 38 |
| Region | 760 | 130 | 340 | 38 |
| Location Type | 1120 | 130 | 340 | 38 |
| Count / % toggle | 1660 | 130 | 220 | 38 |
| 100% stacked column | 41 | 200 | 880 | 560 |
| Selected Quarter table | 950 | 200 | 930 | 260 |
| Last 4 Quarters table | 950 | 480 | 930 | 220 |
| Moved items table | 950 | 710 | 930 | 280 |
| Footer note | 950 | 1000 | 930 | 30 |

### 10.2 Header — change the words only

1. On the copy, select the **title card**.
2. Data pane → `_Measures` → **New measure** (R4). Paste and Enter:

```DAX
Page 2 Title = "Quarterly Distribution Report"
```

3. With the card still selected → Build visual → drag `Page 1 Title` out of the well → drag `Page 2 Title` in. Font, size, and colour stay as they were.
4. Select the **subtitle** text box → click inside the text → select all → type `Performance band migration across the last 4 quarters`. Leave the font and position.
5. Leave the logo and the orange line where they are.

### 10.3 Slicers — delete two, move the rest, then sync

1. Select the **Subclass** slicer → **Delete**. Select the **Dimension** text box → **Delete**. Select the **Dimension** slicer → **Delete**.
2. Move what remains. Select each slicer → R12 (Format visual → General → Properties):

| Slicer | x | y | w | h |
|--------|---|---|---|----|
| Year | 56 | 130 | 160 | 38 |
| Quarter | 226 | 130 | 160 | 38 |
| Department | 400 | 130 | 340 | 38 |
| Region | 760 | 130 | 340 | 38 |
| Location Type | 1120 | 130 | 340 | 38 |
| Count / % | 1660 | 130 | 220 | 38 |

3. **Sync with Page 1** so a click on either page changes both. **View → Sync slicers** (R18).
4. In that pane, select the **Year** slicer on this page. Tick **Sync** for both `Item Performance Distribution` and `Quarterly Distribution`. Tick **Visible** for both.
5. Repeat for **Quarter**, **Department**, **Region**, **Location Type**, and **Mode** (the Count / % slicer).
6. **Check:** on Page 2 click **2026** and **Q4**. Switch to Page 1: the same year and quarter are selected. Switch back.

The wireframe shows one chip, “Quarter: 2026 Q1”. Year and Quarter side by side do the same job and stay in sync with Page 1. Do not replace them with a single `Year Quarter` slicer.

---

## 11. Step E2 — Change the copied chart and table

The chart and the table are still the Page 1 visuals. Change them in place. Do not insert a new chart from an empty canvas.

### 11.1 Clustered column → 100% stacked column

1. On **Quarterly Distribution**, click the **clustered column** (the left chart).
2. Visualizations pane → click **100% stacked column chart**. Power BI keeps the visual and changes the type. If it asks to confirm, accept.
3. Build visual → replace the fields. Drag `Dimension` **off** the X-axis. Drag in `DIM_DAY` → `Year Quarter`. Leave **Legend** as `Band` → `Band Label`. Leave **Y-axis** as `Band Items Value`.
4. R12: x `41`, y `200`, W `880`, H `560` (the wireframe leaves empty space under the chart).
5. **Filters** pane (this visual still selected) → **Filters on this visual** → drag `_Measures` → `Is Last 4 Quarters` → **Advanced filtering** → **is** `1` → **Apply filter** (R15).
6. **Colours** are already the Page 1 band colours. If a series reset, Visual → **Columns** → **Colors** → Band A `#18687B`, Band B `#4F98AB`, Band C `#FFA62B`, Band D `#5C666D`.
7. **Legend:** Position **Bottom**. **Y axis → Title On**, text `% of Items`. **X axis:** if the quarters are not in date order, Data pane → `DIM_DAY[Year Quarter]` → Column tools → **Sort by column** → `Year Quarter Sort`.
8. **Data labels:** On, size 10. Use white on A, B, and D, and a dark colour on C if the yellow hides the label (Visual → Data labels → per series).
9. **Title:** General → Title On → replace the text with `Stacked Column – Performance Band by Quarter`. Turn off the fx button if the title is still `Clustered Title`.
10. **Check:** the axis shows exactly four quarters, ending on the quarter selected in the slicer. **2026 Q4** → 2026 Q1, Q2, Q3, Q4. **2026 Q1** → 2025 Q2, Q3, Q4, 2026 Q1.

| Well | Field |
|------|--------|
| X-axis | `DIM_DAY[Year Quarter]` |
| Legend | `Band[Band Label]` |
| Y-axis | `Band Items Value` |

**Filters on this visual:** `Is Last 4 Quarters` **is 1**.  
The chart is **100% stacked**, so the columns always fill to 100%. Count / % only changes the data labels.

### 11.2 Table grid → Selected Quarter table

1. Delete the **stacked bar** (the right-hand chart from Page 1). Select it → **Delete**.
2. Click the **table** that was copied from Page 1.
3. Build visual → **Columns**. Remove every field (`Dimension`, `Cell A`–`Cell D`, `Cell Total`, `Sales Mix % Band A`). Drag in, in this order: `Band` → `Band Label`, `Items By Band`, `Items Pct`, `Net Sales By Band`, `Sales Mix %`.
4. **Rename headers (R14):** `Band`, `Items`, `% Items`, `Net Sales`, `Mix %`.
5. Select `Net Sales By Band` in the Data pane → Measure tools → **Format: Custom** → `0.00,,"M"` (3,020,000 displays as 3.02M). `Items Pct` and `Sales Mix %` stay **Percentage, 1 decimal**.
6. R12: x `950`, y `200`, W `930`, H `260`.
7. **Title:** General → Title On → **fx** → `Selected Quarter Title`. Remove the old `Table Title` binding if it is still there.
8. Do **not** put `Is Last 4 Quarters` on this table. With no quarter on the rows, it uses the Year and Quarter slicers.
9. Header, cream rows, and totals are already copied from §9.4. Leave them. **Totals** stays **On**.
10. **Check:** the Items column adds up to the items with sales in the selected quarter.

| Column | Field | Format |
|--------|--------|--------|
| Band | `Band[Band Label]` | |
| Items | `Items By Band` | `#,0` |
| % Items | `Items Pct` | `0.0%` |
| Net Sales | `Net Sales By Band` | `0.00,,"M"` |
| Mix % | `Sales Mix %` | `0.0%` |

### 11.3 Duplicate that table → Last 4 Quarters

1. Select the Selected Quarter table → **Ctrl+C** → **Ctrl+V**.
2. R12 on the copy: x `950`, y `480`, W `930`, H `220`.
3. Build visual → remove `Band Label`, `Items By Band`, `Items Pct`, `Net Sales By Band`, and `Sales Mix %`. Drag in `DIM_DAY` → `Year Quarter`, then `Cell A`, `Cell B`, `Cell C`, `Cell D`.
4. Rename: `Year Quarter` → `Quarter`, `Cell A` → `Band A`, and the same for B, C, and D.
5. Filters pane → **Filters on this visual** → `Is Last 4 Quarters` **is 1** (R15).
6. **Sort the rows by quarter (important):** click the **Quarter** / `Year Quarter` column header until the rows go oldest → newest (e.g. `2026 Q1`, `2026 Q2`, `2026 Q3`, `2026 Q4`). If you previously clicked Band A–D, Power BI keeps that measure sort and the quarters look random. Confirm once in the model: Data pane → `DIM_DAY[Year Quarter]` → **Column tools → Sort by column → Year Quarter Sort** (same as §6.2 / §11.1 step 7).
7. **Title:** turn **fx** off → type `Last 4 Quarters – Band Distribution`.
8. **Totals:** **Off**. A total of four quarters is not meaningful.
9. **Check:** four rows in chronological order. In % mode, Band A–D on a row add to about 100%. In Count mode they are item counts.

### 11.4 Duplicate again → items that moved

1. Select the Last 4 Quarters table → **Ctrl+C** → **Ctrl+V**.
2. R12: x `950`, y `710`, W `930`, H `280`.
3. Build visual → remove `Year Quarter` and `Cell A`–`Cell D`. Drag in, in this order: `DIM_ITEM` → `ITEM_ID` (**first**), `DIM_ITEM` → `ITEM_NM`, `DIM_ITEM` → `SUBCATEGORY_NM`, `Band From`, `Band To`.
   - **Why** `ITEM_ID` **must be in the table:** `Band Moved` reads each row’s item through `SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )`. If the rows are grouped only by name, no single item id is in context. The band becomes blank, `Band Moved` returns 0, and the filter `is 1` removes every row. Keep `ITEM_ID` in the table even though it is only a key.
4. Rename: `ITEM_ID` → `Item ID` (optional), `ITEM_NM` → `Item`, `SUBCATEGORY_NM` → `Subclass`, `Band From` → `From`, `Band To` → `To`. Keep `Item ID` in the table; do not delete it.
   - **Match the wireframe:** the sample shows only Item, Subclass, From, To. Keep Item ID as the first column but make it narrow (drag its right edge, about 60 px) so it reads as a small key column. Do not delete it (§11.4 step 3).
5. Filters pane → remove `Is Last 4 Quarters` from **this** visual. Drag `Band Moved` in → **Advanced filtering** → **is** `1` → **Apply filter** (R15).
6. **Title:** **fx** → `Moved Title`.
7. **Conditional format on To (R23):** first create `Move Font Color` and `Move Fill Color` (§7.9; the §7.0A script also has them). Then, in the Columns well, click the dropdown on `Band To`:
   1. **Conditional formatting → Font color** → **Format style: Field value** → **What field should we base this on?** `Move Font Color` → OK. (Green `#2E7D32` = moved up, red `#C62828` = moved down.)
   2. Dropdown on `Band To` again → **Conditional formatting → Background color** → **Format style: Field value** → `Move Fill Color` → OK. (Light green `#E3F2E5` = up, light red `#FBE4E4` = down.)
   3. Do the same on `Band From` only if you want it coloured; the guide colours **To** only.
8. Click the **Item** header in the table to sort A–Z.
9. **Check:** no row has From equal to To. If one does, `Band Moved` is not filtering this visual.

| Column | Field |
|--------|--------|
| Item ID | `DIM_ITEM[ITEM_ID]` (needed for the filter) |
| Item | `DIM_ITEM[ITEM_NM]` |
| Subclass | `DIM_ITEM[SUBCATEGORY_NM]` |
| From | `Band From` |
| To | `Band To` |

**The table must not be empty.** The generated data has about 15–46 items changing band in every quarter (item cohorts grow, fade, launch, and discontinue). With **2026 / Q4** selected, about **37 items** moved between 2026 Q1 and 2026 Q4 (e.g. 100002 C→B, 100025 B→C, 100026 B→A, 100039 A→B). If the table is empty, `Band Engine` is still the old version: `REMOVEFILTERS ( FCT_SALES )` also clears `DIM_DAY`, so every quarter is ranked on the all-period totals and nothing moves. Re-paste `Band Engine` with the `_days` variable and the two `TREATAS ( _days, FCT_SALES[DAY_KY] )` lines (§7.3), then refresh the visual.

To prove the filter works, change `Band Moved` to **is 0** and Apply: the other items appear with From equal to To. Then set it back to **is 1**.

Expected moved counts (From quarter → selected quarter, 4-quarter window): 2025 Q1→Q4 32, 2025 Q2→2026 Q1 34, 2025 Q3→2026 Q2 35, 2025 Q4→2026 Q3 46, 2026 Q1→Q4 37. Your figures may differ by a few because the load gates reject some rows.

If every row shows **blank** for From and To, the Item ID is missing from the table. If the table shows rows with From = To, the `Band Moved = 1` filter is not applied (step 5).

The wireframe sample includes a C → C row. That line is a mistake in the picture. This table shows only items that changed band.

### 11.5 Interactions and the footer

The copied slicers already filter the copied chart and table. After the two new tables exist, confirm the slicers still filter all three tables and the chart.

1. Select the **Moved** table → ribbon **Format** → **Edit interactions**.
2. On the **100% stacked column**, click **None**. On the other two tables, click **None** if clicking a moved item blanks them.
3. Click **Edit interactions** again to exit.
4. For each slicer (Year, Quarter, Department, Region, Location Type, Count / %): select it → **Edit interactions** → **Filter** on the chart and the three tables → **None** on the other slicers → exit.
5. **Insert → Text box** → `Right-click any row to drill through to Item Sales Detail` → italic, grey `#5C666D`, size 11 → R12: x `950`, y `1000`, W `930`, H `30`.

---

## 12. Step F — Bookmarks and buttons

### 12.1 Reset filters (both pages)

**What you are building:** one **Reset filters** button per page. Page 2 is **Data only** (Display off). Page 1, **after** you build the By Dimension / Drill path views (§9.6), must also restore the **By Dimension** layout (Display on) so Reset does not leave the Dimension slicer hidden.

**Rules (the usual causes of a Reset that does nothing or only half works):**

| Rule | Why |
|------|-----|
| Click **empty canvas** before you press **Add**, so no visual is selected | A selected slicer turns the bookmark into *Selected visuals* with that one slicer, and Reset then clears only that slicer. |
| **Page 2:** Data ✔, Display ✘, Current page ✔, All visuals | Data = slicers. Display off keeps optional panels alone. |
| **Page 1 (with §9.6):** Data ✔, **Display ✔**, Current page ✔, All visuals | Data clears filters; Display brings back Dimension slicer + label + Dimension chart (hides drill chart). Update Reset while More filters panel is **closed** if you use §12.2. |
| Set the default state **first**, then Add (or **Update**) | The bookmark stores whatever the page shows at that moment. |
| **Ctrl+click** the button in Desktop | A plain click only selects it. |

**The default state (the same on every reset):**

| Page 1 | Page 2 |
|--------|--------|
| Year **2026** | Year **2026** |
| Quarter **Q4** | Quarter **Q4** |
| Department, Subclass, Region, Location Type → **All** | Department, Region, Location Type → **All** |
| Dimension → **Department** | (no Dimension slicer on this page) |
| Count / % → **Count** | Count / % → **Count** |
| **By Dimension** layout visible (Dimension chart + slicer + “Dimension” text; drill chart hidden) | – |
| More filters panel slicers (Class, Size, Colour, District, Location) → **All**, panel **closed**, if you built §12.2 | Filters pane (Class, Size, Colour, District, Location) → **All** |

To clear a slicer: open its dropdown and untick everything, or hover its header and click the **eraser**. To clear a Filters-pane filter: hover it in the **Filters** pane → **eraser**.

**Page 1**

1. Go to **Item Performance Distribution**. Set every item in the Page 1 column of the table above. If §9.6 exists: also show By Dimension layout (Dimension chart + slicer + “Dimension” text visible; drill chart hidden; More filters panel closed).
2. Click **empty canvas** (nothing selected).
3. **View → Bookmarks** → **Add**. **Double-click** the new bookmark → rename `Reset – Page 1` → Enter.
4. **⋯** next to it. Check: **Data** ✔, **Display** ✔ (needed once §9.6 hides the Dimension slicer on Drill path), **Current page** ✔, and **All visuals**.
5. **Insert → Buttons → Blank** → R12: x `1760`, y `250`, W `120`, H `28`.
6. Format button → **Style → Text** On → `Reset filters`, font 11, bold, colour `#0F4C5C`; **Fill** `#FFF8EC`; **Border** `#F2A33A`.
7. Format button → **Action** On → **Type: Bookmark** → **Bookmark: Reset – Page 1**. (Optional **Tooltip** → `Clear all filters`.)
8. **Test:** open **Drill path** (slicer hidden), change Year/Department, then **Ctrl+click** `Reset filters`. Defaults return **and** Dimension slicer + label + Dimension chart are visible again.

If you built Reset **before** §9.6 with Display off: open By Dimension + defaults → **⋯ → Display On → Update** on `Reset – Page 1` (see §9.6.6).

**Page 2**

9. Go to **Quarterly Distribution**. Set every item in the Page 2 column of the table above. (Year and Quarter are synced from Page 1, so they may already be right.)
10. Click **empty canvas**.
11. **View → Bookmarks** → **Add** → rename `Reset – Page 2`. **⋯** → **Data** ✔, **Display** ✘, **Current page** ✔, **All visuals**.
12. **Insert → Buttons → Blank** → R12: x `1760`, y `176`, W `120`, H `28` (just below the Count / % toggle). Format it like the Page 1 button (step 6). **Action → Bookmark: Reset – Page 2**.
13. **Test:** change Year, Quarter, Department, Region and Count/%, then **Ctrl+click** `Reset filters`. Everything returns to the default state.

**Fixing a reset that is already built**

- **It resets only one slicer, or the ⋯ menu shows *Selected visuals*:** set the page to the default state, click empty canvas, then in Bookmarks click **⋯** on that bookmark → choose **All visuals** → **Update**.
- **You change the default later:** set the new default on the page, then **⋯ → Update** on the bookmark.
- **The More filters panel opens or closes on reset:** Update `Reset – Page 1` while the panel is in the state you want as default (usually **closed**). Do **not** turn Display off on Page 1 after §9.6, or Drill path will leave the Dimension slicer hidden after Reset.
- **Dimension slicer missing after Reset:** you were on Drill path and Reset still has Display off — turn Display **on** and Update while By Dimension is showing.

**Why not the eraser icon only:** the brief asks for a **button** that clears user-applied filters.

### 12.2 “More filters” panel (optional but recommended)

**Detailed clicks:**

1. Page 1 → **Insert → Shapes → Rectangle** → R12: x `1240`, y `176`, W `640`, H `340`. Format → **Style**: Fill `#FFF8EC`, Border `#F2A33A` 1 px.
2. Add five slicers on top of it (R10/R16, **Style Dropdown**, multi-select): `DIM_ITEM[CATEGORY_NM]` (Class), `DIM_ITEM[SIZE_NM]` (Size), `DIM_ITEM[COLOUR_NM]` (Colour), `DIM_LOCN[REGION_NM]` (District), `DIM_LOCN[LOCN_NM]` (Location). Size each W `290`, H `38`; place in two columns inside the rectangle (x `1260` and `1580`, y `196`, `246`, `296`).
3. **View → Selection** → **Ctrl+click** the rectangle row and the five slicer rows → **right-click → Group** → double-click the group → rename `Filter panel`.
4. **Bookmark "Panel off":** hide the group (eye icon in Selection pane) → View → Bookmarks → **Add** → rename `Panel off` → ⋯ → **Data** ✘ (unticked, so slicer state is not reset), **Display** ✔, **Current page** ✔.
5. Show the group again (eye on) → **Add** → rename `Panel on` → ⋯ → **Data** ✘, **Display** ✔, **Current page** ✔.
6. **Insert → Buttons → Blank** → text `More filters` → x `1760`, y `290` (adjust) → **Action → Bookmark → Panel on**.
7. Inside the panel add a **Blank** button `Close` → **Action → Bookmark → Panel off**.
8. Select **Panel off** bookmark → ⋯ → **Update** after the buttons exist, so the saved state includes them.
9. **Default state:** click **Panel off** before saving the file.
10. Rectangle `#FFF8EC`, five slicers on top: Class, Size, Colour, District, Location (dropdowns).
11. Group them → name `Filter panel`.
12. Bookmark **Panel off**: panel hidden (selection pane eye), Display ON for the rest.
13. Bookmark **Panel on**: panel visible.
14. Button **More filters** → toggles between the two (two buttons or one button + toggle logic).
15. Sync those slicers to Page 2 if you want the same panel there.

### 12.3 Page 2 view toggle — not needed

The Quarterly Distribution wireframe shows the 100% stacked column and the tables **together**, with only a **Count / %** toggle at the top right. It has no Graphical / Tabular switch, so do **not** build one and do not add buttons or bookmarks to Page 2 beyond **Reset filters** (§12.1). Page 2 keeps the layout from §10.1 and §11.

If you built the `Graphical` / `Tabular` bookmarks and their two buttons earlier, remove them:

1. **View → Bookmarks** → **⋯** on `Graphical` → **Delete**; the same for `Tabular`.
2. On **Quarterly Distribution** delete the **Graphical view** and **Tabular view** buttons.
3. **View → Selection** → make sure every visual has an open eye.
4. Put the Last 4 Quarters table back at x `950`, y `480`, W `930`, H `220`, and the Moved table at x `950`, y `710`, W `930`, H `280` (§10.1).
5. Ctrl+S.

> The "More filters" panel is an **overlay**: it covers part of the Dimension row and charts while open. That is intentional — it is hidden by default and a bookmark shows it on top.

### 12.4 Count vs % (already slicer-driven)

The Mode slicer and `Is Percent Mode` replace duplicate “count” and “%” pages. Bookmarks are **not** required for Count/%; do **not** duplicate visuals for it.

### 12.5 Next / Back page navigation (one button per main page)

**What you are building:** one button per main page — **Next →** on Item Performance Distribution (goes to Quarterly Distribution) and **← Back** on Quarterly Distribution (returns to Item Performance Distribution). The hidden drill-through page keeps its own **Back** button (§13) and does **not** get these.

**Colours (match the Reset button, with a clear hover):**

| State | Fill | Text | Border |
|-------|------|------|--------|
| **Default** | `#FFF8EC` | `#0F4C5C` bold 11 | `#F2A33A`, width 1 |
| **On hover** | `#18687B` | `#FFFFFF` bold 11 | `#0F4C5C`, width 1 |
| **On press** | `#0F4C5C` | `#FFFFFF` bold 11 | `#0F4C5C`, width 1 |
| **Disabled** (optional) | `#E8E8E8` | `#9E9E9E` | `#CCCCCC`, width 1 |

**Position (same spot on both pages — bottom-right, under the footer note):** x `1760`, y `1035`, W `100`, H `28`.

If that sits on top of a text box, move the footer note up by ~8 px, or use y `1005`.

If you already added a Back button on Page 1 or a Next button on Page 2 from an earlier version of this section: select it → **Delete**.

**Page 1 — Item Performance Distribution: Next →**

1. Click empty canvas. **Insert → Buttons → Blank**.
2. Format button pane:
   - **Style → Text** On → `Next →`; font 11, bold, colour `#0F4C5C`.
   - **Style → Fill** On → `#FFF8EC`. **Border** On → `#F2A33A`, width 1.
   - State drop-down → **On hover** → Fill `#18687B`, Text `#FFFFFF`, Border `#0F4C5C`.
   - State drop-down → **On press** → Fill `#0F4C5C`, Text `#FFFFFF`.
   - R12: x `1760`, y `1035`, W `100`, H `28`.
   - **Action** On → **Type: Page navigation** → **Destination: Quarterly Distribution**.

**Page 2 — Quarterly Distribution: ← Back**

3. Select the Next button on Page 1 → **Ctrl+C** → go to **Quarterly Distribution** → **Ctrl+V** (it lands at the same x/y).
4. Change **Style → Text** to `← Back` (in **Default**; hover/press inherit the text).
5. **Action → Destination: Item Performance Distribution**.
6. **Check:** **Ctrl+click** `Next →` on Page 1 → you land on Quarterly Distribution. **Ctrl+click** `← Back` on Page 2 → you return to Item Performance Distribution. Hover each: fill turns teal `#18687B`, text white.
7. **View → Selection** → rename them `Nav – Next P1` and `Nav – Back P2`.
8. Ctrl+S.

**Do not put these on Item Sales Detail.** That page already has the drill-through **Back** button (Action type **Back**), which returns to whichever page you drilled from.

---

## 13. Step G — Hidden drill-through page `Item Sales Detail`

No wireframe; build to the brief.

### 13.0 Click path — duplicate Quarterly Distribution into `Item Sales Detail`

Do not build this page from an empty canvas. Duplicate **Quarterly Distribution**, delete what you do not need, and reuse the header, the table styling, and the page background. Create the three measures first (§13.2, R4).

**Part A — make the copy**

1. If you already created an empty tab called `Item Sales Detail` earlier: right-click it → **Delete page** → confirm. (If you built anything on it, rename it to `Item Sales Detail (old)` instead and delete it at the end.)
2. Right-click the tab **Quarterly Distribution** → **Duplicate page**. A tab `Quarterly Distribution (2)` appears.
3. **Double-click** that tab → type `Item Sales Detail` → Enter. Drag the tab to the far right so the page order is Page 1, Quarterly Distribution, Item Sales Detail.
4. You are now on the copy. Page 1 and Page 2 are unchanged. Nothing is hidden yet; hide it at the end (§13.3).

**Part B — stop the slicers syncing to this page, then delete them**

The copy joined the Page 1 / Page 2 slicer groups. Remove it from them first, otherwise deleting a slicer here can look as if it changed the other pages.

1. Ribbon **View** → **Sync slicers** (pane opens on the right).
2. On the copy, click the **Year** slicer. In the pane you see three pages with **Sync** and **Visible** boxes. On the row `Item Sales Detail` **untick Sync and Visible**.
3. Do the same for **Quarter**, **Department**, **Region**, **Location Type**, and **Count / %**.
4. Close the Sync pane. On the copy select each of those six slicers → **Delete**.
5. Drill-through with **Keep all filters** carries the source page’s Year / Quarter / Department … selections into this page. You do not need slicers here. *(If the Band column shows blank in the §13.3 test, the Year/Quarter selection did not arrive. Fix: on Page 1 click the Year slicer in the Sync pane and tick **Sync** (leave **Visible** unticked) for* `Item Sales Detail`*; do the same for Quarter.)*

**Part C — delete what Page 2 had**

On the copy, click each of these once → **Delete**: the **100% stacked column**, the **Selected Quarter table**, the **Last 4 Quarters table**, the footer text box (`Right-click any row to drill through…`), the **Reset filters** button,  and any orange rectangle that sat on top of a visual you deleted.

**Keep:** logo, orange line, title card, subtitle text box, the **Moved items table** (it becomes the detail table), and the page background.

**Part D — header**

1. Data pane → `_Measures` → **New measure** (R4):

```DAX
Page 3 Title = "Item Sales Detail"
```

2. Select the **title card** → Build visual → drag `Page 2 Title` out of the well → drag `Page 3 Title` in. Fonts and colours stay.
3. Select the **subtitle** text box → click inside → Ctrl+A → type `Transaction lines behind the item, band, or quarter you drilled from`.

**Part E — Back button, filter summary, records**

1. **Back button:** ribbon **Insert** → **Buttons** → **Back**. R12: x `280`, y `34`, W `100`, H `36`. Format button → **Style → Text** On `Back`. **Action** is already *Back*. (The logo ends at x 256 and the title starts at x 520, so this slot is free.)
2. **Filter summary card:** click the **title card** → **Ctrl+C**, **Ctrl+V**. Drag the copy away. Build visual → replace `Page 3 Title` with `Filter Summary`. R12: x `40`, y `132`, W `1500`, H `48`. Format → **Callout value** (or *Value*) size 12, left aligned, **Word wrap** On.
3. **Records card (new card, do not reuse the copied one):**
   - If a card copied from the title is on the page, click it → **Delete**.
   - Click **empty canvas** → Visualizations → **Card** icon. Drag `_Measures` → `Detail Rows` into **Fields**.
   - R12: x `1560`, y `132`, W `320`, H `48`.
   - Format visual → **General** → **Title** → **On** → **Text** `Records`; font 12, bold, colour `#0F4C5C`.
   - Format visual → **Callout value** (or *Value*) → font size `14`, bold, colour `#0F4C5C`, centre.
   - Format visual → **Background** On `#FFFFFF`; **Border** On `#F2A33A`, width 1 (matches the other header cards).
   - Leave **Category label** off. It has no field to label on this card, so it stays disabled.
   - **Check:** the card shows `Records` above the number, and the number matches the row count at the bottom of the detail table (§14, test 12).

**Part F — turn the Moved table into the detail table**

1. Click the **Moved items table**. R12: x `40`, y `195`, W `1840`, H `835`.
2. Build visual → **Columns** → remove **every** field (the conditional formatting on `Band To` goes with it).
3. **Filters** pane → **Filters on this visual** → remove `Band Moved` (hover → **X**).
4. **Title:** Format visual → **General → Title** → **fx** → clear the `Moved Title` binding → turn **Title Off**.
5. **Totals:** Format visual → **Totals** → **Off**.
6. Header style, cream rows, and borders are already copied from §9.4. Leave them.
7. Drag in the columns in §13.2 order, rename the headers, and set **Sum** / **Don’t summarize** as written there.
8. **Visual filter:** Filters pane (table selected) → drag `Detail Line In Scope` → **is** `1` → **Apply filter** (R15).
9. **Edit interactions:** the copied page interactions came from Page 2. Ribbon **Format** → **Edit interactions** with the table selected; the cards should be **Filter**. Exit.
10. **Check:** the page shows the title, subtitle, Back, filter summary, Records card, and the empty table (it fills after drill-through, §13.3). No slicers.

### 13.1 Layout (suggested)

| Zone | Content | x | y | W | H |
|------|---------|---|---|---|---|
| Header | Logo, title, subtitle, orange rule (copied from Page 2) | same | same | same | same |
| Header, left of title | **Back** button | 280 | 34 | 100 | 36 |
| Below rule, left | Card `Filter Summary` (passed filters) | 40 | 132 | 1500 | 48 |
| Below rule, right | Card `Detail Rows` (label “Records”) | 1560 | 132 | 320 | 48 |
| Body | Detail table | 40 | 195 | 1840 | 835 |

### 13.2 Table columns (in order)

**Click path:** select the table → Build visual → **Columns** well → drag fields in the order below (R10), then rename headers (R14) to the names in brackets (e.g. `SALE_DT` → *Transaction Date*; `TRANSACTION_ID` → *Txn ID*; `LINE_NUM` → *Txn Line No*; `REGION_NM` → *District*; `DIVISION_NM` → *Region*; `SOLD_QTY` → *Units*; `SALES_AMT` → *Gross*; `DISCOUNT_AMT` → *Discount*; `NET_SALES_AMT` → *Net Sales*). For the amount columns, in the well click the field's dropdown arrow → choose **Sum** (they are columns, so pick a summarisation). For `SALE_DT` choose **Don't summarize** and, from the dropdown, **SALE_DT** (not the date hierarchy). Header style: §9.4 step 6.

`FCT_SALES[SALE_DT]` (Transaction Date), `TRANSACTION_ID` (Txn ID), `LINE_NUM` (Txn Line No), `DIM_LOCN[LOCN_NM]`, `DIM_LOCN[REGION_NM]` (District), `DIM_LOCN[DIVISION_NM]` (Region), `DIM_ITEM[ITEM_ID]`, `ITEM_DESC`, `SUBCATEGORY_NM`, `CATEGORY_NM`, `DEPARTMENT_NM`, `SIZE_NM`, `COLOUR_NM`, `FCT_SALES[SOLD_QTY]` (Units), `SALES_AMT` (Gross), `DISCOUNT_AMT` (Discount), `NET_SALES_AMT` (Net Sales), `**Item Band (Detail)**`.

Extras worth adding: `LOCN_TYPE`, `UNIT_PRICE_AMT`, `TAX_AMT`.

```DAX
Item Band (Detail) =
IF (
    ISEMPTY ( FCT_SALES ),
    BLANK (),
    VAR _sel = [Sel Q Idx]
    VAR _hasPeriod =
        ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] ) || NOT ISBLANK ( _sel )
    RETURN
        IF (
            NOT _hasPeriod,
            BLANK (),
            IF (
                HASONEVALUE ( Band[Band] ),
                SELECTEDVALUE ( Band[Band Label] ),
                VAR _code =
                    CALCULATE (
                        [Band Code (Item)],
                        REMOVEFILTERS ( FCT_SALES[SALE_DT], FCT_SALES[TRANSACTION_ID], FCT_SALES[LINE_NUM] ),
                        ALLSELECTED ( DIM_ITEM[ITEM_DESC] ),
                        ALLSELECTED ( DIM_LOCN[LOCN_NM] )
                    )
                RETURN
                    SWITCH ( _code, 1, "Band A", 2, "Band B", 3, "Band C", 4, "Band D" )
            )
        )
)
```

```DAX
Detail Line In Scope =
IF (
    ISEMPTY ( FCT_SALES ),
    BLANK (),
    VAR _sel = [Sel Q Idx]
    VAR _hasPeriod =
        ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] ) || NOT ISBLANK ( _sel )
    VAR _inPeriod =
        IF (
            NOT _hasPeriod,
            0,
            IF (
                ISFILTERED ( DIM_DAY[Year Quarter] ) || ISFILTERED ( DIM_DAY[Quarter Index] ),
                1,
                IF ( CALCULATE ( COUNTROWS ( FCT_SALES ), DIM_DAY[Quarter Index] = _sel ) > 0, 1, 0 )
            )
        )
    RETURN
        IF (
            _inPeriod = 1,
            IF (
                HASONEVALUE ( Band[Band] ),
                VAR _code =
                    CALCULATE (
                        [Band Code (Item)],
                        REMOVEFILTERS ( FCT_SALES[SALE_DT], FCT_SALES[TRANSACTION_ID], FCT_SALES[LINE_NUM] ),
                        ALLSELECTED ( DIM_ITEM[ITEM_DESC] ),
                        ALLSELECTED ( DIM_LOCN[LOCN_NM] )
                    )
                RETURN
                    IF ( _code = SWITCH ( SELECTEDVALUE ( Band[Band] ), "A", 1, "B", 2, "C", 3, 4 ), 1 ),
                1
            )
        )
)
```

Apply as **visual filter**: `Detail Line In Scope` is **1** on the table only.

```DAX
Filter Summary =
"Quarter: "
    & [Selected Period Label]
    & " | Band: "
    & IF ( HASONEVALUE ( Band[Band] ), SELECTEDVALUE ( Band[Band Label], "Multiple" ), "All" )
    & " | Department: "
    & IF ( ISFILTERED ( DIM_ITEM[DEPARTMENT_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[DEPARTMENT_NM] ), DIM_ITEM[DEPARTMENT_NM], ", " ), "All" )
    & " | Class: "
    & IF ( ISFILTERED ( DIM_ITEM[CATEGORY_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[CATEGORY_NM] ), DIM_ITEM[CATEGORY_NM], ", " ), "All" )
    & " | Subclass: "
    & IF ( ISFILTERED ( DIM_ITEM[SUBCATEGORY_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[SUBCATEGORY_NM] ), DIM_ITEM[SUBCATEGORY_NM], ", " ), "All" )
    & " | Size: "
    & IF ( ISFILTERED ( DIM_ITEM[SIZE_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[SIZE_NM] ), DIM_ITEM[SIZE_NM], ", " ), "All" )
    & " | Colour: "
    & IF ( ISFILTERED ( DIM_ITEM[COLOUR_NM] ), CONCATENATEX ( VALUES ( DIM_ITEM[COLOUR_NM] ), DIM_ITEM[COLOUR_NM], ", " ), "All" )
    & " | Region: "
    & IF ( ISFILTERED ( DIM_LOCN[DIVISION_NM] ), CONCATENATEX ( VALUES ( DIM_LOCN[DIVISION_NM] ), DIM_LOCN[DIVISION_NM], ", " ), "All" )
    & " | District: "
    & IF ( ISFILTERED ( DIM_LOCN[REGION_NM] ), CONCATENATEX ( VALUES ( DIM_LOCN[REGION_NM] ), DIM_LOCN[REGION_NM], ", " ), "All" )
    & " | Location: "
    & IF ( ISFILTERED ( DIM_LOCN[LOCN_NM] ), CONCATENATEX ( VALUES ( DIM_LOCN[LOCN_NM] ), DIM_LOCN[LOCN_NM], ", " ), "All" )
    & " | Location Type: "
    & IF ( ISFILTERED ( DIM_LOCN[LOCN_TYPE] ), CONCATENATEX ( VALUES ( DIM_LOCN[LOCN_TYPE] ), DIM_LOCN[LOCN_TYPE], ", " ), "All" )
```

Why the changes: the detail table has no `DIM_DAY` column, so a transaction-line row does not filter `DIM_DAY`; the period test therefore counts the row's own lines inside the selected quarter. `Band[Band]` is only cross-filtered when the drill-through field is `Band[Band Label]`, so use `HASONEVALUE`, not `ISFILTERED`.

### 13.3 Drill-through setup

**Detailed clicks:**

1. Click tab **Item Sales Detail** → **click empty canvas** (not a visual).
2. Open the **Filters** pane. At the bottom you see **Drill through** → **Add drill-through fields here**.
3. From the Data pane, **drag one field at a time** into that box:

   `Band[Band Label]`, `DIM_ITEM[ITEM_ID]`, `DIM_ITEM[DEPARTMENT_NM]`, `DIM_ITEM[CATEGORY_NM]`, `DIM_ITEM[SUBCATEGORY_NM]`, `DIM_ITEM[SIZE_NM]`, `DIM_ITEM[COLOUR_NM]`, `DIM_LOCN[DIVISION_NM]`, `DIM_LOCN[REGION_NM]`, `DIM_LOCN[LOCN_NM]`, `DIM_LOCN[LOCN_TYPE]`, `DIM_DAY[Year Quarter]`.
4. Below the box: toggle **Keep all filters** → **On**. Leave **Cross-report** Off.
5. **Back button:** exists from §13.0; Power BI may add one automatically when the first drill-through field is added — keep one only.
6. **Hide page:** right-click tab **Item Sales Detail** → **Hide page** (R2).
7. **Test (Page 1):** right-click a **column** in the clustered column chart (a Band A column for Department = Apparel) → **Drill through** → **Item Sales Detail**. The page opens with the right filters; the Filter summary card lists the band/department/quarter; **Records** count > 0. Use **Back**.
8. **Test (Page 2):** right-click a row in the *Moved* table → Drill through → Item Sales Detail → you should see only that item's lines.
9. **If "Drill through" is greyed out:** the visual's field does not match any drill-through field. Right-click a **data point** (bar/row), not the blank area; and make sure the visual contains at least one of the fields in the drill-through list (e.g. `Band Label` as the legend).
10. **Test with Ctrl+click on the Back button** in Desktop (a plain click only selects it).
11. On `Item Sales Detail`, **Format → Page information → Allow drill through**… In **Filters pane → Drill through**, add:

    `Band[Band Label]`, `DIM_ITEM[ITEM_ID]`, `DEPARTMENT_NM`, `CATEGORY_NM`, `SUBCATEGORY_NM`, `SIZE_NM`, `COLOUR_NM`, `DIM_LOCN[DIVISION_NM]`, `REGION_NM`, `LOCN_NM`, `LOCN_TYPE`, `DIM_DAY[Year Quarter]`.
12. **Keep all filters = ON.**
13. Hide page: right-click tab → **Hide page**.
14. **Test:** Page 1 → right-click a **Band A** bar → Drill through → Item Sales Detail. Back returns.

**Performance:** `Item Band (Detail)` and `Detail Line In Scope` run the band engine per row. If the table is slow, (a) drill from a narrower selection (Department + Subclass), (b) temporarily remove the band column, or (c) use a static band lookup column (whole-estate band per quarter) — but then it will not follow every slicer. Prefer (a).

---

## 14. Step H — Verification and save

**Full validation phase (recommended):** follow [`report2_validation_guide.md`](report2_validation_guide.md) and fill proofs in [`evidence/REPORT2_VALIDATION.md`](../evidence/REPORT2_VALIDATION.md). The tables below are a short smoke list; the validation guide covers dual-view, Reset+Display, Moved titles, and Snowflake A1–A5 in run order.

| # | Test | Pass |
|---|------|------|
| 1 | Refresh; Net Sales total unchanged vs Snowsight (~40.59M for all periods when unfiltered via a scratch card) | OK |
| 2 | Page 1, 2026 Q4, Dimension = Department: each row’s bands sum to the row Total (count) or 100% (%) | OK |
| 3 | Stacked bar: each category’s segments sum to 100 | OK |
| 4 | Table **Sales Mix %** equals the Band A segment length | OK |
| 5 | Toggle Count ↔ %: titles/axes/table switch; **Sales Mix % column unchanged** | OK |
| 6 | Dimension = Colour / Region / Total: charts regroup; Total = one category | OK |
| 7 | Set District to one value: Band A **items change** | OK |
| 8 | Reset button restores defaults | OK |
| 9 | Page 2, 2026 Q4: x-axis shows **2026 Q1…Q4** (four quarters) | OK |
| 10 | Page 2 Selected Quarter table items sum = Last-4 table’s last quarter band counts | OK |
| 11 | Moved table: no row with From = To | OK |
| 12 | Right-click row/bar → detail page; record count matches table; filter summary shows band/quarter; Back works | OK |
| 13 | Save with Year **2026**, Quarter **Q4** | OK |

---

### 14.1 How to perform the checks (what to click)

| # | Clicks |
|---|--------|
| 1 | Add a scratch **Card** on any page → Build visual → `_Measures` → `Net Sales`. Clear all slicers (Year/Quarter are single-select, so for an all-period total temporarily use a Card built from `FCT_SALES[NET_SALES_AMT]` with **Sum** — it ignores the disconnected slicers). Compare with the Snowsight total (`SELECT SUM(NET_SALES_AMT) FROM MEDALLION_HIST_DB.GOLD.FCT_SALES`). Delete the card. |
| 2 | Page 1 → Year 2026, Quarter Q4, Dimension tile **Department**, Mode tile **Count**. Read the table: for any row add Band A…D by hand = the **Total** cell. Click Mode **%** → each row = 100.0%. |
| 3 | Hover each stacked-bar segment; read the tooltip or turn on data labels; the segments of one bar sum to 100. |
| 4 | Compare the table's **Sales Mix %** with the first (dark teal) segment length of the stacked bar for the same category. |
| 5 | Click **Count → %**: titles change, table switches to percentages; **Sales Mix %** stays the same value. |
| 6 | Click Dimension tiles **Colour**, **Region**, **Total**. The clustered column and table regroup; **Total** shows one group. |
| 7 | Use the page **Filters pane** (§8.3) to filter `REGION_NM` (the brief's District) to a single value → compare **Band A** count with the unfiltered value. |
| 8 | Change slicers → click **Reset filters** (Ctrl+click) → everything returns. |
| 9 | Page 2 → Year 2026, Quarter Q4 → x-axis shows 2026 Q1…Q4. |
| 10 | Page 2 → compare the **Items** total in *Selected Quarter* with the bar for the selected quarter in the 100% chart (Count mode, data labels on). |
| 11 | Scan the *Moved* table: no row where From = To. |
| 12 | Right-click a Band column → **Drill through → Item Sales Detail**; **Records** count equals the number of rows when you scroll to the bottom of the table; **Back**. |
| 13 | Set slicers (Year 2026, Quarter Q4, Dimension Department, Mode Count, panel off) → **File → Save** (Ctrl+S). Close and re-open the `.pbip` → defaults still there. |

**If something is blank after reopen:** Home → **Refresh** (Import mode); then check the slicers are single-selected.

### 14.2 Requirements vs what you built (quick audit)

Use this once after §12.5 and §13 are done. Tick in the Pass column.

| Brief requirement | Where it lives | Pass |
|-------------------|----------------|------|
| Pages: Item Performance Distribution, Quarterly Distribution, hidden Item Sales Detail | Tabs + Hide page on detail | |
| Filters: Year, Quarter, Department, Class, Subclass, Size, Colour, Region, District, Location, Location Type | Slicers + Filters pane (§8.3) | |
| Dimension switcher (Total, Department, Class, Subclass, Size, Colour, Region, District, Location Type) | Field parameter slicer | |
| Count / % toggle updates charts and matrix | Mode Toggle + `Band Items Value` | |
| Clustered column + stacked bar + matrix grid | Page 1 visuals | |
| Dynamic ABC bands in filter context (A 80% / B 15% / C 5% / D ≤0), by `ITEM_ID` | `Band Engine` | |
| Sales Mix % totals 100% within each dimension value | `Sales Mix %` | |
| Discount Penetration | `Discount Penetration` / By Band | |
| Drill up/down Department → Class → Subclass → Item | Page 1 drill clustered column on `Product` + Drill path bookmark (§9.6) | |
| By Dimension / Drill path toggle | Bookmarks `View – Dimension` / `View – Hierarchy` (§9.6.3) | |
| Flat Table Grid on Dimension | Table (§9.4) — no Matrix hierarchy | |
| Last 4 quarters distribution (chart + table) | Page 2 100% stacked + Last 4 table | |
| Selected quarter band distribution | Selected Quarter table | |
| Highlight items that moved band (From ≠ To) | Moved table + `Band Moved = 1` + font/fill CF | |
| Drill through to transaction lines + filter summary + record count + Back | Hidden page §13 | |
| Reset filters button | Bookmarks §12.1 | |
| Next / Back between the two main pages | §12.5 | |
| Field parameters, bookmarks, shapes/buttons, drill up/down, drill through, dynamic segmentation | Practised across §6–§13 | |

**Optional (not required for a pass):** More filters overlay panel (§12.2). Filters for Class/Size/Colour/District/Location already work from the Filters pane.

**Known correct behaviours (do not treat as bugs):**

- Page 2 Count/% mainly changes the 100% stacked column and the Last 4 Quarters cells. Selected Quarter already shows Items **and** % Items. Moved table is text only.
- Page 1: **By Dimension** = flat Table + Dimension clustered column; **Drill path** = `Product` clustered column (Dept → Class → Subclass → Item). Do not expect Size/Colour to expand into Class on the table.
- Wireframe sample counts will not match HIST (~199 items, 6 departments).

### 14.3 Snowflake validation (data alignment)

**Purpose:** prove the Power BI Import model matches `MEDALLION_HIST_DB.GOLD`, and that the band story is real. Run these in **Snowsight** against `MEDALLION_HIST_DB`. Compare each result to a card or visual in Desktop. Paste the numbers into a short evidence note (or `evidence/EVIDENCE.md`) — one line per check is enough.

**Before you start:** Home → **Refresh** in Desktop so Import matches the warehouse. Year / Quarter slicers are disconnected, so a plain `SUM` card of `FCT_SALES[NET_SALES_AMT]` ignores them (good for the all-period check). Band visuals use the Year/Quarter slicers through `Sel Q Idx`.

#### V1 — All-period Net Sales (model vs warehouse)

```sql
-- Snowsight
SELECT ROUND(SUM(NET_SALES_AMT), 2) AS net_sales
FROM MEDALLION_HIST_DB.GOLD.FCT_SALES;
```

**Desktop:** scratch Card → `Net Sales` (or Sum of `NET_SALES_AMT`) with Year/Quarter left alone (disconnected slicers do not filter this fact sum).  
**Pass:** both ≈ **40,588,605.49** (small rounding OK). Delete the scratch card.

#### V2 — Selected quarter Net Sales and item count (2026 Q4)

```sql
SELECT
    ROUND(SUM(f.NET_SALES_AMT), 2) AS net_sales,
    COUNT(DISTINCT i.ITEM_ID) AS items_with_sales
FROM MEDALLION_HIST_DB.GOLD.FCT_SALES f
JOIN MEDALLION_HIST_DB.GOLD.DIM_DAY d ON d.DAY_KY = f.DAY_KY
JOIN MEDALLION_HIST_DB.GOLD.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
WHERE d.YEAR_NUM = 2026
  AND d.QUARTER_NUM = 4;
-- Optional tighter match to the report: AND i.ACTIVE_FLG = 'Y'
-- (SCD2 can produce multiple ITEM_KY per ITEM_ID; DISTINCT ITEM_ID is what the band engine uses.)
```

**Desktop:** Page 1 or 2 → Year **2026**, Quarter **Q4** → Selected Quarter table **Items** total, or a scratch Card of `Net Sales` under those slicers (use a measure that respects `Sel Q Idx` / `Band Value`, e.g. sum of `Net Sales By Band` with Band cleared).  
**Pass:** Snowsight `items_with_sales` ≈ Selected Quarter **Items** total (within a few rows — gates may have dropped defective lines). Net Sales should be in the same order of magnitude as the Mix % × total story on the Selected Quarter table.

#### V3 — Band A should own ~70–85% of Net Sales (page-level, 2026 Q4)

This check is qualitative in SQL (full ABC needs the same rank logic as DAX). Use it to confirm the **shape**:

```sql
WITH item_ns AS (
    SELECT i.ITEM_ID, SUM(f.NET_SALES_AMT) AS ns
    FROM MEDALLION_HIST_DB.GOLD.FCT_SALES f
    JOIN MEDALLION_HIST_DB.GOLD.DIM_DAY d ON d.DAY_KY = f.DAY_KY
    JOIN MEDALLION_HIST_DB.GOLD.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
    WHERE d.YEAR_NUM = 2026 AND d.QUARTER_NUM = 4
    GROUP BY i.ITEM_ID
),
ranked AS (
    SELECT ITEM_ID, ns,
           SUM(ns) OVER () AS total_ns,
           SUM(ns) OVER (ORDER BY ns DESC, ITEM_ID
                         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_ns
    FROM item_ns
    WHERE ns > 0
)
SELECT
    COUNT(*) AS band_a_items,
    ROUND(SUM(ns) / MAX(total_ns), 3) AS band_a_sales_share
FROM ranked
WHERE cum_ns - ns < 0.80 * total_ns;   -- first 80% cumulative = Band A
```

**Desktop:** Page 2 Selected Quarter, 2026 Q4 → Band A **Mix %** and **Items**.  
**Pass:** Snowsight `band_a_sales_share` ≈ 0.70–0.85 and close to the table’s Band A Mix %. Item counts will be close, not always exact (Power BI uses the same rule; SCD2/`ITEM_KY` joins can differ slightly if you do not collapse to `ITEM_ID`).

#### V4 — Items that change band between 2026 Q1 and 2026 Q4 (proves Moved table)

```sql
WITH q AS (
    SELECT i.ITEM_ID,
           d.YEAR_NUM * 4 + d.QUARTER_NUM AS qidx,
           SUM(f.NET_SALES_AMT) AS ns
    FROM MEDALLION_HIST_DB.GOLD.FCT_SALES f
    JOIN MEDALLION_HIST_DB.GOLD.DIM_DAY d ON d.DAY_KY = f.DAY_KY
    JOIN MEDALLION_HIST_DB.GOLD.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
    WHERE (d.YEAR_NUM = 2026 AND d.QUARTER_NUM IN (1, 4))
    GROUP BY i.ITEM_ID, d.YEAR_NUM, d.QUARTER_NUM
),
band AS (
    SELECT ITEM_ID, qidx, ns,
           SUM(ns) OVER (PARTITION BY qidx) AS tot,
           SUM(ns) OVER (PARTITION BY qidx ORDER BY ns DESC, ITEM_ID
                         ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum
    FROM q WHERE ns > 0
),
lab AS (
    SELECT ITEM_ID, qidx,
           CASE WHEN cum - ns < 0.80 * tot THEN 'A'
                WHEN cum - ns < 0.95 * tot THEN 'B'
                ELSE 'C' END AS band
    FROM band
)
SELECT COUNT(*) AS moved_items
FROM lab a
JOIN lab b ON a.ITEM_ID = b.ITEM_ID
WHERE a.qidx = 2026 * 4 + 1
  AND b.qidx = 2026 * 4 + 4
  AND a.band <> b.band;
```

**Desktop:** Page 2 → 2026 / Q4 → Moved table row count (filter `Band Moved = 1`).  
**Pass:** Snowsight `moved_items` is in the **~15–46** range and close to the table (guide target ≈ **37**; a few rows of difference from quarantine/SCD is OK). If Snowsight shows dozens and the table is empty, re-check `Band Engine` has `_days` + `TREATAS` (§7.3).

#### V5 — One drill-through slice (Fresh + Band A style smoke test)

```sql
SELECT COUNT(*) AS line_count
FROM MEDALLION_HIST_DB.GOLD.FCT_SALES f
JOIN MEDALLION_HIST_DB.GOLD.DIM_DAY d ON d.DAY_KY = f.DAY_KY
JOIN MEDALLION_HIST_DB.GOLD.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
WHERE d.YEAR_NUM = 2026
  AND d.QUARTER_NUM = 4
  AND i.DEPARTMENT_NM = 'Fresh';   -- use a department that exists in your chart
```

**Desktop:** Page 1 → 2026 Q4 → right-click a **Band A** column for that department → Drill through → Item Sales Detail. **Records** card > 0; Band column filled; Filter Summary shows Quarter + Band + Department.  
**Pass:** Records is **> 0** and in the same ballpark as `line_count` (detail page also filters to the drilled band, so Records can be **lower** than this SQL). If Records = 0, re-paste `Detail Line In Scope` / `Item Band (Detail)` from §13.2.

#### Evidence log (keep it short)

| Check | Snowsight value | Desktop value | Pass (Y/N) |
|-------|-----------------|---------------|------------|
| V1 Net Sales all-period | | | |
| V2 2026 Q4 items / net | | | |
| V3 Band A sales share | | | |
| V4 Moved items Q1→Q4 | | | |
| V5 Drill Fresh (or chosen dept) lines | | | |

Save the filled table under `evidence/` if the course wants proof. Do not paste megabytes of query results into this guide.

---

## 15. Demo script

1. Same HIST Gold model as Report 1; new canvases.
2. Page 1: 2026 Q4, Dimension Department — explain A/B/C/D and Count vs %.
3. Switch to Colour, then Total. **Ctrl+click Next →** to Page 2.
4. Filter one District — “Band A membership changed.”
5. Page 2: four-quarter composition; moved-items table; drill through one band. **Ctrl+click ← Back** to Page 1.
6. **Do not claim:** stored band column, warehouse band view, published app.

---

## 16. Traps

| Trap | Why |
|------|-----|
| Rank inside each department row | Does not match wireframe (A ≈ 80% everywhere) |
| Band by `ITEM_KY` | SCD2 splits items |
| `Is Selected Quarter` on Page 1 charts | No quarter on axis → blank (Report 1 lesson) |
| Hierarchy inside field parameter | Not supported — separate Drill path chart on `Product` (§9.6) |
| Relate `Slicer Period` or `Band` to facts | Breaks disconnected logic |
| Include C → C rows in Moved table | Filter `Band Moved = 1` |
| Build bookmarks before §7.8 passes | You will bookmark wrong numbers |
| `REMOVEFILTERS ( FCT_SALES )` on the detail page without column list | Clears `ITEM_ID` via expand; Band blank / empty table (§13.2) |
| Page nav Action type left as Bookmark | Next/Back must be **Page navigation**, not Bookmark (§12.5) |

---

## 17. Naming and status docs

| Piece | Name |
|-------|------|
| Folder | `report/Sammit_Poudyal_Item_Location_Distribution/` |
| File | `Report2.pbip` |
| Report 1 Challenge (LFL + Top N) | Stays in Report 1 — [`report_guide.md`](report_guide.md) §5 |

Report 2 status lives in [`final_state.md`](final_state.md) §19.6 and §20.4 (updated 4 Dec 2026).

---

*Build A → H in order. Use screenshots for layout; use this file for tables, DAX, Snowflake checks, and reasons.*
