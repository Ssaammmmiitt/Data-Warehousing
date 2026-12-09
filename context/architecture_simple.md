# Costco medallion architecture: simple view

A one-glance version of the 2.2 architecture. It lives on the **Simple view** page of `architecture.drawio` (use the page tabs at the bottom of draw.io). The **Medallion Architecture** page still holds the detailed version with every column. Full reasoning is in [`architecture_notes.md`](architecture_notes.md). Gold query contract: [`schema.md`](schema.md) / [`rules.md`](rules.md) / [`metrics.md`](metrics.md). As-built inventory: [`final_state.md`](final_state.md).

**Snowflake (Dec 2026):** account `KFLGVNL-HWB40045` (`kflgvnl-hwb40045.snowflakecomputing.com`). Live ETL uses `MEDALLION_DB`; Power BI Import uses `MEDALLION_HIST_DB.GOLD` via `PBI_READER` / `PBI_READER_ROLE`.

## How to read the diagram

Data flows left to right through six coloured columns:

**Source files → Bronze (STG) → Silver (TMP) → Gold TGT → Gold Aggregate → Consumers**

### Naming convention

| Table type | Layer / schema | Purpose | Tables |
|---|---|---|---|
| **STG** | Bronze / `BRONZE` | Raw landing, no transformation | `STG_SALES`, `STG_INVENTORY`, `STG_ITEM_MASTER`, `STG_STORE_MASTER` |
| **TMP** | Silver / `SILVER` | Clean and compare against target | `TMP_SALES_LINE`, `TMP_ITEM_LOC_SNAPSHOT`, `TMP_CUSTOMER`, `TMP_ITEM_HIER`, `TMP_LOCN_HIER`; rejects in `AUDIT.C_REJ_TABLE` |
| **TGT** | Gold / `GOLD` | The dimension or fact itself | 10 `DIM_*` + 3 `FCT_*` (2.1 names kept) |
| **Aggregate** | Gold / `GOLD` | Rolled-up marts on top of TGT | `AGG_DAILY_ITEM_LOCN_SALES`, view `VW_DAILY_ITEM_LOCN_SALES` |

There are **no** warehouse “report pack” tables. Reports import Gold TGT (and may use AGG/VW). Proposed objects such as `VW_SALES_REPORT` / `AGG_DAILY_LOCN_SALES` were design notes only — they do not exist.

The `*_YYYYMMDD.csv` drops are source files, not tables, so they keep their file names.

| Symbol | Meaning |
|---|---|
| Document (wavy bottom) | Source file drop |
| Cylinder | Stored table or landed file |
| Red cylinder | `C_REJ_TABLE` (rejected rows, `AUDIT` schema) |
| Rounded chip | Dimension table |
| Red hexagon | Quality gate on a layer boundary |
| Orange block arrow | Facts look up dimension surrogate keys (1:M) |
| Dashed teal box | View (`VW_DAILY_ITEM_LOCN_SALES`) |
| Stick figure | Consumer |
| Green dashed line | `DIM_DAY` seed, the one departure |

Every object carries a small line in the form **format · partitioning · load pattern**, for example `table · DAY_KY · delta`. A facts card at the bottom of each column summarises that layer.

## Layers at a glance

| Layer | Objects | Format | Partitioning | Load | Retention |
|---|---|---|---|---|---|
| Sources | 4 daily drops + 1 seed | CSV | — | sales delta; others full | owned by source |
| Bronze (STG) | 4 STG tables | CSV as landed | `ingest_dt` | sales delta; others full | 400 days |
| Silver (TMP) | 5 TMP tables + quarantine | Snowflake typed tables | `sale_dt`, `snapshot_dt`, `ingest_dt` or none | delta / full | 3 years (quarantine 90 days) |
| Gold TGT | 10 DIM + 3 FCT | Snowflake table | `DAY_KY` (FCT_SALES), `SNAPSHOT_DT` (FCT_INVENTORY), else none | delta (SCD merge / insert); DIM_DAY seed | 7 years |
| Gold Aggregate | 1 AGG + 1 view | table / view | `DAY_KY` | delta (recompute touched days) | 3 years, rebuilt from TGT |
| Consumers | Power BI Reports 1 & 2 | Import mode | — | refresh from HIST Gold | — |

### What each layer guarantees

One line, so the diagram is readable without the essay. The full contracts (guarantees, non-guarantees, retention) are in [`architecture_notes.md`](architecture_notes.md). As-built task behaviour is in [`final_state.md`](final_state.md).

- **STG** is the file as landed, replayable, with no types or dedup.
- **TMP** is typed and deduped; bad rows go to `C_REJ_TABLE`; no surrogate keys.
- **TGT** is the star, with SCD rules and resolved foreign keys.
- **Aggregate** reconciles to `FCT_SALES` and has no line detail.

## Gold TGT in one picture

The diagram groups the 13 TGT tables instead of drawing every column:

- **Customer** (SCD1): `DIM_CUSTOMER`
- **Product hierarchy** (SCD2): `DIM_DEPARTMENT → DIM_CATEGORY → DIM_SUBCATEGORY → DIM_ITEM` (`SIZE_NM` / `COLOUR_NM` on the item, outside the hierarchy)
- **Location hierarchy** (SCD2): `DIM_DIVISION → DIM_REGION → DIM_CITY → DIM_LOCN`
- **Calendar** (seed): `DIM_DAY`
- **Facts**: `FCT_SALES`, `FCT_INVENTORY`, `FCT_PRICE` (derived from price changes in the snapshot)

Dimensions load first, in parallel. Facts load after them, because each fact row needs the dimensions' surrogate keys. `AGG_DAILY_ITEM_LOCN_SALES` in Gold Aggregate rolls up from `FCT_SALES`.

## TMP → TGT feeds

| TMP (Silver) | Feeds TGT (Gold) |
|---|---|
| `TMP_SALES_LINE` | `FCT_SALES` |
| `TMP_ITEM_LOC_SNAPSHOT` | `FCT_INVENTORY`, `FCT_PRICE` |
| `TMP_CUSTOMER` | `DIM_CUSTOMER` |
| `TMP_ITEM_HIER` | Product hierarchy dims |
| `TMP_LOCN_HIER` | Location hierarchy dims |

## Quality gates, reload, control tables

Red hexagons on the diagram are the gates. The assignment wording (fail / quarantine / alert, plus retention) is the table in [`architecture_notes.md`](architecture_notes.md). The as-built catalog — which task runs which gate, and the rewind steps for one bad day — is [`final_state.md`](final_state.md) §10 and §12. Rejected rows land in `AUDIT.C_REJ_TABLE` (not `TMP_QUARANTINE`).

`DIM_DAY` is the green dashed line that skips STG and TMP: the calendar is generated (`DAY_KY = YYYYMMDD`) and is seeded straight into Gold. The write-up of that departure is in `architecture_notes.md`.

## History bulk path (MEDALLION_HIST_DB)

The live daily ETL keeps using **`MEDALLION_DB`**. Long history (2023 → today) for Power BI is loaded into a **clone** only:

1. `CREATE DATABASE MEDALLION_HIST_DB CLONE MEDALLION_DB`, then drop BRONZE/SILVER/GOLD/AUDIT on the clone.
2. Generate files with `scripts/generate_history.py` (same `generate_pipeline_days` as the DAG).
3. Bulk SQL under `include/sql/bulk/`: PUT → Bronze COPY → Silver gates (G3–G6/G12) → SCD2 dims (LAG/LEAD) → facts with **as-of** key lookup → G7–G11/PK → set `C_LOAD_DATES`.
4. Airflow Variable for this work: `include/config/variables_hist.json` (`database = MEDALLION_HIST_DB`). Never point bulk or hist Variable at `MEDALLION_DB`.
5. Idempotent: truncate/delete each layer then reload. Stage verify scripts: `V00` / `V10` / `V20` / `V30`.
6. Desktop: both `.pbip` projects connect to `kflgvnl-hwb40045.snowflakecomputing.com` and refresh `MEDALLION_HIST_DB.GOLD` as `PBI_READER`. Account move: [`snowflake_migration_guide.md`](snowflake_migration_guide.md).

Full steps and recovery: [`history_bulk_guide.md`](history_bulk_guide.md). The Simple view page of `architecture.drawio` has a teal **HISTORY BULK PATH** lane at the bottom.

## Exporting a PNG

In draw.io, open `architecture.drawio` and select the **Simple view** tab. Then choose **File → Export as → PNG**, leave *Selection only* unticked, and set zoom to 100–150%.
