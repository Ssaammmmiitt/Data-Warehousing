# History data brief (2023-01-01 → 2026-11-24)

## How it is generated

| Step | Code | Output |
|---|---|---|
| 1 | `scripts/generate_history.py` | Loops every calendar day; chunks of 90 days |
| 2 | → `generate_complex.generate_pipeline_days(dates, …)` | Four CSVs **per day** |
| 3 | Story / SCD / traffic | `scripts/report_profile.py` (factors by date only) |
| 4 | DAG path | `generate_landing_day` → same `generate_pipeline_days([ds])` → **identical bytes** for that `ds` |

**Per day inside `generate_pipeline_days`:** build static items/stores → `prices_for_day` → `build_sales` / `build_inventory` (RNG seeded with `date.toordinal()` + store index) → **plant defects** → write `item_master` / `store_master` (SCD attrs as-of `d`) → append `defect_log`.

| | |
|---|---|
| History folder | `data/history/files/{sales,inventory,item_master,store_master}_YYYYMMDD.csv` |
| DAG landing | `data/landing/` (same content for that date; different folder) |
| Defect audit | `data/history/defect_log.txt` (history run); DAG also appends `data/store/defect_log.txt` |
| Count | ~1,424 days × 4 ≈ **5,696** files |

**Determinism:** closed-form stock (no multi-day replay) + `random.Random(ordinal * 1009 + store)` → one-day or full-history generate matches. Verified by MD5.

## Shape of the data

| | |
|---|---|
| Sources | `sales_` header delta · `inventory_` **no header** positional · `item_master_` / `store_master_` header full snapshot |
| Estate | 25 stores (1001–1025), 12 districts / 5 regions, 6 departments, ~199 items + premium **100101**, ~6k members |
| Volume | ~650–1,200 sales lines/day; ~80 stocked items/store; inventory rows ≈ stocked × trading stores |
| Money rules | `SALES = QTY × PRICE`; `NET = SALES − DISCOUNT`; tax 8% of net |
| Clean sales | `ITEM_ID` ∈ that store’s stocked list (except planted orphan / nulls) |

## Trading assumptions (`report_profile.py`)

- PY = same ISO week + weekday (**date − 364** for 2023–2026; ISO week 53 of 2026 has no partner).
- Year traffic/price up; Texas (R10/R11) strongest; Mountain soft from 2025; month/weekday/holiday/Black Friday shared both years.
- Opens: **1022** 2024-04-01, **1025** 2026-01-01. Close: **1019** after 2026-08-31. Refit: **1016** 2025-02-03…03-30 (no trade).
- LFL story: Piedmont headline ↑ / LFL ↓; Great Lakes headline ↓ / LFL ↑.
- Discounts deepen over years (Discount % ↑ = bad). Item cohorts: growing / fading / launch / discontinue → ABC band moves.
- Floor stores **1001, 1002, 1003, 1004, 1011, 1013** never fall below base txn count (defect line indices stay valid).
- No late lines: `SALE_DT` = file date (keeps G5 / G11 freshness).

## Where and how defects are planted

**Where in code:** only in `scripts/generate_complex.py`, after clean sales/inventory exist, before CSVs are written.

```
defect_bucket(d) = d.toordinal() % 5          # exclusive class for that calendar day
add_pipeline_outliers_and_anomalies(...)      # bucket 0 only — mutates sales + inventory rows
plant_defects(...)                            # buckets 1–4 — mutates sales (and may append a dup row)
append_defect_log(...)                        # one text line per plant → defect_log.txt
```

**How a day is chosen:** the ordinal modulo is fixed for that date forever (e.g. 2023-01-01 → bucket 1). Any **five consecutive** days hit buckets 0–4. Defects are **not** random — they edit known stores/line skips via `first_row_at(sales, locn_id, skip)`.

| Bucket | Function | What gets written into the CSV | Caught by |
|---|---|---|---|
| **0** | `add_pipeline_outliers_and_anomalies` | **Valid outliers** (must reach Gold): premium `100101` @ 2499.99 on 1001 & 1013; qty 480; deep discount; 0.005 kg; stock 0 / 25k / reserved=on-hand. **Anomalies** (must quarantine): price ×1000, qty 10 000, price ÷100, on-hand 9 999 999 | G12 (anomalies only) |
| **1** | `plant_defects` | Two sales lines at store **1001**, `ITEM_ID` cleared to `""` | G3 |
| **2** | `plant_defects` | One line at **1001**, `SOLD_QTY = -2` | G6 |
| **3** | `plant_defects` | One line at **1002**, `ITEM_ID = 199999` (never in item_master) | G7 |
| **4** | `plant_defects` | Clone of a **1001** line appended → duplicate `(TRANSACTION_ID, LINE_NUM)` | G4 (keep latest row) |

SCD2 city move for store **1008** is separate from the bucket: from `SCD2_FROM` (**2026-11-13**) `store_master` shows Portland; logged as D5 each day from then on. Other SCD (colour, renames, ACTIVE, SCD1 desc) come from `report_profile` when building masters — not from `plant_defects`.

**Pipeline behaviour:** Silver/Gold gates read the CSVs as landed; bad rows → `AUDIT.C_REJ_TABLE` with `GATE_ID` / `REASON_CD`; run stays green for reject gates. Identity: `STG rows = TMP + quarantined`.

## SCD (masters)

| Type | Event |
|---|---|
| SCD2 `DIM_LOCN` | **1008** Spokane→Portland from **2026-11-13**; name/type/ACTIVE on open-close/refit |
| SCD2 item / hier | Colour refresh, Socks→Basics, D05 / R05 renames, ACTIVE on launch/discontinue |
| SCD1 | Item desc (`100150`, `100011` on 2026-11-14); customer email / type |

## Load target

Files feed **`MEDALLION_HIST_DB` only** (clone). Never `MEDALLION_DB`. Steps: [`history_bulk_guide.md`](history_bulk_guide.md). Report built vs not: [`final_state.md`](final_state.md) §19–§20.
