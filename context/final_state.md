# Final state encyclopedia — medallion pipeline, history, and reporting

*Private working notes (gitignored). Snapshot · **9 Dec 2026**.* Inventory of both `.pbip` projects is from TMDL + visual JSON. Snowflake host for both reports: `kflgvnl-hwb40045.snowflakecomputing.com` (`MEDALLION_HIST_DB.GOLD`). The old trial account (`bgwifit-jd83290…`) is retired.

> **How to read this file**
>
> 1. **[1. Current project situation](#1-current-project-situation)** — databases, what is finished, what is not, doc map.
> 2. **[19. Reporting guide](#19-reporting-guide--what-is-built-and-what-is-not)** — Report 1 / Report 2 inventory.
> 3. **[20. Master matrix](#20-master-built-vs-not-built--whole-project)** — built vs not for the whole project.
> 4. **[0. Platform stack](#0-platform-stack--warehouse--database--schema--objects)** then **[A. Sequential run book](#a-sequential-run-book--every-step-in-order)** for one DAG day.
> 5. **Gold query contract (agents / SQL):** [`schema.md`](schema.md) · [`rules.md`](rules.md) · [`metrics.md`](metrics.md). Migration: [`snowflake_migration_guide.md`](snowflake_migration_guide.md).
>
> Do not copy long sections into the other context files. Those files keep one job each (see the doc map in §1).

---

## 0. Platform stack — warehouse → database → schema → objects



Snowflake (and this repo) are built **outside-in**: compute and tenancy first, then containers for data, then objects the DAG fills every day. Nothing in Gold exists until something above it in this stack exists.

### 0.1 The hierarchy (simple picture)

```
Snowflake account
 └── Role MEDALLION_ROLE  +  User AIRFLOW_SVC (key-pair)
      └── Warehouse MEDALLION_WH          ← compute (credits when running)
           └── Database MEDALLION_DB      ← namespace boundary
                ├── Schema BRONZE         ← STG tables, file formats, stage
                ├── Schema SILVER         ← TMP tables
                ├── Schema GOLD           ← sequences, DIM_/FCT_/AGG_, view
                └── Schema AUDIT          ← C_* control, C_REJ_TABLE, recon
```

| Layer | What it is | Analogy |
|---|---|---|
| **Account** | Your Snowflake tenant | The building |
| **Role + user** | Who is allowed to act | Badge + identity |
| **Warehouse** | CPU/memory that runs SQL | The engine that burns fuel when on |
| **Database** | Top data container | Floor of the building |
| **Schema** | Layer folder (Bronze/Silver/Gold/Audit) | Room on that floor |
| **Table / stage / format / sequence / view** | Actual objects | Furniture in the room |

**Rule of thumb:** you cannot create a table without a schema; a schema needs a database; SQL needs a warehouse to execute; the pipeline user needs a role with grants on all of the above.

### 0.2 When each piece is created (timeline)

| When | Where (file / UI) | Who runs it | Creates |
|---|---|---|---|
| **Once per account (manual)** | Snowsight worksheet: `include/sql/setup/00_bootstrap.sql` | Human with ACCOUNTADMIN / SYSADMIN+SECURITYADMIN | Warehouse `MEDALLION_WH`, database `MEDALLION_DB`, role `MEDALLION_ROLE`, schemas BRONZE/SILVER/GOLD/AUDIT (first time), service user `AIRFLOW_SVC` + RSA public key, grants |
| **Once on your laptop** | `secrets/rsa_key.pub` + Airflow UI | You | Key pair; Connection `snowflake_medallion`; Connection `fs_landing`; Variable `medallion_config` (database name, schema names, warehouse name, paths, outlier rules) |
| **Every DAG run (automatic)** | Task `setup_platform` → `runner.ddl_files()` | `AIRFLOW_SVC` via Airflow | Re-asserts schemas (`00_schemas.sql`), file formats, internal stage, **all** tables/sequences/views with `IF NOT EXISTS` |
| **Every DAG run (data path)** | Tasks after setup | Same | PUT files → COPY into STG → TMP → DIM/FCT → AGG → AUDIT rows |
| **Optional wipe** | `evidence/snowsight/00_reset_fresh_start.sql` | You in Snowsight | Drops layer schemas (objects gone); next `setup_platform` recreates empty shells |

Bootstrap is **not** in the DAG on purpose: creating warehouses/users needs elevated roles. The DAG only uses `MEDALLION_ROLE`, which can create objects *inside* schemas it owns.

### 0.3 Bootstrap order inside `00_bootstrap.sql` (why this order)

```
1. USE ROLE SYSADMIN
2. CREATE WAREHOUSE IF NOT EXISTS MEDALLION_WH     -- need compute before useful work
3. CREATE DATABASE IF NOT EXISTS MEDALLION_DB      -- container before schemas
4. USE ROLE SECURITYADMIN
5. CREATE ROLE MEDALLION_ROLE + grant to admins
6. USE ROLE SYSADMIN
7. GRANT USAGE ON WAREHOUSE + USAGE/CREATE SCHEMA ON DATABASE TO MEDALLION_ROLE
8. USE ROLE MEDALLION_ROLE + USE WAREHOUSE
9. CREATE SCHEMA BRONZE, SILVER, GOLD, AUDIT       -- as MEDALLION_ROLE so it OWNS them
10. CREATE USER AIRFLOW_SVC (TYPE=SERVICE, RSA key, default WH/DB/role)
11. GRANT ROLE MEDALLION_ROLE TO AIRFLOW_SVC
```

| Choice | Why |
|---|---|
| Warehouse before heavy SQL | Statements need a warehouse to run; auto-suspend 60s saves credits |
| Database before schemas | Schemas live in a database |
| Schemas created **as MEDALLION_ROLE** | Ownership: pipeline can later CREATE TABLE/STAGE without SYSADMIN |
| Service user (no password / no Snowsight login) | Key-pair only; fits automation + MFA exemption for TYPE=SERVICE |
| X-Small + auto-suspend | Demo cost control |

**If you skip bootstrap:** Airflow connects nowhere useful; `setup_platform` fails (no database/grants).

**If you create schemas as SYSADMIN and forget to grant ownership:** `AIRFLOW_SVC` can USE database but cannot create tables.

### 0.4 What `setup_platform` does every day (object order)

Called first in the DAG. One Snowflake session, this file order from `runner.ddl_files()`:

```
setup/00_schemas.sql          → CREATE SCHEMA IF NOT EXISTS ×4
setup/01_file_formats.sql     → FF_CSV_HEADER, FF_CSV_POSITIONAL (OR REPLACE OK)
setup/02_stages.sql           → MY_INT_STAGE IF NOT EXISTS (never OR REPLACE)
ddl/bronze/*.sql              → STG_SALES, STG_INVENTORY, STG_ITEM_MASTER, STG_STORE_MASTER
ddl/silver/*.sql              → TMP_* tables
ddl/gold/sequences.sql        → SEQ_*_KY first
ddl/gold/dim_*.sql, fct_*.sql, agg_*.sql
ddl/gold/vw_*.sql             → views last
ddl/audit/*.sql               → C_BATCH_*, C_PARAM, C_LOAD_DATES, C_REJ_TABLE, RECON_DAILY_CHECKS
```

| Object type | Schema | Created by | Filled by |
|---|---|---|---|
| File formats | BRONZE | `setup_platform` | Used by COPY |
| Stage `MY_INT_STAGE` | BRONZE | `setup_platform` | PUT in bronze / seed put |
| `STG_*` | BRONZE | `setup_platform` | `load/bronze/stg_*.sql` (DELETE day + COPY) |
| `TMP_*` | SILVER | `setup_platform` | `load/silver/*.sql` |
| `SEQ_*`, `DIM_*`, `FCT_*`, `AGG_*`, `VW_*` | GOLD | `setup_platform` | `load/gold/*` |
| `C_*`, `RECON_*`, `C_REJ_TABLE` | AUDIT | `setup_platform` | control tasks, gates, callbacks |

Names like `MEDALLION_DB` / `BRONZE` are **not hard-coded in the DAG** — they come from Variable `medallion_config` into SQL templates (`{{ var.json.medallion_config.database }}`, `.schemas.bronze`, `.warehouse`, …). The Connection supplies account/user/private key and often default warehouse.

### 0.5 End-to-end “where is it implemented?” map

| Concern | Implemented in |
|---|---|
| Create WH / DB / role / user | `include/sql/setup/00_bootstrap.sql` (manual Snowsight) |
| Re-create schemas if dropped | `setup/00_schemas.sql` via `setup_platform` |
| Table DDL | `include/sql/ddl/<layer>/*.sql` via `setup_platform` |
| Auth to Snowflake | Airflow Connection `snowflake_medallion` + `AIRFLOW_SVC` key |
| Paths / DB / schema names / outliers | Airflow Variable `medallion_config` |
| Landing file arrival | Connection `fs_landing` + FileSensor |
| Daily data movement | `dags/retail_medallion_daily.py` + `include/sql/load|stage|gates|checks` |
| Shared Python (PUT helpers, rewind, G2, callbacks) | `include/medallion/runner.py` |
| Fake source files | `scripts/generate_complex.py` (task `generate_landing_day`) |
| Local CSV land/archive | `data/landing`, `data/archive` (host mounts into containers) |

### 0.6 Runtime flow after objects exist (data, not DDL)

```
Laptop/container disk          Snowflake
─────────────────────          ─────────────────────────────
generate CSVs → landing/
FileSensor sees files
                 PUT ───────► @BRONZE.MY_INT_STAGE/<ds>/
                 COPY ──────► BRONZE.STG_*
                 SQL ───────► SILVER.TMP_*  (+ AUDIT.C_REJ_TABLE)
                 SQL ───────► GOLD.DIM_* / FCT_* / AGG_*
                 SQL ───────► AUDIT.C_PARAM / C_BATCH_LOG / C_LOAD_DATES / RECON_*
archive landing → archive/<ds>/
```

Warehouse `MEDALLION_WH` is what actually executes those SQL statements (auto-resume on query, auto-suspend when idle).

### 0.7 Presentation one-liner

> “We bootstrap once: warehouse, database, role, service user, four schemas. Every day Airflow’s first task ensures formats, stage, and tables exist, then moves data Bronze → Silver → Gold under those schemas, with audit tables recording rejects, recon, and watermarks.”

[↑ Top](#0-platform-stack--warehouse--database--schema--objects) · [Master map →](#master-map--jump-anywhere) · [Sequential run book →](#a-sequential-run-book--every-step-in-order)

---

## Master map — jump anywhere

| Want… | Go to |
|---|---|
| **Warehouse → DB → schema → tables (when/where)** | [0. Platform stack](#0-platform-stack--warehouse--database--schema--objects) |
| **Step-by-step of one DAG run (Python + SQL in order)** | [A. Sequential run book](#a-sequential-run-book--every-step-in-order) |
| Visual flow trees | [3. DAG flow structure](#3-dag-flow-structure-how-one-day-runs) |
| Why MERGE / FORCE / OVERWRITE / SCD | [8. SQL pattern encyclopedia](#8-sql-pattern-encyclopedia) |
| Gate G1–G12 meanings | [10. Gate catalog](#10-gate-catalog) |
| Every helper in `runner.py` | [6. runner.py](#6-runnerpy--every-helper) |
| Generator / defects | [7. generate_complex.py](#7-generate_complexpy--source-factory) |
| Rewind one bad day | [12. Reload / rewind](#12-reload--rewind) |
| What evidence proved | [13. Evidence timeline](#13-evidence-timeline-what-happened-after-what) |
| Every `.sql` file appendix | [18. Appendix](#18-appendix--every-sql-file-purpose-patterns-what-if) |
| Failure cheat sheet | [16. Failure modes](#16-failure-modes--design-departures) |
| **Presentation / demo Q&A (easy→extreme)** | [B. Q&A bank](#b-presentation--demo-qa-bank) |
| Pipeline limitations (spoken) | [B7 Limitations](#b7-limitations-of-this-pipeline-say-these-out-loud) |
| **What exists today (DBs, history, report)** | [1. Current project situation](#1-current-project-situation) |
| **Report built vs not built (detailed)** | [19. Reporting guide](#19-reporting-guide--what-is-built-and-what-is-not) |
| **Whole-project built / not built matrix** | [20. Master matrix](#20-master-built-vs-not-built--whole-project) |

### Quick sequence strip (one day)

```
[01 setup_platform]
 → [02 c_batch_scripts] → [03 c_param]
 → [04 generate_landing_day] → [05 wait_for_files ×4]
 → [06 bronze.ingest_one ×4] → [07 assert_stage_g1] → [08 archive]
 → [09 tmp_sales_line] → [10 customer ‖ inventory] → [11 g06b] → [12–13 hier] → [14 identity]
 → [15 rewind?] → [16–17 dim_day] → [18–21 item dims ‖ 22–25 locn dims] → [26 customer]
 → [27 g07] → [28 alert→fct_sales ‖ 29 g08→inv ‖ 30 price→g10]
 → [31 agg] → [32 recon rows] → [33 assert G9/G11] → [34 PK] → [35 c_load_dates]
```

Each `[nn …]` is detailed in [A. Sequential run book](#a-sequential-run-book--every-step-in-order).

---

## Table of contents

1. **[0. Platform stack — warehouse → DB → schema → objects](#0-platform-stack--warehouse--database--schema--objects)** ← start here for Snowflake hierarchy
2. **[A. Sequential run book — every step in order](#a-sequential-run-book--every-step-in-order)** ← DAG execution order
3. **[B. Presentation & demo Q&A bank](#b-presentation--demo-qa-bank)** ← interview / demo questions
4. **[1. Current project situation](#1-current-project-situation)** ← finished / not finished / doc map
5. [2. Big picture — medallion promise](#2-big-picture-medallion-promise)
6. [3. DAG flow structure (how one day runs)](#3-dag-flow-structure-how-one-day-runs)
7. [4. DAG Python file — line-by-line / function-by-function](#4-dag-python-file-line-by-line-function-by-function)
8. [5. config.py — shared constants](#5-configpy-shared-constants)
9. [6. runner.py — every helper](#6-runnerpy-every-helper)
10. [7. generate_complex.py — source factory](#7-generate_complexpy-source-factory)
11. [8. SQL pattern encyclopedia](#8-sql-pattern-encyclopedia)
12. [9. Stage-by-stage deep dive (tasks + SQL + what-if)](#9-stage-by-stage-deep-dive-tasks-sql-what-if)
13. [10. Gate catalog](#10-gate-catalog)
14. [11. Control / audit tables](#11-control-audit-tables)
15. [12. Reload / rewind](#12-reload-rewind)
16. [13. Evidence timeline (what happened after what)](#13-evidence-timeline-what-happened-after-what)
17. [14. Tests, docker, evidence tools](#14-tests-docker-evidence-tools)
18. [15. Complete SQL file index](#15-complete-sql-file-index)
19. [16. Failure modes & design departures](#16-failure-modes-design-departures)
20. [17. Ideas to keep](#17-ideas-to-keep)
21. [18. Appendix — every SQL file (purpose, patterns, what-if)](#18-appendix-every-sql-file-purpose-patterns-what-if)
22. **[19. Reporting guide — what is built and what is not](#19-reporting-guide--what-is-built-and-what-is-not)** ← Report 1 / 2 inventory
23. **[20. Master built vs not built — whole project](#20-master-built-vs-not-built--whole-project)** ← one matrix for everything

---

## A. Sequential run book — every step in order

This chapter is the **execution model**: what Airflow runs for one business date `ds`, in dependency order, including nested Python calls and SQL statements. Parallel branches are marked. After every step: **what**, **code/SQL**, **why this design**, **what if absent**.

**Cross-cutting (every task):** after SUCCESS / FAILED / UP_FOR_RETRY, Airflow invokes `runner.log_success|log_failure|log_retry` → `load/audit/c_batch_log.sql` (never raises).

**Jump:** [Master map](#master-map--jump-anywhere) · [Step 01](#step-01-setup_platform) · [Bronze](#step-06-bronzeingest_one--mapped--4) · [Silver](#step-09-silverload_tmp_sales_line) · [Gold dims](#step-15-gold_dimsrewind_gold_for_reload) · [Gold facts](#step-27-gold_factsg07_keys_resolve) · [Reconcile](#step-31-reconcileload_agg_daily_item_locn_sales) · [End](#step-35-load_c_load_dates)

---

### Model legend

| Symbol | Meaning |
|---|---|
| **SEQ** | Must finish before the next SEQ step |
| **PAR** | May run in parallel with siblings |
| **PY** | Python `@task` or helper |
| **SQL** | `SQLExecuteQueryOperator` or `runner.run_sql_file` / `fetch` |
| **WHY** | Why this pattern was chosen over the obvious alternative |

---

### Step 01 — `setup_platform`

**SEQ · PY** · ON_FAIL = FAIL

| | |
|---|---|
| **What** | Create every missing Snowflake object for this project in one session. |
| **Calls** | `runner.ddl_files()` → ordered list; `runner.run_sql_files(files, ds=ds)`. |
| **SQL run (in order)** | `setup/00_schemas.sql` → `setup/01_file_formats.sql` → `setup/02_stages.sql` → all `ddl/bronze/*.sql` → `ddl/silver/*.sql` → `ddl/gold/sequences.sql` then other gold DDL → `ddl/audit/*.sql` (views last). |
| **WHY** | `IF NOT EXISTS` tables preserve history; formats may `OR REPLACE` (no rows); stage must **not** `OR REPLACE` (would wipe staged files). One session so dependent DDL sees prior creates. |
| **Why not** | Running DDL only once manually → new environments break; `CREATE OR REPLACE` on STG → wiped multi-day Bronze (bug that was fixed). |
| **If missing** | First COPY/MERGE fails with object-does-not-exist. |

[↑ Top](#master-map--jump-anywhere) · [Next →](#step-02-load_c_batch_scripts)

---

### Step 02 — `load_c_batch_scripts`

**SEQ · SQL** · `load/audit/c_batch_scripts.sql` · ON_FAIL = FAIL

| | |
|---|---|
| **What** | MERGE the canonical task registry into `AUDIT.C_BATCH_SCRIPTS` (RUN_SEQ 10…390). |
| **WHY** | In-data documentation of order, targets, gates, ON_FAIL; tests assert it matches the DAG. |
| **Why MERGE** | Idempotent upsert by `TASK_ID` — re-runs refresh metadata without duplicates. |
| **If missing** | Pipeline still loads data, but audit/registry/tests drift. |

[← Prev](#step-01-setup_platform) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-03-load_c_param)

---

### Step 03 — `load_c_param`

**SEQ · SQL** · `load/audit/c_param.sql` · ON_FAIL = FAIL

| | |
|---|---|
| **What** | DELETE+INSERT name/value rows for this `run_id`: `BUSINESS_DT`, paths, outlier rules, `G8_MAX_DRIFT`, `ORPHAN_MAX_PCT`, `RUN_TYPE`, `TRY_NUMBER`. |
| **WHY** | Reproducibility — you can answer “what knobs did this batch use?” without reading Airflow UI. |
| **Why DELETE+INSERT not MERGE** | Whole param set for a batch is replaced as a unit; simpler than per-key merge. |
| **If missing** | No param audit; rewind later still adds `GOLD_REWOUND_FROM` only if rewind SQL runs. |

[← Prev](#step-02-load_c_batch_scripts) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-04-generate_landing_day)

---

### Step 04 — `generate_landing_day`

**SEQ · PY** · ON_FAIL = FAIL

|                                     |                                                                                                                                                                                                                                                                                                                                           |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **What**                            | Write four CSVs for `ds` into `landing_path`; append planted defects to `defect_log.txt`.                                                                                                                                                                                                                                                 |
| **Calls**                           | `runner.generate_day(ds)` → `generate_complex.generate_pipeline_days([date], landing_dir=…)`.                                                                                                                                                                                                                                             |
| **Nested functions (typical path)** | `build_items` → `build_stores` → `build_stocked_by_store` → `stock_as_of` (replay from `STOCK_ANCHOR`) → `build_sales` → `prices_for_day` → `build_inventory` → `add_pipeline_outliers_and_anomalies` / `plant_defects` (bucket `toordinal()%5`) → `item_master_for_day` → `store_master_for_day` → `write_csv` ×4 → `append_defect_log`. |
| **WHY in-DAG generation**           | Self-contained demo (no external producer). Production would drop this task and only sensor real drops.                                                                                                                                                                                                                                   |
| **WHY** `stock_as_of`               | One-day generate matches multi-day generate for the same calendar date.                                                                                                                                                                                                                                                                   |
| **WHY exclusive buckets**           | Any five consecutive days prove every defect class once.                                                                                                                                                                                                                                                                                  |
| **If missing**                      | Sensors time out; nothing lands.                                                                                                                                                                                                                                                                                                          |

[← Prev](#step-03-load_c_param) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-05-wait_for_files)

---

### Step 05 — `wait_for_files` (×4 mapped)

**SEQ · FileSensor · G1 arrival** · ON_FAIL = FAIL (timeout)

| | |
|---|---|
| **What** | Wait until `sales_`, `inventory_`, `item_master_`, `store_master_{{ ds_nodash }}.csv` exist under `fs_landing`. |
| **Settings** | poke 20s, timeout 600s, `mode=reschedule`. |
| **WHY FileSensor** | Explicit arrival gate before PUT/COPY; teaches G1. |
| **WHY reschedule** | Frees worker slots between pokes. |
| **WHY short timeout** | Learning feedback; production would be hours. |
| **If missing** | Bronze might PUT missing paths / race generation. |

[← Prev](#step-04-generate_landing_day) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-06-bronzeingest_one--mapped--4)

---

### Step 06 — `bronze.ingest_one` (mapped ×4)

**PAR across sources · PY** · ON_FAIL = FAIL · Sources order: sales, inventory, item_master, store_master

For **each** source, sequential inside the mapped task:

#### 06a — `runner.run_sql_file("stage/put_file.sql", params={source, overwrite: TRUE})`

| | |
|---|---|
| **SQL** | `PUT file://…/{source}_{ds_nodash}.csv` → `@MY_INT_STAGE/{ds}/` with `AUTO_COMPRESS=TRUE`, `OVERWRITE=TRUE`. |
| **WHY OVERWRITE=TRUE** | Rerun / corrected file must replace staged gzip. Default template FALSE would leave stale bytes. |
| **WHY AUTO_COMPRESS** | Snowflake stores `.csv.gz`; COPY `FILES=` must match. |

#### 06b — `runner.g2_check(source, ds)`

| | |
|---|---|
| **What** | Open local CSV; enforce `SOURCE_CONTRACTS` column count; require ≥1 data row; return row count. |
| **WHY Python before COPY** | Fast, clear errors; avoids partial ABORT mysteries. Inventory has **no header** (8 cols); others have headers. |
| **If skipped** | Misaligned columns may ABORT COPY or land wrong VARCHAR fields. |

#### 06c — `runner.run_sql_file("load/bronze/stg_{source}.sql")`

|                                               |                                                                                                             |
| --------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| **SQL pattern**                               | `DELETE WHERE _INGEST_DT = ds` then `COPY INTO … FORCE=TRUE ON_ERROR=ABORT`.                                |
| **WHY DELETE+FORCE**                          | Idempotent day replace. FORCE alone without DELETE duplicates; DELETE without FORCE often loads 0 on rerun. |
| **WHY VARCHAR STG**                           | Bronze = as-landed; typing is Silver’s job.                                                                 |
| **WHY inject** `_INGEST_DT` **/** `_BATCH_ID` | Partition and lineage must not be trusted from the file.                                                    |
| **Inventory special**                         | Positional `$1…$8` + `FF_CSV_POSITIONAL` (contracted order).                                                |

Returns data-row count → `C_BATCH_LOG.ROWS_AFFECTED`.

[← Prev](#step-05-wait_for_files) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-07-bronzeassert_stage_g1)

---

### Step 07 — `bronze.assert_stage_g1`

**SEQ · PY · G1 stage** · ON_FAIL = FAIL

| | |
|---|---|
| **Calls** | `runner.list_stage(ds)` → `checks/list_stage.sql` LIST + `RESULT_SCAN` for name/size. |
| **Assert** | Exactly 4 non-empty stage objects for `ds`. |
| **WHY after all ingest** | Catches partial mapped failure / empty PUT. |
| **If missing** | Incomplete day can proceed into Silver. |

[← Prev](#step-06-bronzeingest_one--mapped--4) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-08-bronzearchive_landing)

---

### Step 08 — `bronze.archive_landing`

**SEQ · PY** · ON_FAIL = FAIL

| | |
|---|---|
| **What** | `Path.replace` each landing CSV → `archive_path/{ds}/`. |
| **WHY after successful stage assert** | Don’t archive the only local copy before COPY succeeded. |
| **WHY move not copy** | Landing stays clean for the next day’s sensor. |
| **If missing** | Ops confusion; Snowflake already has data. |

[← Prev](#step-07-bronzeassert_stage_g1) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-09-silverload_tmp_sales_line)

---

### Step 09 — `silver.load_tmp_sales_line`

**SEQ · SQL** · `load/silver/tmp_sales_line.sql` · ON_FAIL = REJECT (run stays green)

**Statement order inside the file:**

1. DELETE day’s `C_REJ_TABLE` rows for `TMP_SALES_LINE`
2. DELETE day’s `TMP_SALES_LINE`
3. **G3** INSERT rejects — null keys
4. **G4** INSERT rejects — duplicate txn+line (keep max `_SOURCE_ROW_NUM`)
5. **G5** INSERT rejects — sale date window
6. **G6** INSERT rejects — qty / net math
7. **G12** INSERT rejects — outlier Variable rules vs inventory ref price
8. INSERT typed survivors (`TRY_TO_*`) anti-joined to rejects

| | |
|---|---|
| **WHY this gate order** | First structural key failures get the “true” reason; later gates skip already-quarantined rows. |
| **WHY REJECT not FAIL** | One bad POS line must not kill the whole day; recon still balances via rejects. |
| **WHY clear rejects for the day** | Rerun must not stack duplicate quarantine rows. |
| **If missing** | Dirty sales enter Gold; identity/G11 meaningless. |

[← Prev](#step-08-bronzearchive_landing) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-10-silverload_tmp_customer--and--load_tmp_item_loc_snapshot)

---

### Step 10 — `silver.load_tmp_customer` **and** `load_tmp_item_loc_snapshot`

**PAR after sales · SQL**

#### Customer — `load/silver/tmp_customer.sql`

| | |
|---|---|
| **Pattern** | MERGE from surviving TMP sales ⨝ STG for member attributes. |
| **WHY MERGE** | Members accumulate across days; UPDATE last-seen attrs. |
| **WHY after sales** | Only clean lines contribute customers. |
| **If WHEN MATCHED missing** | Stale names/emails on rerun; or duplicate keys if insert-only. |

#### Inventory snapshot — `load/silver/tmp_item_loc_snapshot.sql`

| | |
|---|---|
| **Pattern** | DELETE day rejects+TMP → G3 → G12 on_hand → INSERT typed (computes `AVAILABLE_QTY`). |
| **WHY not reject G6b here** | Reserved > on hand is soft; still a valid stock row → ALERT later. |
| **WHY after sales (DAG wiring)** | Shares Silver phase; G12 sales uses inventory ref price already in Bronze for the day. |

[← Prev](#step-09-silverload_tmp_sales_line) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-11-silverg06b_alert)

---

### Step 11 — `silver.g06b_alert`

**After inventory snapshot · PY · ALERT** · does **not** block hierarchies

| | |
|---|---|
| **SQL** | `gates/g06b_reserved_vs_on_hand.sql` |
| **What** | Print count of reserved > on hand; return len. |
| **WHY ALERT** | Ops visibility without quarantining usable stock rows. |
| **If it failed the run** | Over-strict for a soft inventory inconsistency. |

[← Prev](#step-10-silverload_tmp_customer--and--load_tmp_item_loc_snapshot) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-12-silverload_tmp_item_hier)

---

### Step 12 — `silver.load_tmp_item_hier`

**SEQ after both after_sales · SQL** · `INSERT OVERWRITE`

| | |
|---|---|
| **What** | Replace entire `TMP_ITEM_HIER` with today’s typed item→dept denormalized rows. |
| **WHY INSERT OVERWRITE** | Gold SCD2 only needs today’s hierarchy slice; simplest full snapshot. |
| **WHY not multi-day TMP history** | Unused; Gold filters `_INGEST_DT = ds`. |
| **If append without clear** | Duplicate natural keys → SCD2 mis-fires. |

[← Prev](#step-11-silverg06b_alert) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-13-silverload_tmp_locn_hier)

---

### Step 13 — `silver.load_tmp_locn_hier`

**SEQ · SQL** · same OVERWRITE pattern for location→division.

| | |
|---|---|
| **WHY after item hier in chain** | Stable Silver completion order before identity; either order would work for Gold, but chain keeps one identity assert at the end. |

[← Prev](#step-12-silverload_tmp_item_hier) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-14-silverassert_sales_identity)

---

### Step 14 — `silver.assert_sales_identity`

**SEQ · PY · FAIL**

| | |
|---|---|
| **SQL** | `checks/silver_identity_sales.sql` → `(stg, tmp, quar)` |
| **Assert** | `stg == tmp + quar` for sales. |
| **WHY** | Proves Silver never silently drops rows (every Bronze row is TMP or reject). |
| **If missing** | Loss only shows up later (or never) in G11. |

[← Prev](#step-13-silverload_tmp_locn_hier) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-15-gold_dimsrewind_gold_for_reload)

---

### Step 15 — `gold_dims.rewind_gold_for_reload`

**SEQ · PY** · often no-op

| | |
|---|---|
| **Calls** | `runner.rewind_gold_if_past_day(ds, run_id)` |
| **Nested** | `fetch(checks/gold_high_water.sql)` → if `ds < high_water` then `run_sql_file(load/gold/rewind_from_ds.sql)`. |
| **Rewind SQL does** | Log `GOLD_REWOUND_FROM`; delete Gold facts/SCD2 versions from D forward; reopen closed-at-boundary rows; set Gold `LAST_LOAD_DT = D−1`. Leaves `DIM_DAY` / `DIM_CUSTOMER`. |
| **WHY** | SCD2/soft-close/price close with `END=ds−1`. Replaying old D on top of newer Gold corrupts “current”. |
| **WHY not always** | Latest-day Clear is idempotent without rewind. |
| **If missing on past-day backfill** | Worst class of silent historical corruption. |

[← Prev](#step-14-silverassert_sales_identity) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-16-gold_dimsput_seed_dim_day)

---

### Step 16 — `gold_dims.put_seed_dim_day`

**SEQ · SQL** · `stage/put_seed_dim_day.sql`

| | |
|---|---|
| **What** | PUT `seed_dim_day.csv` → `@MY_INT_STAGE/seed/` OVERWRITE TRUE. |
| **WHY seed path** | Calendar is reference data, not a daily retailer drop. |
| **WHY straight to Gold later** | Intentional departure — no Bronze/Silver for calendar. |

[← Prev](#step-15-gold_dimsrewind_gold_for_reload) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-17-gold_dimsload_dim_day)

---

### Step 17 — `gold_dims.load_dim_day`

**SEQ · SQL** · DELETE all + COPY FORCE seed

| | |
|---|---|
| **WHY full replace (SCD0)** | Calendar is static reference; simplest idempotent load. |
| **If incremental MERGE** | More code for no benefit at this scale. |

[← Prev](#step-16-gold_dimsput_seed_dim_day) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-18-item-dimension-chain)

---

### Steps 18–21 — Item dimension chain (SEQ)

`load_dim_department` → `load_dim_category` → `load_dim_subcategory` → `load_dim_item`

| | |
|---|---|
| **Pattern each** | SCD2: UPDATE close current when HASH(attrs) changes (`END=ds−1`) → INSERT new current (`START=ds`) when no current remains. |
| **WHY parents first** | Child joins parent `*_KY` where `CURRENT_FLG`. |
| **WHY HASH compare** | Detect true attribute change; avoid version spam. |
| **dim_item extra** | After SCD2, SCD1 UPDATE of `ITEM_DESC` in place (`EQUAL_NULL`). |
| **WHY ITEM_DESC SCD1** | Description edits are noisy; history kept for structural attrs only. |
| **If close skipped** | Multiple CURRENT rows → ambiguous fact joins / PK fails. |

[← Prev](#step-17-gold_dimsload_dim_day) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-22-location-dimension-chain)

---

### Steps 22–25 — Location dimension chain (PAR with item chain)

`load_dim_division` → `load_dim_region` → `load_dim_city` → `load_dim_locn`

| | |
|---|---|
| **Same SCD2 pattern** | Parent-first. |
| **dim_locn special** | HASH includes `CITY_KY` so store 1008 city move (D5 from 13 Nov) opens a new version. |
| **WHY SCD2 for store city** | Business asked for history of location hierarchy moves. |

[← Prev](#step-18-item-dimension-chain) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-26-gold_dimsload_dim_customer)

---

### Step 26 — `gold_dims.load_dim_customer`

**SEQ after both hierarchy leaves · SQL** · SCD1 MERGE

| | |
|---|---|
| **Source** | `TMP_CUSTOMER WHERE _INGEST_DT = ds` |
| **WHY SCD1** | Member profile overwrites; no effective dating required for this brief. |
| **WHY after both spines** | Ensures dims exist before facts; customer is independent of item/locn keys but gated for a single Gold-dims completion point. |
| **If missing** | `CUSTOMER_KY` null more often; still LEFT JOINed on facts. |

[← Prev](#step-22-location-dimension-chain) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-27-gold_factsg07_keys_resolve)

---

### Step 27 — `gold_facts.g07_keys_resolve`

**SEQ fork root · SQL · REJECT**

| | |
|---|---|
| **SQL** | Delete prior G7 rejects for day → INSERT orphans where current `DIM_ITEM` or `DIM_LOCN` missing. |
| **WHY before facts** | Account for rows that INNER JOIN would otherwise drop silently. |
| **WHY REJECT not FAIL** | One orphan (planted 199999) must not fail the day; G11 ORPHANS % watches volume. |
| **If missing** | Silent loss → G11 ROW_COUNT/AMOUNT fail with empty reject trail. |

[← Prev](#step-26-gold_dimsload_dim_customer) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-28-sales-branch)

---

### Step 28 — Sales branch: `g07_alert` → `load_fct_sales`

**PAR branch A**

#### 28a — `g07_alert` (PY · ALERT)

`checks/g07_orphan_summary.sql` — log counts.

#### 28b — `load_fct_sales` (SQL · MERGE)

| | |
|---|---|
| **USING** | TMP sales ⨝ current item/locn dims (INNER) ⟕ customer; `_INGEST_DT = ds`. |
| **ON** | `(TRANSACTION_ID, LINE_NUM)` |
| **WHY MERGE** | Idempotent rerun updates measures/keys in place; new lines insert with sequence. |
| **WHY INNER on dims** | Second belt after G7; never create facts with null item/store keys. |
| **If only INSERT** | Rerun duplicates or needs DELETE day (harder with surrogate keys). |

[← Prev](#step-27-gold_factsg07_keys_resolve) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-29-inventory-branch)

---

### Step 29 — Inventory branch: `g08_inventory_count` → `load_fct_inventory`

**PAR branch B**

#### 29a — `g08_inventory_count` (PY · FAIL)

| | |
|---|---|
| **SQL** | `gates/g08_inventory_count.sql` → today TMP count vs prior STG day. |
| **Rule** | Skip if no prior; else fail if drift > 20%. |
| **WHY before load** | Don’t soft-close a truncated file into history. |
| **WHY 20%** | Demo threshold in `config.py` / params — tunable. |

#### 29b — `load_fct_inventory` (SQL · soft-close)

| | |
|---|---|
| **Pattern** | TEMP `TMP_INV_D` → same-day UPDATE → close older changed/missing → close same-day disappeared → INSERT where no current open. **Never DELETE history.** |
| **WHY soft-close** | Departure: keep stock version history with `EFFECTIVE_END_DT` / `CURRENT_FLG`. |
| **WHY same-day UPDATE** | Rerun without PK clash on `(ITEM_KY,LOCN_KY,SNAPSHOT_DT)`. |
| **If DELETE+INSERT only today** | Lose history; breaks soft-close model. |

[← Prev](#step-28-sales-branch) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-30-price-branch)

---

### Step 30 — Price branch: `load_fct_price` → `g10_price_overlap`

**PAR branch C**

#### 30a — `load_fct_price`

| | |
|---|---|
| **Pattern** | TEMP prices from snapshot → same-day UPDATE → close older on price HASH change → INSERT new period starting `ds`. |
| **WHY from inventory file** | Price changes travel with stock snapshot in this source design. |
| **WHY END = ds−1** | Adjacent periods don’t overlap (G10). |

#### 30b — `g10_price_overlap` (PY · FAIL)

| | |
|---|---|
| **SQL** | Self-join overlapping periods; any row fails. |
| **WHY after load** | Detect bad closes immediately. |
| **If missing** | Ambiguous price-as-of queries. |

[← Prev](#step-29-inventory-branch) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-31-reconcileload_agg_daily_item_locn_sales)

---

### Step 31 — `reconcile.load_agg_daily_item_locn_sales`

**SEQ after all fact branches · SQL**

| | |
|---|---|
| **Pattern** | DELETE `DAY_KY = ds` → INSERT group-by from `FCT_SALES`. |
| **WHY DELETE+INSERT** | Cheap idempotent mart rebuild for one day. |
| **WHY after facts** | AGG must see final FCT. |
| **View** | `VW_DAILY_ITEM_LOCN_SALES` is DDL live rollup (consumers may use AGG or VW). |

[← Prev](#step-30-price-branch) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-32-reconcileload_recon_daily_checks)

---

### Step 32 — `reconcile.load_recon_daily_checks`

**SEQ · SQL** · writes G11

| | |
|---|---|
| **What** | DELETE day’s recon rows → INSERT five checks: ROW_COUNT, AMOUNT, ORPHANS, FRESHNESS, DUPLICATES with PASS/FAIL. |
| **WHY persist** | Evidence/Snowsight can read results without re-deriving. |
| **WHY five checks** | Brief asked for multi-rule reconciliation, not only net sales. |

[← Prev](#step-31-reconcileload_agg_daily_item_locn_sales) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-33-reconcileassert_reconciliation)

---

### Step 33 — `reconcile.assert_reconciliation`

**SEQ · PY · FAIL**

| | |
|---|---|
| **G9** | `gates/g09_agg_equals_fct.sql` must return **no rows**. |
| **G11** | `checks/recon_daily_checks.sql` → exactly 5 rows, all PASS. |
| **WHY assert in Python** | Clear AirflowFailException messages in task logs. |
| **WHY this is the hard fail stage** | After quarantine, only total integrity can stop the train. |

[← Prev](#step-32-reconcileload_recon_daily_checks) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-34-reconcileassert_primary_keys)

---

### Step 34 — `reconcile.assert_primary_keys`

**SEQ · PY · FAIL**

| | |
|---|---|
| **What** | For each `gates/pk_*.sql` (13 Gold tables), `fetch`; any returned row → fail. |
| **Covers** | Fact business keys; dim CURRENT_DUP; SCD2 overlap patterns. |
| **WHY last before watermark** | Don’t stamp success if uniqueness is broken. |
| **If missing** | SCD2 bugs accumulate quietly. |

[← Prev](#step-33-reconcileassert_reconciliation) · [↑ Top](#master-map--jump-anywhere) · [Next →](#step-35-load_c_load_dates)

---

### Step 35 — `load_c_load_dates`

**SEQ · SQL · only on green path**

| | |
|---|---|
| **Pattern** | MERGE targets from `C_BATCH_SCRIPTS`; `LAST_LOAD_DT = GREATEST(existing, ds)`. |
| **WHY last** | Watermark advances only if every gate passed. |
| **WHY GREATEST** | Never move backwards here — only rewind SQL may. |
| **If it ran on red runs** | False high-water → wrong rewind decisions later. |

**End of one-day run.** Callbacks have been writing `C_BATCH_LOG` throughout.

[← Prev](#step-34-reconcileassert_primary_keys) · [↑ Top](#master-map--jump-anywhere) · [Back to flow trees →](#3-dag-flow-structure-how-one-day-runs)

---

### Parallelism summary (same `ds`)

```
                    ┌─ item SCD2 chain ─┐
rewind → seed → day ┤                   ├─► dim_customer
                    └─ locn SCD2 chain ─┘

                         ┌─ g07_alert → fct_sales
g07_keys_resolve ────────┼─ g08 → fct_inventory
                         └─ fct_price → g10
```

`max_active_runs=1` still forces **different calendar days** to run serially across the DAG.

---

### Choice matrix (why these SQL verbs)

| Need | Chosen | Rejected alternative | Why chosen |
|---|---|---|---|
| Idempotent Bronze day | DELETE + COPY FORCE | COPY only / TRUNCATE table | Keeps other days; survives load history |
| Stage refresh | PUT OVERWRITE TRUE | OVERWRITE FALSE | Corrected files must win |
| Hierarchy TMP | INSERT OVERWRITE | DELETE day + INSERT | Whole-table snapshot is enough |
| Members / customers | MERGE | DELETE+INSERT all | Accumulate + update |
| Sales facts | MERGE on txn+line | DELETE day + INSERT | Preserve surrogate; update in place |
| Store/item structural history | SCD2 close+insert | In-place UPDATE | Need versions (1008 move) |
| Item description | SCD1 | SCD2 | Avoid version explosion |
| Inventory history | Soft-close | DELETE snapshot | Keep END dating |
| Mart day | DELETE+INSERT AGG | MERGE AGG | Simple partition rebuild |
| Bad rows | Quarantine REJECT | Fail whole run | Demo + recon accounting |
| Past-day fix | Rewind then replay | Clear old day only | Protect current timeline |

---

[← Prev](#a-sequential-run-book-every-step-in-order) · [↑ Top](#master-map--jump-anywhere) · [Next →](#2-big-picture-medallion-promise)

## 1. Current project situation



*Snapshot date for this encyclopedia: **9 Dec 2026**.* The repo is three finished layers (lessons → daily DAG → multi-year history) plus **Report 1** and **Report 2**, both Import-mode on the **new** Snowflake account’s `MEDALLION_HIST_DB.GOLD`. Short guides: [`report_guide.md`](report_guide.md), [`report2_guide.md`](report2_guide.md). Query contract: [`schema.md`](schema.md) / [`rules.md`](rules.md) / [`metrics.md`](metrics.md). Full inventory: **§19**. Matrix: **§20**. Account move: [`snowflake_migration_guide.md`](snowflake_migration_guide.md).

### 1.0 One-paragraph verdict

You have a teaching-and-evidence grade **Airflow 3 + Snowflake medallion** (`retail_medallion_daily`) that lands four CSVs a day, quarantines bad rows, builds SCD dimensions and soft-close inventory, reconciles G11, and can rewind a past day. History lives in `MEDALLION_HIST_DB` on account `KFLGVNL-HWB40045` (host `kflgvnl-hwb40045.snowflakecomputing.com`); both Power BI reports refresh with `PBI_READER` / `PBI_READER_ROLE`. **Report 1** — QTD Trading Dashboard + Running Total. **Report 2** — ABC bands by `ITEM_ID`, Dimension vs Drill-path dual clustered columns + flat Table, Count/%, 4-quarter migration, Reset bookmarks (Display On for Page 1), hidden Item Sales Detail; SQL↔DAX validation pack under `evidence/report2/` and `report/.../validation.md`. Still open: Report 1 Challenge page, `pDatabase` parameter, inventory/customer pages, warehouse report views, email alerts.

### 1.1 Three databases — do not mix them

| Database | Role | Who writes it | Who reads it |
|---|---|---|---|
| `MEDALLION_DB` | Live daily ETL and the lesson evidence (10–14 Nov 2026, 20 Nov, rewind of 12 Nov) | `retail_medallion_daily` when Variable `medallion_config` points at `include/config/variables.json` | Evidence queries. **Not** the report |
| `MEDALLION_REPORT_DB` | Planned 58-day sample clone from an earlier report-data session | Was designed; offline checks and loader scripts still exist | Superseded for reporting by HIST. Power BI does **not** point here |
| `MEDALLION_HIST_DB` | Clone used for ~4 years of generated history and for Power BI | Bulk SQL in `include/sql/bulk/` plus an optional short DAG parity backfill. Never the live DB | Both Power BI projects (`Report.pbip` and `Report2.pbip`) import `GOLD` from this database |

Optional safety clone named in the history guide: `MEDALLION_DB_SNAPSHOT_YYYYMMDD`. It is a freeze of the live DB, not a reporting source.

**Hard rule that still holds:** history worksheets and `variables_hist.json` must say `MEDALLION_HIST_DB`. Importing `variables.json` sends the DAG back to `MEDALLION_DB`. A `ds` older than Gold’s high water on whichever database the Variable names will rewind that database.

| If you… | Then… |
|---|---|
| Point Power BI at `MEDALLION_DB` | You mix lesson evidence with report totals; Net Sales will not match the HIST figure |
| Run bulk SQL while Variable = `MEDALLION_DB` | You risk wiping or rewriting the evidence DB |
| Clear an old DAG day on HIST after bulk | Rewind deletes everything ≥ that day in Gold |
| Leave Variable on HIST after history work | Tomorrow’s scheduled run writes to the clone, not the live DB |

### 1.2 What is finished (whole project)

| Area | State | Where the detail lives |
|---|---|---|
| Lessons 1–14 and the single daily DAG | Built. File `dags/retail_medallion_daily.py`, id `retail_medallion_daily`. Lesson DAGs `01_`–`14_` are gone from the repo | §A–§18, `LESSONS.md`, `runbook.md` |
| Gates G1–G12, PK checks, five-row G11 | Built on the daily path and reimplemented set-based in bulk SQL | §10; bulk map in `history_bulk_guide.md` |
| Rewind of one bad day | Built (`rewind_from_ds.sql` when `ds` < Gold high water) | §12 |
| Evidence window on the live DB | Proven: empty schemas → 10–14 Nov 2026 → 20 Nov → Clear of 20 Nov → rewind 12 Nov then catch-up | §13, `evidence/EVIDENCE.md` |
| History generator | Built. `scripts/generate_history.py` calls the same `generate_pipeline_days` as the DAG. Story factors live in `scripts/report_profile.py` | `history_data_brief.md` |
| History bulk SQL | Written (`include/sql/bulk/`). The report’s M queries already select `MEDALLION_HIST_DB.GOLD`, and `report_guide.md` records Net Sales **40,588,605.49** as the HIST figure to match. This snapshot did **not** re-query Snowflake | `history_bulk_guide.md` |
| Size / Colour on items | Columns pass Bronze → Silver → Gold; SCD2-tracked; folded onto `DIM_ITEM` in Power Query | Pipeline SQL + §19.2 |
| Six departments (D01–D06) | Built in the generator/profile (includes Beverages, Health & Beauty, Frozen) | `report_profile.py` / `generate_complex.py` |
| Power BI semantic model for Report 1 | Built in `report/Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip`: star fold, 7 model relationships, calendar columns, disconnected `Slicer Quarter` (strict single-select, default **2026 Q4**), Sel/TREATAS cards, YoY labels, trading measures | §19 / `report_guide.md` |
| Report 1 canvases | Two pages populated: **QTD Trading Dashboard**, **Running Total**. Green/red YoY on cards + Page 1 tables (incl. totals). Challenge page not started | §19.4–§19.5 |
| Power BI Report 2 (Item & Location Distribution) | Built: ABC `Band Engine`, Dimension / Drill-path dual charts + flat Table, Count/%, migration, Reset + View bookmarks, drill-through; validation evidence in `report/.../validation.md` | §19.6 / `report2_guide.md` |
| Snowflake account migration | Done. Both reports’ M queries use `kflgvnl-hwb40045.snowflakecomputing.com`. Old trial host retired. Reader user `PBI_READER` | `snowflake_migration_guide.md` Phase 8 |
| Gold query docs | `schema.md` (full column types), `rules.md`, `metrics.md` | context/ |
| Offline tests | `tests/run_all.py` (wiring, determinism, contracts, no Snowflake writes required for the offline set) | §14 |
| Bootstrap + platform DDL | `00_bootstrap.sql` (manual) + `setup_platform` every run | §0 |

**One Airflow run = one business date** `ds`. Multi-day history through the DAG is many runs, oldest first (`max_active_runs=1`). The bulk path is the other way to fill HIST: one set-based pass, then truncate-and-rebuild is the idempotent rerun. Every DAG task attempt tries to write `AUDIT.C_BATCH_LOG` and a failed log write never fails the pipeline.

### 1.3 What is not finished (whole project)

| Gap | Why it matters | Severity for demo |
|---|---|---|
| Report 1 Challenge page | LFL measures exist (not on a visual). Top N + Other not started. Build steps: `report_guide.md` §5 | Medium — LFL DAX ready |
| Report 2 optional “More filters” overlay panel | Class, Size, Colour, District, Location are available in the Filters pane on Report 2; an on-canvas collapsible overlay panel (§12.2) was left optional | Low — all 5 filters work via Filters pane |
| `pDatabase` parameter | The guide asked for one parameter to switch databases. Every M query hardcodes `MEDALLION_HIST_DB` | Low for a fixed HIST demo; high if you switch DBs often |
| Warehouse objects proposed only in research | `VW_SALES_REPORT`, `AGG_DAILY_LOCN_SALES`, `VW_ITEM_QUARTER_BAND`, and `DIM_DAY` ISO/`PY_DAY_KY` columns were a design note. The model uses DAX on `DIM_DAY` (`Year Quarter`, `Day Of Quarter`, date − 364). Do not assume those SQL objects exist | Low — DAX substitutes work for Report 1 |
| Inventory / customer pages | Tables are loaded and related; no measures, no page | Medium for “proof of the star” |
| Email alert | `SMTP_CONN_ID` is unused. Alerts are task logs | Low for the bootcamp demo |
| External stage | Dropped. Internal stage only | Named limitation |
| 58-day `MEDALLION_REPORT_DB` load as the report source | Offline checks were written. The report does not use that database | N/A — superseded by HIST |
| Checklist boxes inside `history_bulk_guide.md` | Left as an operator worksheet. Do not treat an empty box there as “HIST is empty” — the report is already bound to HIST | Operator confusion only |
| Published workspace / app | Desktop `.pbip` only; nothing published | Expected for local work |
| Production ops (SLA, PagerDuty, CDC, multi-region) | Intentionally out of scope | Say out loud in demos (§B7) |

### 1.4 Doc map — one job per file

Do **not** paste long status tables from this file into the others. Each file keeps one job. `ASSUMPTIONS.md` stays the assumption record; this file does not restate its reasoning.

| Question | Read this | Do not also paste it into |
|---|---|---|
| Task order, SQL patterns, gates, rewind, failure modes | This file §A, §8–§12, §16, §18 | `architecture_simple.md` |
| Why a modelling choice was made | `ASSUMPTIONS.md` | this file |
| Lesson steps and checkpoints | `LESSONS.md` | `AGENT_CONTEXT.md` (that file is the teaching contract, not a second encyclopedia) |
| Concept definitions | `THEORY.md` | |
| Commands to run the DAG | `runbook.md` | |
| How to read the draw.io simple page | `architecture_simple.md` | |
| Assignment contracts (retention, layer promises) | `architecture_notes.md` | |
| Commands to load history | `history_bulk_guide.md` | |
| What the history CSVs contain | `history_data_brief.md` | |
| Report 1 status + Challenge | `report_guide.md` | |
| Report 2 build guide (bands, bookmarks, drill through) | `report2_guide.md` | |
| Report 2 validation / UAT results | `report/Sammit_Poudyal_Item_Location_Distribution/validation.md` | |
| Gold schema / query rules / metric formulas | `schema.md`, `rules.md`, `metrics.md` | |
| Move account / repoint Power BI | `snowflake_migration_guide.md` | |
| Report 1 deep-dive (architecture, every measure, concepts) | `report_details.md` | |
| Built vs not built in the report | §19 | `report_guide.md` (short status lives there) |
| Built vs not built for the whole project | §20 | every other context file |

### 1.5 Code map (daily path)

| Piece | State |
|---|---|
| DAG | `dags/retail_medallion_daily.py`. Compose metadata may still know `14_medallion_daily`; delete that dag id in the metadata DB if the UI shows it |
| SQL | `include/sql/` for the daily path, `include/sql/bulk/` for HIST. Templated with `{{ ds }}`, `{{ run_id }}`, `{{ var.json.medallion_config.* }}`. **G1/G2 are not SQL gate files** — FileSensor + `runner.g2_check` + `list_stage` |
| Python | `include/medallion/config.py`, `runner.py`; `scripts/generate_complex.py` (called in-DAG and by the history generator) |
| Evidence | `evidence/EVIDENCE.md`, screenshots, `evidence/snowsight/`. Older reporter: `evidence/run_queries.py` |
| Tests | `tests/run_all.py` → offline checks → `evidence/query-results/tests.txt` |
| Report projects | Report 1: `report/Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip` (`report_guide.md`). Report 2: `report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip` (`report2_guide.md`) |
| History files | `data/history/files/` (gitignored CSVs); generator `scripts/generate_history.py` |
| Airflow Variable (live) | `include/config/variables.json` → `MEDALLION_DB` |
| Airflow Variable (hist) | `include/config/variables_hist.json` → `MEDALLION_HIST_DB` |

### 1.6 Repo layout that matters for demos

```
airflow-medallion/   (or this copied folder)
├── dags/retail_medallion_daily.py          ← the only production DAG
├── include/
│   ├── medallion/{config,runner}.py
│   ├── config/{variables,variables_hist,variables_report}.json
│   └── sql/{setup,ddl,load,gates,checks,stage,bulk}/
├── scripts/
│   ├── generate_complex.py                 ← source factory (DAG + history)
│   ├── generate_history.py / report_profile.py
│   ├── generate_seed_dim_day.py
│   └── load_report_days.ps1 / check_report_days.py   ← 58-day path (legacy)
├── report/
│   ├── Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip    ← Power BI Report 1 (HIST)
│   └── Sammit_Poudyal_Item_Location_Distribution/Report2.pbip    ← Power BI Report 2 (HIST)
├── evidence/                               ← proof pack for lessons
├── tests/run_all.py
├── data/{landing,archive,history,seed,store}/
└── context/                                ← this encyclopedia + guides
```

### 1.7 Timeline of work (spoken order)

1. **Lessons 1–14** — environment → STG → stages/COPY → Silver → Gold dims/facts → gates → reconcile → one daily DAG.
2. **Evidence pack** — fresh start, five-day backfill, idempotent Clear, past-day rewind.
3. **Report-data session (58 days)** — profile story, Size/Colour, `MEDALLION_REPORT_DB` design; offline gate replay. Superseded as the report source.
4. **History bulk (2023 → ~today)** — clone `MEDALLION_HIST_DB`, generate ~1,424 days × 4 files, set-based Bronze→Gold, G11/PK.
5. **Power BI Report 1** — connect to HIST, fold star, seven relationships, trading measures, QTD page, Running Total page.
6. **Power BI Report 2** — duplicate model into `Report2.pbip`, dynamic ABC `Band Engine` (54 measures), `Item Performance Distribution` (field parameter, Count/%, drill up/down matrix), `Quarterly Distribution` (4-quarter stacked column, Selected Quarter, Last 4 Quarters, Moved Items with conditional colour), Reset bookmarks, hidden `Item Sales Detail` drill-through page.
7. **Still open** — Report 1 Challenge page on canvas, inventory/customer pages, `pDatabase`, optional warehouse report views.

### 1.8 Numbers you should be able to say without opening Snowsight

| Number | Meaning | Caveat |
|---|---|---|
| **40,588,605.49** | HIST Gold Net Sales total recorded for the report to match | Not re-queried in this encyclopedia edit; refresh Snowsight if HIST was rebuilt |
| ~1,424 | Calendar days of history files (2023-01-01 → ~2026-11-25) | Exact end date depends on when `generate_history.py` was last run |
| ~5,696 | History CSV files (4 per day) | |
| ~650–1,200 | Sales lines per day after quarantine | Varies by traffic factors |
| 25 | Stores (`LOCN_ID` 1001–1025) | Opens/closes change who trades |
| 6 | Departments | |
| ~39 | Airflow task instances per successful day | Mapped sensors/ingests inflate the count |
| 2 + 3 | Report pages built | Report 1: 2 (QTD + Running Total); Report 2: 3 (Item Performance Distribution, Quarterly Distribution, hidden Item Sales Detail) |
| 54 | Measures in Report 2 `_Measures.tmdl` | Dynamic ABC banding, Count/% toggle, mix & discount penetration, 4-quarter migration, drill-through |
| 7 | Star relationships the report should use | Plus many auto date-table relationships you ignore |
| 5 | KPI cards on Page 1 | Net Sales, Units, Txns, ABV, Discount % |

### 1.9 How an agent (or you) should update this file

| Change that happened | Update |
|---|---|
| New page or visual in the `.pbip` | §19 pages + §19.7 checklist + §20 |
| New measure in `_Measures.tmdl` | §19.3 buckets |
| HIST rebuilt / Net Sales total changed | §1.8 + §19 header number |
| New gate or SQL pattern | §10 / §8 / §18 |
| Report 2 started | Move rows from “not built” to “built” in §19.6 and §20 |
| Assumption changed | Edit `ASSUMPTIONS.md` — **not** a long restatement here |

---

[← Prev](#1-current-project-situation) · [↑ Top](#master-map--jump-anywhere) · [Next →](#3-dag-flow-structure-how-one-day-runs)

## 2. Big picture — medallion promise

```
Landing CSVs (4/day)
    → Bronze STG_*          (as-landed VARCHAR + lineage; DELETE day + COPY FORCE)
    → Silver TMP_*          (typed; bad rows → C_REJ_TABLE; identity STG = TMP + rej)
    → Gold DIM_* / FCT_*    (SCD2/SCD1, MERGE, soft-close, price periods)
    → Gold AGG + VW         (day rollup; G9 = FCT)
    → AUDIT recon/control   (G11 five checks; watermarks; batch log)
```

| Layer | Schema | Promise | If you skipped the layer |
|---|---|---|---|
| Bronze | BRONZE | Byte-for-byte land + lineage; no business rules | Gold would parse raw files ad hoc; no replayable source of truth |
| Silver | SILVER | Typed, deduped, gated; quarantine not silent drop | Dirty keys / negative qty / outliers pollute dimensions and facts |
| Gold TGT | GOLD | Star schema; history; FKs resolve | Reporting on unstable raw; no SCD; no soft-close stock |
| Aggregate | GOLD | Mart that ties to FCT | Consumers re-aggregate FCT every query; drift undetected without G9 |
| Audit | AUDIT | Rejects, recon, control | No proof, no rewind watermark, no attempt history |

---

[← Prev](#2-big-picture-medallion-promise) · [↑ Top](#master-map--jump-anywhere) · [Next →](#4-dag-python-file-line-by-line-function-by-function)

## 3. DAG flow structure (how one day runs)

The step-by-step trees, the “what if this task were missing” notes, and the SQL for each step are in **[A. Sequential run book](#a-sequential-run-book--every-step-in-order)** and the one-line strip under the master map. This section keeps only the Airflow task-id index, which the run book does not list as a flat set.

Shape in one line: `setup_platform` → control rows → `generate_landing_day` → `wait_for_files` ×4 → bronze (PUT, G2, COPY, G1, archive) → silver (sales, then customer ‖ inventory, then hierarchies, identity) → gold dims (rewind, calendar, item chain ‖ location chain, customer) → gold facts (G7 fork into sales, inventory, price) → reconcile (agg, G9/G11, PK) → `load_c_load_dates`.

### 3.7 Fully qualified task ids (Airflow)

Root: `setup_platform`, `load_c_batch_scripts`, `load_c_param`, `generate_landing_day`, `wait_for_files`, `load_c_load_dates`

Bronze: `bronze.ingest_one` (map_index 0–3), `bronze.assert_stage_g1`, `bronze.archive_landing`

Silver: `silver.load_tmp_sales_line`, `silver.load_tmp_customer`, `silver.load_tmp_item_loc_snapshot`, `silver.g06b_alert`, `silver.load_tmp_item_hier`, `silver.load_tmp_locn_hier`, `silver.assert_sales_identity`

Gold dims: `gold_dims.rewind_gold_for_reload`, `gold_dims.put_seed_dim_day`, `gold_dims.load_dim_day`, `gold_dims.load_dim_department` … `load_dim_item`, `load_dim_division` … `load_dim_locn`, `gold_dims.load_dim_customer`

Gold facts: `gold_facts.g07_keys_resolve`, `gold_facts.g07_alert`, `gold_facts.load_fct_sales`, `gold_facts.g08_inventory_count`, `gold_facts.load_fct_inventory`, `gold_facts.load_fct_price`, `gold_facts.g10_price_overlap`

Reconcile: `reconcile.load_agg_daily_item_locn_sales`, `reconcile.load_recon_daily_checks`, `reconcile.assert_reconciliation`, `reconcile.assert_primary_keys`

Evidence counted ~39 task instances per successful day.

---

[← Prev](#3-dag-flow-structure-how-one-day-runs) · [↑ Top](#master-map--jump-anywhere) · [Next →](#5-configpy-shared-constants)

## 4. DAG Python file — line-by-line / function-by-function

File: `dags/retail_medallion_daily.py`

### 4.1 Module docstring

States: one logical date per run; many dates via backfill; every attempt → `C_BATCH_LOG`; past `ds` older than Gold high-water → rewind first. Points readers at this encyclopedia.

### 4.2 Imports

| Import | Why |
|---|---|
| `SQLExecuteQueryOperator` | Run templated SQL files as tasks |
| `FileSensor` | G1 arrival wait on landing files |
| `TaskGroup`, `Variable`, `chain`, `dag`, `get_current_context`, `task` | Airflow 3 Task SDK |
| `AirflowFailException` | Fail gates with a clear message |
| `runner`, `config` | Shared engine + constants |

**What if operators were raw SnowflakeHook in every task?** Duplication, harder templating, weaker UI SQL visibility.

### 4.3 Path lists (parse-time constants)

```python
SILVER_SALES = "load/silver/tmp_sales_line.sql"
SILVER_AFTER_SALES = ["load/silver/tmp_customer.sql", "load/silver/tmp_item_loc_snapshot.sql"]
SILVER_HIERARCHIES = ["load/silver/tmp_item_hier.sql", "load/silver/tmp_locn_hier.sql"]
ITEM_DIMS = [department → category → subcategory → item]
LOCN_DIMS = [division → region → city → locn]
```

These lists **are** the DAG structure for SQL-heavy stages. Changing order here changes load order. Tests assert `C_BATCH_SCRIPTS` still matches.

### 4.4 `sql_task(path) -> SQLExecuteQueryOperator`

| Behavior | Detail |
|---|---|
| `task_id` | `load_<stem>` if path starts with `load/`, else stem (`g07_keys_resolve`, `put_seed_dim_day`) |
| `conn_id` | `snowflake_medallion` |
| `sql` | Relative path under `template_searchpath` |
| `split_statements` | `True` — multi-statement files (DELETE+COPY, SCD2 UPDATE+INSERT) run as one task |

**What if** `split_statements=False`**?** Only first statement runs → half-applied SCD2 (close without insert) or DELETE without COPY.

### 4.5 `@dag(...)` decorator settings

| Setting | Value | Why / what if wrong |
|---|---|---|
| `dag_id` | `retail_medallion_daily` | Stable id for backfill CLI |
| `start_date` | 2026-11-01 | Logical floor for schedule |
| `schedule` | `@daily` | Required for Airflow 3 `backfill create` |
| `catchup` | `False` | Avoid auto-filling every day since start; history is intentional Backfill |
| `is_paused_upon_creation` | `True` | Don’t surprise-run on deploy |
| `max_active_runs` | `1` | **Critical.** Parallel days race SCD2 close/open and soft-close |
| `template_searchpath` | `include/sql` | Resolves `sql="load/..."` |
| `retries` / `retry_delay` | 1 / 1 min | Transient blips only |
| callbacks | `log_success/failure/retry` | Attempt audit |
| `params` | `g8_max_drift`, `orphan_max_pct` | Overridable; stamped into `C_PARAM` |
| `tags` | medallion, daily | UI filter |

### 4.6 `setup_platform(ds) -> int`

```python
files = runner.ddl_files()
runner.run_sql_files(files, ds=ds)
return len(files)
```

Creates schemas, formats, stage, every table/sequence/view with `IF NOT EXISTS` in **one Snowflake session**.

**What if missing?** First load fails with “object does not exist.”  
**What if it used** `CREATE OR REPLACE` **on Bronze tables?** Wipes multi-day STG history every morning (bug that was fixed).

### 4.7 `generate_landing_day(ds) -> list[dict]`

Calls `runner.generate_day(ds)` → `generate_complex.generate_pipeline_days([ds])`. Writes four CSVs; appends defect log lines.

**What if missing?** Sensors time out; no data. In production this task would be replaced by an external producer; here generation is in-DAG for a self-contained demo.

### 4.8 `wait_for_files` (mapped FileSensor)

```python
FileSensor.partial(
    task_id="wait_for_files",
    fs_conn_id=LANDING_FS_CONN_ID,
    poke_interval=SENSOR_POKE_SECONDS,   # 20
    timeout=SENSOR_TIMEOUT_SECONDS,      # 600
    mode="reschedule",
).expand(filepath=[f"{source}_{{{{ ds_nodash }}}}.csv" for source in SOURCES])
```

**G1 arrival.** `reschedule` frees the worker between pokes.  
**What if timeout were hours?** Fine for prod; here short so learners see timeouts.  
**What if** `mode="poke"`**?** Holds a worker slot the whole wait.

### 4.9 Bronze tasks

#### `ingest_one(source) -> int`

1. `run_sql_file("stage/put_file.sql", params={source, overwrite: TRUE})`
2. `rows = g2_check(source, ds)` — FAIL on bad contract
3. `run_sql_file(f"load/bronze/stg_{source}.sql")` — DELETE day + COPY FORCE
4. Return `rows` → becomes `ROWS_AFFECTED` in `C_BATCH_LOG`

**What if PUT** `OVERWRITE=FALSE`**?** Stale `.csv.gz` on stage after a corrected landing file → wrong data with FORCE reload.  
**What if G2 skipped?** Column drift might ABORT COPY or land misaligned VARCHAR fields.  
**What if DELETE skipped?** Duplicate STG rows for the day.  
**What if** `FORCE=FALSE`**?** Rerun after DELETE often loads **0 rows** (Snowflake load history).

#### `assert_stage_g1(ds)`

`list_stage` must return 4 non-empty files.  
**What if missing?** Silent partial bronze.

#### `archive_landing(ds, ds_nodash)`

Moves each landing CSV into `archive_path/<ds>/` via `Path.replace`.  
**What if it ran before successful COPY?** You could archive the only local copy while COPY failed (order prevents this: archive after assert).

### 4.10 Silver Python tasks

#### `assert_sales_identity(ds)`

Fetches `(stg, tmp, quar)` from `checks/silver_identity_sales.sql`. Requires `stg == tmp + quar`.  
**What if missing?** Silent row loss between Bronze and Silver goes unnoticed until G11 (or never, if G11 also wrong).

#### `g06b_alert(ds)`

Fetches reserved > on hand; prints; returns count. Never raises.  
**What if it quarantined instead?** Valid-but-weird stock rows would disappear from inventory facts; design chose ALERT.

### 4.11 Gold dims Python

#### `rewind_gold_for_reload(ds, run_id)`

`high_water = runner.rewind_gold_if_past_day(ds, run_id)`; prints RELOAD vs No rewind.  
**What if missing on a past-day backfill?** Corrupts SCD2/inventory/price current rows. This is the most expensive omission in the whole DAG.

### 4.12 Gold facts Python

#### `g07_alert(ds)`

Summarizes G7 rejects; alert only.

#### `g08_inventory_count(ds)`

Fetches today/prior/prior_dt; skips if no prior; else fails if `|today-prior|/prior > G8_MAX_DRIFT`.  
**What if missing?** Truncated inventory files load quietly.

#### `g10_price_overlap(ds)`

Any overlapping period row → fail.  
**What if missing?** As-of price queries become ambiguous.

### 4.13 Reconcile Python

#### `assert_reconciliation(ds)`

1. G9 SQL must return **no rows** (AGG ≈ FCT).
2. Exactly 5 G11 check rows, all `PASS`.

#### `assert_primary_keys(ds)`

Every `gates/pk_*.sql` must return empty. Covers CURRENT_DUP / SCD2 OVERLAP / fact business keys.

### 4.14 Closing `chain(...)`

Wires the top-level order. The factory call `retail_medallion_daily()` registers the DAG at parse time.

---

[← Prev](#4-dag-python-file-line-by-line-function-by-function) · [↑ Top](#master-map--jump-anywhere) · [Next →](#6-runnerpy-every-helper)

## 5. config.py — shared constants

File: `include/medallion/config.py`

| Name | Value / meaning | What if wrong |
|---|---|---|
| `SNOWFLAKE_CONN_ID` | `snowflake_medallion` | Tasks can’t connect |
| `LANDING_FS_CONN_ID` | `fs_landing` | Sensors look in wrong place |
| `SMTP_CONN_ID` | `smtp_default` | **Unused** by this DAG (leftover for optional alerts) |
| `CONFIG_VARIABLE` | `medallion_config` | Templates can’t resolve DB/schemas/paths |
| `SQL_DIR` | `include/sql` relative to package | Operators/runner can’t find files |
| `SOURCES` | sales, inventory, item_master, store_master | Defines mapped task count and filenames |
| `SENSOR_POKE_SECONDS` | 20 | Too high → slow feedback |
| `SENSOR_TIMEOUT_SECONDS` | 600 | Too low → false G1 failures while generating |
| `G8_MAX_DRIFT` | 0.20 | Too tight → flaky fails; too loose → swallows bad files |
| `ORPHAN_MAX_PCT` | 0.01 | G11 ORPHANS threshold |
| `SOURCE_CONTRACTS` | columns + has_header per source | G2 false positives/negatives |

**Design rule:** only ids and thresholds live here. Credentials → Connections. Database/schema/path/outlier numbers → Variable JSON. Table names → SQL files.

---

[← Prev](#5-configpy-shared-constants) · [↑ Top](#master-map--jump-anywhere) · [Next →](#7-generate_complexpy-source-factory)

## 6. runner.py — every helper

File: `include/medallion/runner.py`

### 6.1 `_cfg()` / `_hook()`

Lazy imports of Airflow Variable and SnowflakeHook so evidence scripts/tests can import carefully.  
**What if secrets were read from env in SQL strings?** Leak risk and env drift.

### 6.2 `render_sql(rel, *, ds, run_id, params, cfg)`

Reads SQL; substitutes:

1. `medallion_config` database, warehouse, landing/seed paths, each schema, each outlier rule
2. `{{ ds }}`, `{{ ds_nodash }}`, `{{ run_id }}`
3. `{{ params.X }}` and `{{ params.get('overwrite', 'FALSE') }}`

Mirrors Airflow Jinja so Python tasks and operators hit the same SQL.

**What if a new Variable key is used in SQL but not substituted here?** Python-path runs leave literal `{{ var.json... }}` and Snowflake errors; operator path might still work via Airflow Jinja — **divergence**. Keep render_sql in sync.

### 6.3 `_split_statements` / `run_sql_files` / `run_sql_file`

Split on `;\n`, skip comment-only chunks, execute in **one** connection, commit.

**Why one session?** TEMP tables (`TMP_INV_D`, `TMP_PRICE_D`) and multi-statement SCD2 must see prior statements.  
**What if each statement opened a new session?** TEMP tables vanish; inventory/price loads break.

### 6.4 `fetch(rel, *, ds, first=False)`

Render + `get_first` / `get_records`. Gate files return rows only on “bad” conditions (G9/G10/PK) or always return metrics (G8).

### 6.5 `ddl_files()`

Order: `00_schemas` → `01_file_formats` → `02_stages` → ddl bronze/silver/gold/audit with sequences before dependent tables and views last.

### 6.6 `generate_day(ds)`

Adds `scripts/` to `sys.path`; calls `generate_pipeline_days([date], landing_dir=cfg['landing_path'])`.

### 6.7 `g2_check(source, ds) -> int`

Opens local CSV; validates existence, non-empty, column counts, ≥1 data row; returns data-row count.

### 6.8 `rewind_gold_if_past_day(ds, run_id) -> str | None`

```python
(high_water,) = fetch("checks/gold_high_water.sql", ..., first=True)
if high_water and ds < high_water:
    run_sql_file("load/gold/rewind_from_ds.sql", ...)
    return high_water
return None
```

### 6.9 `_rows_affected` / `log_task` / success|failure|retry

Builds parameters for `load/audit/c_batch_log.sql` (pyformat binds).  
**Critical lesson:** never put `%(name)s` inside SQL **comments** — binder still scans and raises `KeyError: 'name'` (seen in Phase-1 evidence; fixed).

Swallows all exceptions so logging cannot fail the DAG.

### 6.10 `list_stage(ds)`

Runs LIST SQL, then `RESULT_SCAN(LAST_QUERY_ID())` for name/size pairs.

---

[← Prev](#6-runnerpy-every-helper) · [↑ Top](#master-map--jump-anywhere) · [Next →](#8-sql-pattern-encyclopedia)

## 7. generate_complex.py — source factory

File: `scripts/generate_complex.py`

### 7.1 Constants

| Constant | Role |
|---|---|
| `STOCK_ANCHOR` | 2026-11-10 — replay inventory from here for any single day |
| `SCD2_FROM` / `SCD1_FROM` | 13 Nov city move; 14 Nov item desc rev |
| `ORPHAN_ITEM_ID` | `199999` |
| `SCD2_LOCN_ID` | `1008` |
| `TXNS_PATTERN` | 12,14,16,18,20 txns by store index → ~400 txns / ~800 lines/day |
| `STOCKED_PER_STORE` | 60 items |
| `TAX_RATE` | 0.08 |

### 7.2 Core builders

| Function                                                | Does                                             | What if missing / wrong                                  |
| ------------------------------------------------------- | ------------------------------------------------ | -------------------------------------------------------- |
| `build_items`                                           | ~100 SKUs + premium `100101`                     | Unstable item set                                        |
| `build_stores`                                          | 25 stores from `CITIES`                          |                                                          |
| `customer`                                              | Synthetic member fields on sales                 |                                                          |
| `stocked_item_ids` / `build_stocked_by_store`           | Which items each store sells                     | Sales for unstocked items break the “sales ⊆ stock” rule |
| `txns_for_store`                                        | Pattern by store index                           |                                                          |
| `prices_for_day`                                        | Shelf + promo                                    | G12 ref price / FCT_PRICE empty of meaning               |
| `build_sales`                                           | POS lines only for stocked items                 | Orphans accidentally everywhere                          |
| `init_stock` / `evolve_stock` / `stable_mix`            | Inventory simulation                             |                                                          |
| `stock_as_of`                                           | Replay anchor→D so one-day gen matches multi-day | Non-deterministic inventory across generate modes        |
| `build_inventory`                                       | 8-col positional rows                            | G2/inventory COPY break                                  |
| `item_master_for_day`                                   | SCD1 description from SCD1_FROM                  |                                                          |
| `store_master_for_day`                                  | SCD2 city for 1008 from SCD2_FROM                |                                                          |
| `defect_bucket`                                         | `toordinal() % 5`                                | (Docstring once said `% 6` — **code is** `% 5`)          |
| `plant_defects` / `add_pipeline_outliers_and_anomalies` | Exclusive daily defect class                     | Evidence story collapses                                 |
| `set_sales_line` / `first_row_at`                       | Mutate a chosen line safely                      |                                                          |
| `unexpected_unstocked_count`                            | Guardrail before write                           | Silent rule break                                        |
| `write_csv`                                             | Landing files                                    |                                                          |
| `generate_pipeline_days`                                | **Main API** used by DAG                         |                                                          |
| `append_defect_log`                                     | Append to `data/store/defect_log.txt`            |                                                          |

### 7.3 Defect buckets (exclusive)

| `% 5` | Class | Gate |
|---|---|---|
| 0 | Anomalies + intentional valid premium outlier | G12 rejects anomalies; premium stays |
| 1 | Null ITEM_ID ×2 | G3 |
| 2 | Negative qty | G6 |
| 3 | Orphan 199999 | G7 |
| 4 | Duplicate txn+line | G4 |

Nov 10–14 map to buckets 0–4 in order.

---

[← Prev](#7-generate_complexpy-source-factory) · [↑ Top](#master-map--jump-anywhere) · [Next →](#9-stage-by-stage-deep-dive-tasks-sql-what-if)

## 8. SQL pattern encyclopedia

### 8.1 DDL: `IF NOT EXISTS` vs `OR REPLACE`

| Object | Pattern | Why |
|---|---|---|
| Tables | `CREATE TABLE IF NOT EXISTS` | Preserve history across runs |
| File formats | `CREATE OR REPLACE FILE FORMAT` | Formats hold no rows; replace applies edits |
| Stage | `CREATE STAGE IF NOT EXISTS` | **OR REPLACE deletes staged files** |
| TEMP | `CREATE OR REPLACE TEMPORARY TABLE` | Session scratch for inventory/price |

### 8.2 PUT / OVERWRITE / AUTO_COMPRESS

```sql
PUT 'file://…/sales_YYYYMMDD.csv' @…/MY_INT_STAGE/{{ ds }}/
  AUTO_COMPRESS = TRUE
  OVERWRITE = TRUE;   -- DAG always passes TRUE for ingest
```

| OVERWRITE | Effect |
|---|---|
| TRUE | Replace stage object with current landing bytes |
| FALSE | Keep existing gzip → stale reload risk |

`AUTO_COMPRESS` → COPY must use `FILES=('….csv.gz')`.

Seed PUT uses `OVERWRITE=TRUE` and `SOURCE_COMPRESSION=NONE` into `@…/seed/`.

### 8.3 Bronze: DELETE day + COPY FORCE

```sql
DELETE FROM STG_* WHERE _INGEST_DT = '{{ ds }}';
COPY INTO … FORCE = TRUE ON_ERROR = ABORT_STATEMENT
  FILES = ('source_YYYYMMDD.csv.gz') …;
```

| Piece | If omitted |
|---|---|
| DELETE | Duplicates on FORCE reload |
| FORCE=TRUE | Rerun loads 0 rows after DELETE |
| ON_ERROR=ABORT | Partial bad loads possible with other modes |
| Injected `_INGEST_DT` / `_BATCH_ID` | Can’t trust file for partition/batch lineage |

Inventory uses **positional** `$1…$8` + `FF_CSV_POSITIONAL`. Others use header format.

### 8.4 Silver: DELETE day + quarantine + INSERT survivors

Order of gates matters; each later gate `NOT EXISTS` already-quarantined `_SOURCE_ROW_NUM` so one physical row gets one primary reason.

### 8.5 `INSERT OVERWRITE INTO` (hierarchies)

`tmp_item_hier` / `tmp_locn_hier` replace the **entire TMP table** with today’s SELECT. Gold filters `_INGEST_DT = ds`, so multi-day TMP history is unnecessary.

| Alternative | Trade-off |
|---|---|
| DELETE day + INSERT | Keep other days in TMP (usually unused) |
| Append without clear | Duplicate natural keys → SCD2 chaos |

### 8.6 MERGE

Used for `TMP_CUSTOMER`, `DIM_CUSTOMER`, `FCT_SALES`, `C_BATCH_SCRIPTS`, `C_LOAD_DATES`.

```sql
MERGE INTO t USING (src) s ON <key>
WHEN MATCHED THEN UPDATE …
WHEN NOT MATCHED THEN INSERT …;
```

| Missing clause | Effect |
|---|---|
| No WHEN MATCHED | Stale values on rerun |
| No WHEN NOT MATCHED | New keys never appear |
| Weak ON key | Wrong updates / fan-out |

### 8.7 SCD2 close-and-insert

1. UPDATE current row when HASH(attrs) differs → `END = ds-1`, `CURRENT_FLG=FALSE`
2. INSERT when no current row remains → `START = ds`, `END = 9999-12-31`, `CURRENT_FLG=TRUE`

**If close skipped:** multiple CURRENT rows → ambiguous joins → PK/G7 nightmares.  
**If HASH misses parent key:** city move on store 1008 would not version.

### 8.8 SCD1

`DIM_CUSTOMER` MERGE; `DIM_ITEM.ITEM_DESC` in-place UPDATE after SCD2 (`EQUAL_NULL`).

### 8.9 Soft-close inventory / price periods

Never DELETE business history for inventory. Same-day UPDATE for rerun safety; close older/changed/disappeared; INSERT where no current open row.

Price: same idea on `EFFECTIVE_START_DT`. Close with `END = ds-1` so G10 sees no overlap.

### 8.10 Aggregate DELETE+INSERT

Day partition rebuild; G9 asserts equality to FCT.

### 8.11 `C_LOAD_DATES` GREATEST vs rewind

End-of-run MERGE only moves watermarks forward (`GREATEST`). Only `rewind_from_ds.sql` moves Gold back.

---

[← Prev](#8-sql-pattern-encyclopedia) · [↑ Top](#master-map--jump-anywhere) · [Next →](#10-gate-catalog)

## 9. Stage-by-stage deep dive (tasks + SQL + what-if)

### 9.1 Control start

#### `setup_platform`

Runs `ddl_files()` list. See §6.5.

#### `load_c_batch_scripts` → `load/audit/c_batch_scripts.sql`

MERGE of ~39 registry rows (task id, layer, script, target, gate, ON_FAIL).  
**What if out of sync with DAG?** `tests/run_all.py` fails `batch_scripts_registry_matches_dag`.

#### `load_c_param` → `load/audit/c_param.sql`

DELETE+INSERT KV for this `run_id` (paths, outlier rules, G8, orphan %, run type, try number).

### 9.2 Source

`generate_landing_day` + `wait_for_files` — §4.7–4.8, §7.

### 9.3 Bronze SQL files

| File | Notes |
|---|---|
| `stage/put_file.sql` | PUT one source for `ds` |
| `load/bronze/stg_sales.sql` | Header COPY; 16 cols + lineage |
| `load/bronze/stg_inventory.sql` | Positional COPY; 8 cols |
| `load/bronze/stg_item_master.sql` | Header master snapshot |
| `load/bronze/stg_store_master.sql` | Header store snapshot |
| `checks/list_stage.sql` | LIST stage folder for G1 |

STG DDL keeps business columns as **VARCHAR** on purpose (as-landed).

### 9.4 Silver SQL files

#### `load/silver/tmp_sales_line.sql`

Clear day’s rejects + TMP → G3 → G4 → G5 → G6 → G12 → INSERT survivors with `TRY_TO_*`.

#### `load/silver/tmp_customer.sql`

MERGE members from surviving sales joined to STG for name/email attributes.

#### `load/silver/tmp_item_loc_snapshot.sql`

G3 + G12 on_hand; compute AVAILABLE; G6b not rejected here.

#### `load/silver/tmp_item_hier.sql` / `tmp_locn_hier.sql`

`INSERT OVERWRITE` denormalized hierarchy for SCD2.

#### `gates/g06b_reserved_vs_on_hand.sql`

Alert SELECT.

#### `checks/silver_identity_sales.sql`

`(stg_cnt, tmp_cnt, quar_cnt)` for assert.

### 9.5 Gold dimension SQL

| File | Pattern |
|---|---|
| `stage/put_seed_dim_day.sql` | PUT seed |
| `load/gold/dim_day.sql` | DELETE all + COPY FORCE seed (SCD0) |
| `dim_department` … `dim_item` | SCD2 (+ ITEM_DESC SCD1 on item) |
| `dim_division` … `dim_locn` | SCD2 (locn hashes CITY_KY for D5) |
| `dim_customer.sql` | SCD1 MERGE |
| `load/gold/rewind_from_ds.sql` | Past-day Gold reset |

### 9.6 Gold facts + reconcile SQL

| File | Pattern |
|---|---|
| `gates/g07_keys_resolve.sql` | Quarantine orphans to C_REJ_TABLE |
| `checks/g07_orphan_summary.sql` | Alert counts |
| `load/gold/fct_sales.sql` | MERGE on (TRANSACTION_ID, LINE_NUM) |
| `gates/g08_inventory_count.sql` | today/prior counts for Python |
| `load/gold/fct_inventory.sql` | Soft-close via TEMP TMP_INV_D |
| `load/gold/fct_price.sql` | Periods via TEMP TMP_PRICE_D |
| `gates/g10_price_overlap.sql` | Overlap self-join |
| `load/gold/agg_daily_item_locn_sales.sql` | DELETE+INSERT day |
| `load/audit/recon_daily_checks.sql` | Write 5 G11 rows |
| `gates/g09_agg_equals_fct.sql` | Any row = fail |
| `checks/recon_daily_checks.sql` | Read statuses for assert |
| `gates/pk_*.sql` | Duplicate key detectors |

**G7 vs INNER JOIN (critical):** `fct_sales` INNER JOINs current dims, so orphans never load even without G7 — but then they also never hit `C_REJ_TABLE`, so `STG ≠ FCT + rejects` and G11 breaks with **silent loss**. G7 makes the drop auditable.

### 9.7 Control end

`load/audit/c_load_dates.sql` — MERGE watermarks forward only.

`load/audit/c_batch_log.sql` — callback INSERT (pyformat).

---

[← Prev](#9-stage-by-stage-deep-dive-tasks-sql-what-if) · [↑ Top](#master-map--jump-anywhere) · [Next →](#11-control-audit-tables)

## 10. Gate catalog

| Gate | Where | ON_FAIL | Purpose | If removed |
|---|---|---|---|---|
| G1 | Sensor + stage list + non-empty | FAIL | Arrival | Missing/empty files proceed or hang oddly |
| G2 | Python before COPY | FAIL | Column contract | Misaligned CSV / hard-to-debug COPY errors |
| G3 | Silver | REJECT | Required keys | Null keys into TMP/Gold |
| G4 | Silver sales | REJECT | Dedup txn+line (keep latest) | Double facts / PK / amount |
| G5 | Silver sales | REJECT | Sale date window | Future/ancient dates |
| G6 | Silver sales | REJECT | Qty & net math | Negative/broken amounts |
| G6b | After inv TMP | ALERT | Reserved ≤ on hand | No visibility into soft stock issues |
| G7 | Before FCT_SALES | REJECT+ALERT | Resolve dims; account orphans | Silent INNER JOIN drop; G11 fails |
| G8 | Before inv fact | FAIL | ±20% count vs prior day | Truncated inventory swallowed |
| G9 | Reconcile | FAIL | AGG = FCT | Mart drift |
| G10 | After price | FAIL | No period overlaps | Ambiguous price-as-of |
| G11 | Reconcile (5) | FAIL | Source = Gold + rejects; orphans%; freshness; dups | No daily warehouse proof |
| G12 | Silver | REJECT | Configurable outliers | Fat-finger extremes in Gold |
| Identity | End Silver | FAIL | STG = TMP + rej | Silent Silver loss |
| PK | End | FAIL | Uniqueness / SCD overlap | Corrupt star schema |

**Philosophy:** row dirt → quarantine + continue; structural/total integrity → fail the run.

### G11 five checks (written by `recon_daily_checks.sql`)

1. **ROW_COUNT** — `STG.N = FCT.N + REJ.N`
2. **AMOUNT** — `STG.net = FCT.net + REJ.net`
3. **ORPHANS** — G7 count ≤ `orphan_max_pct * STG.N`
4. **FRESHNESS** — max sale/snapshot dates on facts = `ds`
5. **DUPLICATES** — no repeated business keys on the three facts

---

[← Prev](#10-gate-catalog) · [↑ Top](#master-map--jump-anywhere) · [Next →](#12-reload-rewind)

## 11. Control / audit tables

| Table | Writer | Purpose |
|---|---|---|
| `C_BATCH_SCRIPTS` | start MERGE | In-data run book |
| `C_PARAM` | start + rewind | Knobs + `GOLD_REWOUND_FROM` |
| `C_BATCH_LOG` | callbacks | Attempt telemetry |
| `C_REJ_TABLE` | Silver + G7 | Quarantine VARIANT rows |
| `C_LOAD_DATES` | end + rewind | Per-target high-water |
| `RECON_DAILY_CHECKS` | reconcile | Persisted G11 |

G1/G2 failures never create reject rows — reason lives in `C_BATCH_LOG.FAILURE_REASON`.

---

[← Prev](#11-control-audit-tables) · [↑ Top](#master-map--jump-anywhere) · [Next →](#13-evidence-timeline-what-happened-after-what)

## 12. Reload / rewind

### Why

Loading day X closes prior current with `END = X−1` and opens `START = X`. Re-applying old D on top of newer Gold corrupts “current” history.

### Trigger

`ds < MAX(C_LOAD_DATES.LAST_LOAD_DT WHERE LAYER='GOLD')`.

### `rewind_from_ds.sql`

1. `C_PARAM.GOLD_REWOUND_FROM`
2. Delete AGG/FCT_SALES `DAY_KY ≥ D`
3. Delete inventory/price/SCD2 versions from D forward; reopen closed-at-boundary rows
4. Gold `LAST_LOAD_DT = D−1`

Not rewound: `DIM_DAY`, `DIM_CUSTOMER`. Idempotent if run twice.

### Operator path

Backfill D→needed end with reprocess; first past day rewinds; later days replay; Clear newer scheduled days still outstanding.

### Latest-day Clear

No rewind — DELETE/MERGE/soft-close day patterns are enough (idempotency proof).

---

[← Prev](#12-reload-rewind) · [↑ Top](#master-map--jump-anywhere) · [Next →](#14-tests-docker-evidence-tools)

## 13. Evidence timeline (what happened after what)

1. **Fresh start** — Drop schemas; tests 15/15; only `retail_medallion_daily` in graph.
2. **Backfill 10–14 Nov** — Five green runs; each defect caught; `ROW_DIFF=0`; G11 5/5; SCD2 1008; SCD1 100011; Gold HW **14 Nov**. Early `C_BATCH_LOG` incomplete (binder comment bug; fixed).
3. **Daily 20 Nov** — Clear scheduled → green; 810 = 807 + 3; HW **20 Nov**; batch log healthy.
4. **Idempotent rerun** — Clear 20 Nov again; before/after identical; try 1 and 2 in log.
5. **Reload 12 Nov** — Backfill 12–14; rewind on 12; `GOLD_REWOUND_FROM`; catch-up Clear 20 Nov; recon still PASS.

Screenshots: `evidence/screenshots/`. Narrative: `evidence/EVIDENCE.md`.

---

[← Prev](#13-evidence-timeline-what-happened-after-what) · [↑ Top](#master-map--jump-anywhere) · [Next →](#15-complete-sql-file-index)

## 14. Tests, docker, evidence tools

### 14.1 `tests/run_all.py` (15 checks)

| Test | Guards |
|---|---|
| `dag_imports_without_errors` | Parse/import |
| `dag_has_no_cycles` | Graph sanity |
| `every_task_has_retries` | retries==1 |
| `sensor_and_mapped_ingest` | FileSensor + mapped ingest present |
| `backfill_settings` | schedule / max_active_runs / catchup |
| `referenced_sql_files_exist` | DAG SQL paths on disk |
| `every_sql_file_is_used` | No orphan SQL (ddl/setup/pk allowed) |
| `one_load_file_per_table` | DDL has matching load (with exceptions) |
| `batch_scripts_registry_matches_dag` | C_BATCH_SCRIPTS ↔ tasks |
| `no_hardcoding_in_submission_dags` | No secrets/paths/table literals |
| `no_jinja_in_sql_comments` | Avoid binder/comment footguns |
| `generator_is_deterministic_per_date` | Same bytes twice |
| `five_consecutive_days_cover_every_defect` | Buckets 0–4 |
| `planted_defects_land_on_their_day` | Defect content checks |
| `files_meet_g2_contracts` | Column counts |

### 14.2 Docker

`docker-compose.yaml` — Airflow 3.3.2; mounts `./dags`, `./include`, `./data`, `./evidence`, `./tests`, `./secrets`, `./plugins` (empty mount ok). UI :8080.

### 14.3 Evidence tools

- `evidence/snowsight/00–07` — copy-paste checks (set FROM_DT/TO_DT).  
- `evidence/run_queries.py` — older markdown reporter into `query-results/`.  
- `checks/idem_day_fingerprint.sql` — one-row before/after fingerprint for reruns.

### 14.4 Connections / Variable (runtime)

| Item | Holds |
|---|---|
| Conn `snowflake_medallion` | Account/user/key/role |
| Conn `fs_landing` | Sensor base path |
| Variable `medallion_config` | database, warehouse, schemas, landing/archive/seed paths, outlier_rules |

---

[← Prev](#14-tests-docker-evidence-tools) · [↑ Top](#master-map--jump-anywhere) · [Next →](#16-failure-modes-design-departures)

## 15. Complete SQL file index

| Path | Lines | Header comment |
|---|---:|---|
| `checks/g07_orphan_summary.sql` | 8 | G7 alert input: orphan sales lines quarantined before FCT_SALES on day D, by reason. |
| `checks/gold_high_water.sql` | 4 | Newest business date Gold holds (NULL on a fresh account). ds < this value means a reload of a past day. |
| `checks/idem_day_fingerprint.sql` | 58 | One-row fingerprint for day D. Counts and nets must match after a second apply. (Ignore STG _BATCH_ID — it may change on a Bronze reload; we do not include it here.) |
| `checks/list_stage.sql` | 3 | Lesson 3: show what is on the stage for the run's business date (name, size, md5, last_modified). Lesson 4 turns this into a check that fails when a file is missing. |
| `checks/recon_daily_checks.sql` | 5 | G11 assert input: the five reconciliation rows of day D. |
| `checks/silver_identity_sales.sql` | 9 | Accounting identity for sales on day D: STG_SALES rows = TMP_SALES_LINE rows + C_REJ_TABLE rows (OBJECT_NM = TMP_SALES_LINE) |
| `ddl/audit/c_batch_log.sql` | 17 | C_BATCH_LOG (control): one row per task attempt, written by the DAG's success/failure callbacks. |
| `ddl/audit/c_batch_scripts.sql` | 14 | C_BATCH_SCRIPTS (control): which scripts run, in which order. Seeded every run by load/audit/c_batch_scripts.sql. |
| `ddl/audit/c_load_dates.sql` | 12 | C_LOAD_DATES (control): last successful business date per target table. LAST_LOAD_DT is the high-water mark; a Gold rewind (reload of a past day) moves it back to D - 1. |
| `ddl/audit/c_param.sql` | 10 | C_PARAM (control): run parameters (business date, batch id, rules) as name/value rows per batch. |
| `ddl/audit/c_rej_table.sql` | 13 | C_REJ_TABLE (control): rejected rows and the rule that rejected them. Never drop a row silently. Written by the Silver gates (G3-G6, G12) and by G7 before FCT_SALES; stored in AUDIT with the other C_  |
| `ddl/audit/recon_daily_checks.sql` | 14 | G11 output: five reconciliation checks per business day. Every STATUS must be PASS. |
| `ddl/bronze/stg_inventory.sql` | 20 | STG_INVENTORY (Bronze): inventory_YYYYMMDD.csv as landed. Daily full snapshot, NO header. Feeds TMP_ITEM_LOC_SNAPSHOT, then FCT_INVENTORY and FCT_PRICE. Badge on the diagram: CSV / _INGEST_DT / full.  |
| `ddl/bronze/stg_item_master.sql` | 27 | STG_ITEM_MASTER (Bronze): item_master_YYYYMMDD.csv as landed. Daily full extract. Flattened item > subcategory > category > department. Feeds TMP_ITEM_HIER, then DIM_DEPARTMENT, DIM_CATEGORY, DIM_SUBC |
| `ddl/bronze/stg_sales.sql` | 27 | STG_SALES (Bronze): sales_YYYYMMDD.csv as landed. Daily delta, one POS line per row. Feeds TMP_SALES_LINE and TMP_CUSTOMER, then FCT_SALES and DIM_CUSTOMER. Badge on the diagram: CSV / _INGEST_DT / de |
| `ddl/bronze/stg_store_master.sql` | 26 | STG_STORE_MASTER (Bronze): store_master_YYYYMMDD.csv as landed. Daily full extract. Flattened location > city > region > division. Feeds TMP_LOCN_HIER, then DIM_DIVISION, DIM_REGION, DIM_CITY, DIM_LOC |
| `ddl/gold/agg_daily_item_locn_sales.sql` | 17 | AGG_DAILY_ITEM_LOCN_SALES: rollup of FCT_SALES by (DAY_KY, ITEM_KY, LOCN_KY). |
| `ddl/gold/dim_category.sql` | 14 |  |
| `ddl/gold/dim_city.sql` | 15 |  |
| `ddl/gold/dim_customer.sql` | 13 |  |
| `ddl/gold/dim_day.sql` | 17 | DIM_DAY (Gold): calendar seed. SCD0. Loaded straight from seed_dim_day.csv (departure 1). |
| `ddl/gold/dim_department.sql` | 13 |  |
| `ddl/gold/dim_division.sql` | 12 |  |
| `ddl/gold/dim_item.sql` | 18 | ITEM_DESC is SCD1 (in-place); other tracked attrs are SCD2 (departure 2). |
| `ddl/gold/dim_locn.sql` | 17 |  |
| `ddl/gold/dim_region.sql` | 13 |  |
| `ddl/gold/dim_subcategory.sql` | 14 |  |
| `ddl/gold/fct_inventory.sql` | 19 | FCT_INVENTORY (Gold): soft-close (departure 3). Surrogate PK; business key (ITEM_KY, LOCN_KY, SNAPSHOT_DT). |
| `ddl/gold/fct_price.sql` | 16 | FCT_PRICE (Gold): price periods. Surrogate PK; business key (ITEM_KY, LOCN_KY, EFFECTIVE_START_DT). |
| `ddl/gold/fct_sales.sql` | 23 | FCT_SALES (Gold): one POS line. Surrogate PK SALES_LINE_KY; business key (TRANSACTION_ID, LINE_NUM). |
| `ddl/gold/sequences.sql` | 15 | Surrogate key sequences for Gold dimensions (one NEXTVAL per new SCD2 version / new SCD1 row). We pick SEQUENCE (not HASH) so keys stay short NUMBER(38,0); inserts are guarded with NOT EXISTS so a re- |
| `ddl/gold/vw_daily_item_locn_sales.sql` | 14 | Live rollup view (same grain as AGG). Reports can use AGG for speed; view always matches FCT. |
| `ddl/silver/tmp_customer.sql` | 12 | TMP_CUSTOMER (Silver): members seen on sales. SCD1 candidate for DIM_CUSTOMER. LAST_SEEN_DT = most recent SALE_DT we loaded for that customer. |
| `ddl/silver/tmp_item_hier.sql` | 20 | TMP_ITEM_HIER (Silver): flattened product hierarchy from item_master (full overwrite each run). |
| `ddl/silver/tmp_item_loc_snapshot.sql` | 17 | TMP_ITEM_LOC_SNAPSHOT (Silver): typed inventory snapshot + AVAILABLE_QTY. Feeds FCT_INVENTORY and FCT_PRICE. Partition / reload by SNAPSHOT_DT (= day D). |
| `ddl/silver/tmp_locn_hier.sql` | 19 | TMP_LOCN_HIER (Silver): flattened location hierarchy from store_master (full overwrite each run). |
| `ddl/silver/tmp_sales_line.sql` | 20 | TMP_SALES_LINE (Silver): typed, cleaned POS lines for day D. Delta by _INGEST_DT. Feeds FCT_SALES. Bad rows go to AUDIT.C_REJ_TABLE (G3–G6, G12), not here. |
| `gates/g06b_reserved_vs_on_hand.sql` | 13 | Gate G6b (alert only): RESERVED_QTY > ON_HAND_QTY on today's cleaned snapshot. The DAG task prints these rows; it does not fail the run and does not quarantine. |
| `gates/g07_keys_resolve.sql` | 28 | Gate G7: sales lines whose ITEM_ID / LOCN_ID do not resolve to a *current* dim key. Quarantine only (alert is a DAG task). Idempotent clear of prior G7 rows for day D. |
| `gates/g08_inventory_count.sql` | 24 | Gate G8 helper: return today's TMP inventory count and the prior loaded day's STG count. The DAG Python task fails when /today - prior/ / prior > 0.20 (skip if no prior day). |
| `gates/g09_agg_equals_fct.sql` | 36 | Gate G9: AGG totals for day D must equal FCT_SALES totals (any row = fail). |
| `gates/g10_price_overlap.sql` | 21 | Gate G10: overlapping FCT_PRICE periods for the same (ITEM_KY, LOCN_KY) → fail. Any row returned = failure (DAG Python task asserts empty). |
| `gates/pk_dim_category.sql` | 13 |  |
| `gates/pk_dim_city.sql` | 13 |  |
| `gates/pk_dim_customer.sql` | 4 |  |
| `gates/pk_dim_day.sql` | 4 |  |
| `gates/pk_dim_department.sql` | 14 | SCD2: one current row per natural key; no overlapping effective ranges. |
| `gates/pk_dim_division.sql` | 13 |  |
| `gates/pk_dim_item.sql` | 13 |  |
| `gates/pk_dim_locn.sql` | 13 |  |
| `gates/pk_dim_region.sql` | 13 |  |
| `gates/pk_dim_subcategory.sql` | 13 |  |
| `gates/pk_fct_inventory.sql` | 11 | PK checker: one CURRENT_FLG row per (ITEM_KY, LOCN_KY); version key unique. |
| `gates/pk_fct_price.sql` | 12 | PK checker: one CURRENT_FLG row per (ITEM_KY, LOCN_KY); period start unique. Overlaps are gate G10 (separate). |
| `gates/pk_fct_sales.sql` | 5 | PK checker: FCT_SALES business key (TRANSACTION_ID, LINE_NUM) must be unique. |
| `load/audit/c_batch_log.sql` | 12 | C_BATCH_LOG: one row per task attempt. Values are bound by runner.log_task (pyformat placeholders). Do not put pyformat tokens in comments: the Snowflake binder scans the whole statement. |
| `load/audit/c_batch_scripts.sql` | 52 | C_BATCH_SCRIPTS: the run order of retail_medallion_daily. tests/run_all.py fails if a DAG task is missing here. ON_FAIL: FAIL = task fails the run, REJECT = bad rows to C_REJ_TABLE and the run continu |
| `load/audit/c_load_dates.sql` | 19 | C_LOAD_DATES: runs last, only when every gate passed. One row per target named in C_BATCH_SCRIPTS. LAST_LOAD_DT never moves backwards here; only load/gold/rewind_from_ds.sql moves Gold back. |
| `load/audit/c_param.sql` | 23 | C_PARAM: the parameters this batch runs with. Re-running the same run_id replaces its rows. |
| `load/audit/recon_daily_checks.sql` | 81 | G11 reconciliation for day D: five checks, one row each. Re-running D replaces its rows. Sales lines of ingest D carry SALE_DT = D, so Gold rows for D are FCT_SALES.DAY_KY = D. |
| `load/bronze/stg_inventory.sql` | 18 | Idempotent STG load for day D: replace the day's rows, then positional COPY with FORCE. |
| `load/bronze/stg_item_master.sql` | 20 | Idempotent STG load for day D: replace the day's rows, then COPY with FORCE. |
| `load/bronze/stg_sales.sql` | 20 | Idempotent STG load for day D: replace the day's rows, then COPY with FORCE. FORCE reloads a file Snowflake already recorded in load history (64 days). |
| `load/bronze/stg_store_master.sql` | 19 | Idempotent STG load for day D: replace the day's rows, then COPY with FORCE. |
| `load/gold/agg_daily_item_locn_sales.sql` | 24 | Recompute AGG for day D only (partition prune on DAY_KY). |
| `load/gold/dim_category.sql` | 67 | Close changed categories (attrs or parent department) |
| `load/gold/dim_city.sql` | 70 |  |
| `load/gold/dim_customer.sql` | 36 | SCD1 MERGE from TMP_CUSTOMER (members seen through Silver). |
| `load/gold/dim_day.sql` | 28 | DIM_DAY: full replace from seed (SCD0). Idempotent. |
| `load/gold/dim_department.sql` | 47 | SCD2 DIM_DEPARTMENT from today's TMP_ITEM_HIER (distinct departments). Close current rows whose tracked attrs changed |
| `load/gold/dim_division.sql` | 37 |  |
| `load/gold/dim_item.sql` | 86 | SCD2 on ITEM_NM, BRAND_NM, ITEM_TYPE, SUBCATEGORY parent, ACTIVE_FLG. ITEM_DESC is SCD1 (updated in place on the current row afterward). |
| `load/gold/dim_locn.sql` | 76 | SCD2 DIM_LOCN — D5 changes CITY_ID (parent) and opens a new version. |
| `load/gold/dim_region.sql` | 55 |  |
| `load/gold/dim_subcategory.sql` | 66 |  |
| `load/gold/fct_inventory.sql` | 98 | FCT_INVENTORY soft-close for day D (departure 3). Never DELETE. Same-day re-run: UPDATE the open SNAPSHOT_DT = D row in place (avoids PK clash). New day: close older open rows that changed/disappeared |
| `load/gold/fct_price.sql` | 66 | FCT_PRICE periods from inventory prices. Same-day re-run updates in place. |
| `load/gold/fct_sales.sql` | 53 | FCT_SALES: MERGE survivors of G7 (keys resolve to current DIM_ITEM / DIM_LOCN). DAY_KY = SALE_DT as YYYYMMDD. CUSTOMER_KY nullable (non-member lines). |
| `load/gold/rewind_from_ds.sql` | 96 | Reload one bad day D (= ds): rewind Gold to its state at the end of D - 1, then the run loads D on top. A load of day X closes the old version with END = X - 1 and opens the new one with START = X, so |
| `load/silver/tmp_customer.sql` | 35 | Upsert members from today's cleaned TMP_SALES_LINE + STG member attributes. Only rows that survived sales gates (join on txn keys via STG for name/email). |
| `load/silver/tmp_item_hier.sql` | 31 | Full refresh of TMP_ITEM_HIER from today's STG_ITEM_MASTER. |
| `load/silver/tmp_item_loc_snapshot.sql` | 84 | Load TMP_ITEM_LOC_SNAPSHOT for day D from STG_INVENTORY. G12 on ON_HAND_QTY; G6b (RESERVED > ON_HAND) is alert-only in the DAG, still loads. TRY_TO_NUMBER must include (precision, scale) — default sca |
| `load/silver/tmp_locn_hier.sql` | 29 | Full refresh of TMP_LOCN_HIER from today's STG_STORE_MASTER. |
| `load/silver/tmp_sales_line.sql` | 219 | Load TMP_SALES_LINE for day D from STG_SALES. Order: clear day → quarantine G3/G4/G5/G6/G12 → insert survivors. Note: TRY_TO_NUMBER(x) defaults to scale 0 (integer) — always pass (precision, scale). N |
| `setup/00_bootstrap.sql` | 78 |  |
| `setup/00_schemas.sql` | 10 | The four layer schemas. Run by setup_platform every day, so a dropped schema comes back on the next run. MEDALLION_ROLE holds CREATE SCHEMA on the database (granted once in 00_bootstrap.sql). |
| `setup/01_file_formats.sql` | 28 | Lesson 2: reusable CSV parsing rules for every COPY INTO in the pipeline. CREATE OR REPLACE is safe here: a file format holds no data, so replacing it just applies edits. Files with a header row: sale |
| `setup/02_stages.sql` | 4 | Lesson 3: the internal stage that receives the daily files, one folder per business date. IF NOT EXISTS, not OR REPLACE: replacing a stage deletes every file inside it. |
| `stage/put_file.sql` | 4 |  |
| `stage/put_seed_dim_day.sql` | 5 |  |

---

[← Prev](#15-complete-sql-file-index) · [↑ Top](#master-map--jump-anywhere) · [Next →](#17-ideas-to-keep)

## 16. Failure modes & design departures

### 16.1 Symptom → cause

| Symptom | Likely cause |
|---|---|
| Sensor timeout | Missing/wrong landing filenames; generate failed |
| G2 ValueError | Column count ≠ contract |
| COPY 0 rows on rerun | FORCE false or wrong `.gz` name |
| Duplicate STG day | DELETE omitted |
| Identity fail | Double reject or survivor leak |
| G7 flood | Dim/hierarchy load failed |
| G8 fail | Truncated inventory vs prior |
| G10 fail | Price END off-by-one |
| G11 ROW/AMOUNT fail | Reject accounting hole (often missing G7) |
| G11 FRESHNESS fail | Mid-rewind catch-up; empty fact day |
| Extra SCD2 on latest Clear | HASH/CURRENT bug |
| Corrupt history after old Clear | No rewind path |
| `KeyError: 'name'` | pyformat in SQL comment |
| STG wiped daily | Bronze OR REPLACE DDL |

### 16.2 Intentional departures

1. DIM_DAY seed → Gold directly
2. Silver = Snowflake TMP (not Parquet)
3. FCT_INVENTORY soft-close
4. ITEM_DESC SCD1 inside SCD2 DIM_ITEM
5. Physical `C_REJ_TABLE` (not TMP_QUARANTINE)
6. Five-check G11 table
7. Internal stage only
8. G12 via Variable outlier_rules
9. Single-day DAG + Airflow 3 backfill

---

[← Prev](#16-failure-modes-design-departures) · [↑ Top](#master-map--jump-anywhere) · [Next →](#18-appendix-every-sql-file-purpose-patterns-what-if)

## 17. Ideas to keep

1. **Run = one** `ds`**.** Backfill = ordered many runs.
2. **Reject ≠ fail.** Quarantine keeps proof; integrity gates stop the train.
3. **DELETE day + FORCE** (or MERGE/soft-close) makes latest-day Clear safe.
4. **Past days need rewind** before replay.
5. **PUT OVERWRITE true** keeps stage aligned with corrected files.
6. **INSERT OVERWRITE** on hierarchy TMP = today’s snapshot only — OK because Gold filters `ds`.
7. **G7 exists to account for INNER JOIN drops.**
8. **Control tables** answer: plan, knobs, attempts, rejects, watermarks.
9. **Templates + Variable** keep environment out of git.
10. **One Snowflake session** for multi-statement + TEMP tables.
11. `max_active_runs=1` is not optional for this history model.
12. **Callbacks must never raise.**

---

---

[← Prev](#17-ideas-to-keep) · [↑ Top](#master-map--jump-anywhere) · [↑ Master map](#master-map--jump-anywhere)

## 18. Appendix — every SQL file (purpose, patterns, what-if)

### checks/g07_orphan_summary.sql

- **Purpose:** G7 alert input: orphan sales lines quarantined before FCT_SALES on day D, by reason.
- **Patterns detected:** SELECT check/gate
- **Lines:** 8
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### checks/gold_high_water.sql

- **Purpose:** Newest business date Gold holds (NULL on a fresh account). ds < this value means a reload of a past day.
- **Patterns detected:** SELECT check/gate
- **Lines:** 4
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### checks/idem_day_fingerprint.sql

- **Purpose:** One-row fingerprint for day D. Counts and nets must match after a second apply. (Ignore STG _BATCH_ID — it may change on a Bronze reload; we do not include it here.)
- **Patterns detected:** SELECT check/gate
- **Lines:** 58
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### checks/list_stage.sql

- **Purpose:** Lesson 3: show what is on the stage for the run's business date (name, size, md5, last_modified). Lesson 4 turns this into a check that fails when a file is missing.
- **Patterns detected:** DML/other
- **Lines:** 3
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### checks/recon_daily_checks.sql

- **Purpose:** G11 assert input: the five reconciliation rows of day D.
- **Patterns detected:** SELECT check/gate
- **Lines:** 5
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### checks/silver_identity_sales.sql

- **Purpose:** Accounting identity for sales on day D: STG_SALES rows = TMP_SALES_LINE rows + C_REJ_TABLE rows (OBJECT_NM = TMP_SALES_LINE)
- **Patterns detected:** SELECT check/gate
- **Lines:** 9
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/audit/c_batch_log.sql

- **Purpose:** C_BATCH_LOG (control): one row per task attempt, written by the DAG's success/failure callbacks.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 17
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/audit/c_batch_scripts.sql

- **Purpose:** C_BATCH_SCRIPTS (control): which scripts run, in which order. Seeded every run by load/audit/c_batch_scripts.sql.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 14
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/audit/c_load_dates.sql

- **Purpose:** C_LOAD_DATES (control): last successful business date per target table. LAST_LOAD_DT is the high-water mark; a Gold rewind (reload of a past day) moves it back to D - 1.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 12
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/audit/c_param.sql

- **Purpose:** C_PARAM (control): run parameters (business date, batch id, rules) as name/value rows per batch.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 10
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/audit/c_rej_table.sql

- **Purpose:** C_REJ_TABLE (control): rejected rows and the rule that rejected them. Never drop a row silently. Written by the Silver gates (G3-G6, G12) and by G7 before FCT_SALES; stored in AUDIT with the other C_ tables. G1/G2 reject whole files: those fail the task and the reason is in C_BATCH_LOG.FAILURE_REASON.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 13
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/audit/recon_daily_checks.sql

- **Purpose:** G11 output: five reconciliation checks per business day. Every STATUS must be PASS.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 14
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/bronze/stg_inventory.sql

- **Purpose:** STG_INVENTORY (Bronze): inventory_YYYYMMDD.csv as landed. Daily full snapshot, NO header. Feeds TMP_ITEM_LOC_SNAPSHOT, then FCT_INVENTORY and FCT_PRICE. Badge on the diagram: CSV | _INGEST_DT | full. The business columns are in FILE ORDER: the positional COPY maps $1..$8 onto them.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 20
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/bronze/stg_item_master.sql

- **Purpose:** STG_ITEM_MASTER (Bronze): item_master_YYYYMMDD.csv as landed. Daily full extract. Flattened item > subcategory > category > department. Feeds TMP_ITEM_HIER, then DIM_DEPARTMENT, DIM_CATEGORY, DIM_SUBCATEGORY, DIM_ITEM. Badge on the diagram: CSV | _INGEST_DT | full.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 27
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/bronze/stg_sales.sql

- **Purpose:** STG_SALES (Bronze): sales_YYYYMMDD.csv as landed. Daily delta, one POS line per row. Feeds TMP_SALES_LINE and TMP_CUSTOMER, then FCT_SALES and DIM_CUSTOMER. Badge on the diagram: CSV | _INGEST_DT | delta.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 27
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/bronze/stg_store_master.sql

- **Purpose:** STG_STORE_MASTER (Bronze): store_master_YYYYMMDD.csv as landed. Daily full extract. Flattened location > city > region > division. Feeds TMP_LOCN_HIER, then DIM_DIVISION, DIM_REGION, DIM_CITY, DIM_LOCN. Badge on the diagram: CSV | _INGEST_DT | full.
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 26
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/gold/agg_daily_item_locn_sales.sql

- **Purpose:** AGG_DAILY_ITEM_LOCN_SALES: rollup of FCT_SALES by (DAY_KY, ITEM_KY, LOCN_KY).
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 17
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/gold/dim_category.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 14
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/dim_city.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 15
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/dim_customer.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 13
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/gold/dim_day.sql

- **Purpose:** DIM_DAY (Gold): calendar seed. SCD0. Loaded straight from seed_dim_day.csv (departure 1).
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 17
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/gold/dim_department.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/dim_division.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 12
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/dim_item.sql

- **Purpose:** ITEM_DESC is SCD1 (in-place); other tracked attrs are SCD2 (departure 2).
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 18
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/dim_locn.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 17
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/dim_region.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/dim_subcategory.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 14
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/fct_inventory.sql

- **Purpose:** FCT_INVENTORY (Gold): soft-close (departure 3). Surrogate PK; business key (ITEM_KY, LOCN_KY, SNAPSHOT_DT).
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 19
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/fct_price.sql

- **Purpose:** FCT_PRICE (Gold): price periods. Surrogate PK; business key (ITEM_KY, LOCN_KY, EFFECTIVE_START_DT).
- **Patterns detected:** DDL IF NOT EXISTS, SCD2/soft-close dating
- **Lines:** 16
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### ddl/gold/fct_sales.sql

- **Purpose:** FCT_SALES (Gold): one POS line. Surrogate PK SALES_LINE_KY; business key (TRANSACTION_ID, LINE_NUM).
- **Patterns detected:** DDL IF NOT EXISTS
- **Lines:** 23
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/gold/sequences.sql

- **Purpose:** Surrogate key sequences for Gold dimensions (one NEXTVAL per new SCD2 version / new SCD1 row). We pick SEQUENCE (not HASH) so keys stay short NUMBER(38,0); inserts are guarded with NOT EXISTS so a re-run does not burn new values. See THEORY 4.2.
- **Patterns detected:** DDL
- **Lines:** 15
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/gold/vw_daily_item_locn_sales.sql

- **Purpose:** Live rollup view (same grain as AGG). Reports can use AGG for speed; view always matches FCT.
- **Patterns detected:** SELECT check/gate
- **Lines:** 14
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/silver/tmp_customer.sql

- **Purpose:** TMP_CUSTOMER (Silver): members seen on sales. SCD1 candidate for DIM_CUSTOMER. LAST_SEEN_DT = most recent SALE_DT we loaded for that customer.
- **Patterns detected:** DDL
- **Lines:** 12
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/silver/tmp_item_hier.sql

- **Purpose:** TMP_ITEM_HIER (Silver): flattened product hierarchy from item_master (full overwrite each run).
- **Patterns detected:** INSERT OVERWRITE (full table replace)
- **Lines:** 20
- **What if it were missing / wrong:**
  - OVERWRITE replaces the entire TMP table with this SELECT (today-only snapshot).

### ddl/silver/tmp_item_loc_snapshot.sql

- **Purpose:** TMP_ITEM_LOC_SNAPSHOT (Silver): typed inventory snapshot + AVAILABLE_QTY. Feeds FCT_INVENTORY and FCT_PRICE. Partition / reload by SNAPSHOT_DT (= day D).
- **Patterns detected:** DDL
- **Lines:** 17
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### ddl/silver/tmp_locn_hier.sql

- **Purpose:** TMP_LOCN_HIER (Silver): flattened location hierarchy from store_master (full overwrite each run).
- **Patterns detected:** INSERT OVERWRITE (full table replace)
- **Lines:** 19
- **What if it were missing / wrong:**
  - OVERWRITE replaces the entire TMP table with this SELECT (today-only snapshot).

### ddl/silver/tmp_sales_line.sql

- **Purpose:** TMP_SALES_LINE (Silver): typed, cleaned POS lines for day D. Delta by _INGEST_DT. Feeds FCT_SALES. Bad rows go to AUDIT.C_REJ_TABLE (G3–G6, G12), not here.
- **Patterns detected:** DDL
- **Lines:** 20
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### gates/g06b_reserved_vs_on_hand.sql

- **Purpose:** Gate G6b (alert only): RESERVED_QTY > ON_HAND_QTY on today's cleaned snapshot. The DAG task prints these rows; it does not fail the run and does not quarantine.
- **Patterns detected:** SELECT check/gate
- **Lines:** 13
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### gates/g07_keys_resolve.sql

- **Purpose:** Gate G7: sales lines whose ITEM_ID / LOCN_ID do not resolve to a *current* dim key. Quarantine only (alert is a DAG task). Idempotent clear of prior G7 rows for day D.
- **Patterns detected:** writes quarantine
- **Lines:** 28
- **What if it were missing / wrong:**
  - Without quarantine inserts: bad rows either leak to survivors or vanish without audit.
  - If skipped: INNER JOIN silently drops orphans with no C_REJ_TABLE rows → G11 fails.

### gates/g08_inventory_count.sql

- **Purpose:** Gate G8 helper: return today's TMP inventory count and the prior loaded day's STG count. The DAG Python task fails when |today - prior| / prior > 0.20 (skip if no prior day).
- **Patterns detected:** SELECT check/gate
- **Lines:** 24
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### gates/g09_agg_equals_fct.sql

- **Purpose:** Gate G9: AGG totals for day D must equal FCT_SALES totals (any row = fail).
- **Patterns detected:** SELECT check/gate
- **Lines:** 36
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### gates/g10_price_overlap.sql

- **Purpose:** Gate G10: overlapping FCT_PRICE periods for the same (ITEM_KY, LOCN_KY) → fail. Any row returned = failure (DAG Python task asserts empty).
- **Patterns detected:** SELECT check/gate
- **Lines:** 21
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### gates/pk_dim_category.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_city.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_customer.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SELECT check/gate
- **Lines:** 4
- **What if it were missing / wrong:**
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_day.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SELECT check/gate
- **Lines:** 4
- **What if it were missing / wrong:**
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_department.sql

- **Purpose:** SCD2: one current row per natural key; no overlapping effective ranges.
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 14
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_division.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_item.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_locn.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_region.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_dim_subcategory.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 13
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_fct_inventory.sql

- **Purpose:** PK checker: one CURRENT_FLG row per (ITEM_KY, LOCN_KY); version key unique.
- **Patterns detected:** SELECT check/gate
- **Lines:** 11
- **What if it were missing / wrong:**
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_fct_price.sql

- **Purpose:** PK checker: one CURRENT_FLG row per (ITEM_KY, LOCN_KY); period start unique. Overlaps are gate G10 (separate).
- **Patterns detected:** SELECT check/gate
- **Lines:** 12
- **What if it were missing / wrong:**
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### gates/pk_fct_sales.sql

- **Purpose:** PK checker: FCT_SALES business key (TRANSACTION_ID, LINE_NUM) must be unique.
- **Patterns detected:** SELECT check/gate
- **Lines:** 5
- **What if it were missing / wrong:**
  - If skipped in assert_primary_keys: uniqueness bugs accumulate unnoticed.

### load/audit/c_batch_log.sql

- **Purpose:** C_BATCH_LOG: one row per task attempt. Values are bound by runner.log_task (pyformat placeholders). Do not put pyformat tokens in comments: the Snowflake binder scans the whole statement.
- **Patterns detected:** PUT
- **Lines:** 12
- **What if it were missing / wrong:**
  - OVERWRITE=FALSE with a corrected local file leaves stale gzip on stage.

### load/audit/c_batch_scripts.sql

- **Purpose:** C_BATCH_SCRIPTS: the run order of retail_medallion_daily. tests/run_all.py fails if a DAG task is missing here. ON_FAIL: FAIL = task fails the run, REJECT = bad rows to C_REJ_TABLE and the run continues, ALERT = logged only.
- **Patterns detected:** MERGE, MERGE WHEN MATCHED, MERGE WHEN NOT MATCHED
- **Lines:** 52
- **What if it were missing / wrong:**
  - Without WHEN MATCHED: reruns leave stale attribute/measure values.

### load/audit/c_load_dates.sql

- **Purpose:** C_LOAD_DATES: runs last, only when every gate passed. One row per target named in C_BATCH_SCRIPTS. LAST_LOAD_DT never moves backwards here; only load/gold/rewind_from_ds.sql moves Gold back.
- **Patterns detected:** MERGE, MERGE WHEN MATCHED, MERGE WHEN NOT MATCHED
- **Lines:** 19
- **What if it were missing / wrong:**
  - Without WHEN MATCHED: reruns leave stale attribute/measure values.

### load/audit/c_param.sql

- **Purpose:** C_PARAM: the parameters this batch runs with. Re-running the same run_id replaces its rows.
- **Patterns detected:** SELECT check/gate
- **Lines:** 23
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### load/audit/recon_daily_checks.sql

- **Purpose:** G11 reconciliation for day D: five checks, one row each. Re-running D replaces its rows. Sales lines of ingest D carry SALE_DT = D, so Gold rows for D are FCT_SALES.DAY_KY = D.
- **Patterns detected:** writes quarantine
- **Lines:** 81
- **What if it were missing / wrong:**
  - Without quarantine inserts: bad rows either leak to survivors or vanish without audit.

### load/bronze/stg_inventory.sql

- **Purpose:** Idempotent STG load for day D: replace the day's rows, then positional COPY with FORCE.
- **Patterns detected:** COPY FORCE=TRUE
- **Lines:** 18
- **What if it were missing / wrong:**
  - Without FORCE on rerun after DELETE: COPY often loads 0 rows (load history).

### load/bronze/stg_item_master.sql

- **Purpose:** Idempotent STG load for day D: replace the day's rows, then COPY with FORCE.
- **Patterns detected:** COPY FORCE=TRUE
- **Lines:** 20
- **What if it were missing / wrong:**
  - Without FORCE on rerun after DELETE: COPY often loads 0 rows (load history).

### load/bronze/stg_sales.sql

- **Purpose:** Idempotent STG load for day D: replace the day's rows, then COPY with FORCE. FORCE reloads a file Snowflake already recorded in load history (64 days).
- **Patterns detected:** COPY FORCE=TRUE
- **Lines:** 20
- **What if it were missing / wrong:**
  - Without FORCE on rerun after DELETE: COPY often loads 0 rows (load history).

### load/bronze/stg_store_master.sql

- **Purpose:** Idempotent STG load for day D: replace the day's rows, then COPY with FORCE.
- **Patterns detected:** COPY FORCE=TRUE
- **Lines:** 19
- **What if it were missing / wrong:**
  - Without FORCE on rerun after DELETE: COPY often loads 0 rows (load history).

### load/gold/agg_daily_item_locn_sales.sql

- **Purpose:** Recompute AGG for day D only (partition prune on DAY_KY).
- **Patterns detected:** SELECT check/gate
- **Lines:** 24
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### load/gold/dim_category.sql

- **Purpose:** Close changed categories (attrs or parent department)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 67
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/dim_city.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 70
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/dim_customer.sql

- **Purpose:** SCD1 MERGE from TMP_CUSTOMER (members seen through Silver).
- **Patterns detected:** MERGE, MERGE WHEN MATCHED, MERGE WHEN NOT MATCHED
- **Lines:** 36
- **What if it were missing / wrong:**
  - Without WHEN MATCHED: reruns leave stale attribute/measure values.

### load/gold/dim_day.sql

- **Purpose:** DIM_DAY: full replace from seed (SCD0). Idempotent.
- **Patterns detected:** COPY FORCE=TRUE
- **Lines:** 28
- **What if it were missing / wrong:**
  - Without FORCE on rerun after DELETE: COPY often loads 0 rows (load history).

### load/gold/dim_department.sql

- **Purpose:** SCD2 DIM_DEPARTMENT from today's TMP_ITEM_HIER (distinct departments). Close current rows whose tracked attrs changed
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 47
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/dim_division.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 37
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/dim_item.sql

- **Purpose:** SCD2 on ITEM_NM, BRAND_NM, ITEM_TYPE, SUBCATEGORY parent, ACTIVE_FLG. ITEM_DESC is SCD1 (updated in place on the current row afterward).
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 86
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/dim_locn.sql

- **Purpose:** SCD2 DIM_LOCN — D5 changes CITY_ID (parent) and opens a new version.
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 76
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/dim_region.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 55
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/dim_subcategory.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 66
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/fct_inventory.sql

- **Purpose:** FCT_INVENTORY soft-close for day D (departure 3). Never DELETE. Same-day re-run: UPDATE the open SNAPSHOT_DT = D row in place (avoids PK clash). New day: close older open rows that changed/disappeared, then INSERT.
- **Patterns detected:** TEMP table, SCD2/soft-close dating
- **Lines:** 98
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/fct_price.sql

- **Purpose:** FCT_PRICE periods from inventory prices. Same-day re-run updates in place.
- **Patterns detected:** TEMP table, SCD2/soft-close dating
- **Lines:** 66
- **What if it were missing / wrong:**
  - Without close UPDATE before INSERT: multiple CURRENT_FLG=TRUE rows / overlaps.

### load/gold/fct_sales.sql

- **Purpose:** FCT_SALES: MERGE survivors of G7 (keys resolve to current DIM_ITEM / DIM_LOCN). DAY_KY = SALE_DT as YYYYMMDD. CUSTOMER_KY nullable (non-member lines).
- **Patterns detected:** MERGE, MERGE WHEN MATCHED, MERGE WHEN NOT MATCHED
- **Lines:** 53
- **What if it were missing / wrong:**
  - Without WHEN MATCHED: reruns leave stale attribute/measure values.

### load/gold/rewind_from_ds.sql

- **Purpose:** Reload one bad day D (= ds): rewind Gold to its state at the end of D - 1, then the run loads D on top. A load of day X closes the old version with END = X - 1 and opens the new one with START = X, so: delete what loads >= D opened, reopen what loads >= D closed. Running it twice changes nothing. Afterwards C_LOAD_DATES says Gold is current to D - 1; replay D+1 .. old high-water in order to catch up. DIM_DAY (seed) and DIM_CUSTOMER (SCD1, no history) are not rewound; the replay re-applies them. Audit trail: this batch rewound Gold, and from which high-water date.
- **Patterns detected:** SCD2/soft-close dating
- **Lines:** 96
- **What if it were missing / wrong:**
  - If skipped on past-day reload: SCD2/inventory/price history corrupts.

### load/silver/tmp_customer.sql

- **Purpose:** Upsert members from today's cleaned TMP_SALES_LINE + STG member attributes. Only rows that survived sales gates (join on txn keys via STG for name/email).
- **Patterns detected:** MERGE, MERGE WHEN MATCHED, MERGE WHEN NOT MATCHED
- **Lines:** 35
- **What if it were missing / wrong:**
  - Without WHEN MATCHED: reruns leave stale attribute/measure values.

### load/silver/tmp_item_hier.sql

- **Purpose:** Full refresh of TMP_ITEM_HIER from today's STG_ITEM_MASTER.
- **Patterns detected:** INSERT OVERWRITE (full table replace)
- **Lines:** 31
- **What if it were missing / wrong:**
  - OVERWRITE replaces the entire TMP table with this SELECT (today-only snapshot).

### load/silver/tmp_item_loc_snapshot.sql

- **Purpose:** Load TMP_ITEM_LOC_SNAPSHOT for day D from STG_INVENTORY. G12 on ON_HAND_QTY; G6b (RESERVED > ON_HAND) is alert-only in the DAG, still loads. TRY_TO_NUMBER must include (precision, scale) — default scale is 0 (integer).
- **Patterns detected:** writes quarantine
- **Lines:** 84
- **What if it were missing / wrong:**
  - Without quarantine inserts: bad rows either leak to survivors or vanish without audit.

### load/silver/tmp_locn_hier.sql

- **Purpose:** Full refresh of TMP_LOCN_HIER from today's STG_STORE_MASTER.
- **Patterns detected:** INSERT OVERWRITE (full table replace)
- **Lines:** 29
- **What if it were missing / wrong:**
  - OVERWRITE replaces the entire TMP table with this SELECT (today-only snapshot).

### load/silver/tmp_sales_line.sql

- **Purpose:** Load TMP_SALES_LINE for day D from STG_SALES. Order: clear day → quarantine G3/G4/G5/G6/G12 → insert survivors. Note: TRY_TO_NUMBER(x) defaults to scale 0 (integer) — always pass (precision, scale). Note: after a JOIN, use OBJECT_CONSTRUCT(s.*) — OBJECT_CONSTRUCT(*) errors on duplicate keys. 1) Idempotent clear for day D
- **Patterns detected:** writes quarantine
- **Lines:** 219
- **What if it were missing / wrong:**
  - Without quarantine inserts: bad rows either leak to survivors or vanish without audit.

### setup/00_bootstrap.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** DDL
- **Lines:** 78
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### setup/00_schemas.sql

- **Purpose:** The four layer schemas. Run by setup_platform every day, so a dropped schema comes back on the next run. MEDALLION_ROLE holds CREATE SCHEMA on the database (granted once in 00_bootstrap.sql).
- **Patterns detected:** DDL
- **Lines:** 10
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### setup/01_file_formats.sql

- **Purpose:** Lesson 2: reusable CSV parsing rules for every COPY INTO in the pipeline. CREATE OR REPLACE is safe here: a file format holds no data, so replacing it just applies edits. Files with a header row: sales, item_master, store_master (and the DIM_DAY seed).
- **Patterns detected:** OR REPLACE file format
- **Lines:** 28
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### setup/02_stages.sql

- **Purpose:** Lesson 3: the internal stage that receives the daily files, one folder per business date. IF NOT EXISTS, not OR REPLACE: replacing a stage deletes every file inside it.
- **Patterns detected:** STAGE IF NOT EXISTS
- **Lines:** 4
- **What if it were missing / wrong:**
  - If omitted from the DAG path that needs it: downstream tasks fail or silent data gaps.

### stage/put_file.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** PUT, PUT OVERWRITE param
- **Lines:** 4
- **What if it were missing / wrong:**
  - OVERWRITE=FALSE with a corrected local file leaves stale gzip on stage.

### stage/put_seed_dim_day.sql

- **Purpose:** (no header comment — see body)
- **Patterns detected:** PUT, PUT OVERWRITE param
- **Lines:** 5
- **What if it were missing / wrong:**
  - OVERWRITE=FALSE with a corrected local file leaves stale gzip on stage.

---

## B. Presentation & demo Q&A bank



[← Master map](#master-map--jump-anywhere) · [↑ Top](#master-map--jump-anywhere) · [Limitations deep dive →](#b7-limitations-of-this-pipeline-say-these-out-loud)

Use this chapter to prep a live demo or panel. Each item has a **short answer you can say**, optional **deeper answer**, and often **alternatives / failure modes**.

### How to use in a presentation

| Audience moment | Use |
|---|---|
| Opening / non-technical stakeholders | [B1 Easy](#b1-easy--warm-up) |
| After DAG graph walkthrough | [B2 Technical mid](#b2-technical--solid) |
| After showing rejects / recon | [B3 Business logic](#b3-business-logic--product) |
| After rewind demo | [B4 Hard / extreme](#b4-hard--extreme) |
| Ethics / trust / data care | [B5 Ethics & responsibility](#b5-ethics-responsibility--trust) |
| “Why not X?” pushback | [B6 Alternatives matrix](#b6-same-problem-multiple-designs--why-we-chose-ours) |
| Closing honesty | [B7 Limitations](#b7-limitations-of-this-pipeline-say-these-out-loud) |

**Jump strip:** [B1](#b1-easy--warm-up) · [B2](#b2-technical--solid) · [B3](#b3-business-logic--product) · [B4](#b4-hard--extreme) · [B5](#b5-ethics-responsibility--trust) · [B6](#b6-same-problem-multiple-designs--why-we-chose-ours) · [B7](#b7-limitations-of-this-pipeline-say-these-out-loud) · [B8 Rapid fire](#b8-rapid-fire--one-sentence-answers)

---

### B1. Easy / warm-up

#### Q1. What does this project do in one sentence?

**Say:** It lands four daily retail CSV files into Snowflake through Bronze → Silver → Gold, cleans bad rows into a quarantine table, builds a star schema, and reconciles Gold back to the source file every day.

#### Q2. What is a medallion architecture?

**Say:** Layered data: Bronze keeps raw landings, Silver cleans and types, Gold is the curated model for consumers. Each layer has a clear promise so failures are contained.

#### Q3. How many DAGs do you have?

**Say:** One — `retail_medallion_daily`. One run loads one business date `ds`. History is a backfill of many runs.

#### Q4. What are the four source files?

**Say:** `sales_`, `inventory_`, `item_master_`, `store_master_YYYYMMDD.csv`.

#### Q5. Where do secrets live?

**Say:** Airflow Connections and the Fernet-encrypted metastore — not in DAG Python or git. Database/schema/paths live in Variable `medallion_config`.

#### Q6. What is `ds`?

**Say:** The logical business date of the run (Airflow data interval / logical date). We set the UI to UTC so `ds` matches the calendar day we mean.

#### Q7. What is STG vs TMP vs DIM/FCT?

**Say:** STG = Bronze raw VARCHAR + lineage. TMP = Silver typed/gated. DIM/FCT = Gold dimensions and facts.

#### Q8. What happens to a bad sales line?

**Say:** It is rejected into `AUDIT.C_REJ_TABLE` with a gate id and reason; the run usually stays green; recon still accounts for it so source = Gold + rejects.

#### Q9. How do you prove a day loaded correctly?

**Say:** Task grid green; Snowsight recon (five PASS); layer row flow `ROW_DIFF=0`; control tables show watermark and batch log.

#### Q10. What is the evidence pack?

**Say:** Screenshots and narrative in `evidence/EVIDENCE.md` for fresh start, five-day backfill, daily run, idempotent rerun, and past-day reload.

[← B top](#b-presentation--demo-qa-bank) · [Next → B2](#b2-technical--solid)

---

### B2. Technical — solid

#### Q11. Why `max_active_runs = 1`?

**Say:** SCD2, inventory soft-close, and price periods close the prior version using `ds − 1`. Parallel days would race and corrupt “current” rows.
**If we didn’t:** Two days could both close/open the same dimension key unpredictably.

#### Q12. Why DELETE day + `COPY FORCE=TRUE` in Bronze?

**Say:** DELETE clears that day’s partition; FORCE reloads even if Snowflake load history already saw the file. Together they make Clear/rerun idempotent.
**If DELETE only:** Empty day after a “already loaded” skip. **If FORCE only:** Duplicate rows for the day.

#### Q13. Why `PUT OVERWRITE = TRUE`?

**Say:** A corrected landing file must replace the staged `.csv.gz`. With FALSE, COPY can reload stale bytes after you “fixed” the CSV.

#### Q14. Why are Bronze columns mostly VARCHAR?

**Say:** Bronze promises “as landed,” not typed truth. Casting belongs in Silver where rejects are explicit.

#### Q15. Why `INSERT OVERWRITE` for hierarchy TMP tables?

**Say:** Gold SCD2 only needs today’s hierarchy snapshot. Overwrite replaces the whole TMP table with that slice — simple and correct because Gold filters `_INGEST_DT = ds`.
**Alternatives:** DELETE day + INSERT (keeps other days unused); MERGE (overkill).

#### Q16. Why MERGE for `FCT_SALES` instead of DELETE+INSERT?

**Say:** Business key `(TRANSACTION_ID, LINE_NUM)` upsert updates measures in place and inserts new lines without discarding surrogate keys unnecessarily. Soft idempotency on rerun.
**Alternative:** DELETE where sale day = ds then INSERT — also valid; we chose MERGE for fact grain stability.

#### Q17. Explain SCD2 close-and-insert.

**Say:** If HASH of tracked attributes changes on the current row, set `EFFECTIVE_END_DT = ds−1`, `CURRENT_FLG=FALSE`, then INSERT a new version starting `ds` with `CURRENT_FLG=TRUE`.
**If we only UPDATE in place:** Lose history (store 1008 city move would vanish).
**If we INSERT without closing:** Multiple current rows → ambiguous joins.

#### Q18. Why is `ITEM_DESC` SCD1 while other item attrs are SCD2?

**Say:** Description edits are noisy. We version structural attributes; description overwrites on the current row to avoid version explosion.

#### Q19. What does soft-close inventory mean?

**Say:** We never DELETE stock history. Changed or vanished rows get an end date; a new open row starts; same-day reruns UPDATE the open `SNAPSHOT_DT = ds` row to avoid PK clashes.

#### Q20. Why quarantine G7 orphans before `FCT_SALES` if the fact MERGE already INNER JOINs dims?

**Say:** Without G7, orphans are silently dropped by the join **and** missing from `C_REJ_TABLE`, so `STG ≠ FCT + rejects` and G11 fails with no audit trail. G7 makes the drop accounted for.

#### Q21. What is G11 and why five checks?

**Say:** Persisted daily reconciliation: row count, amount, orphan %, freshness, duplicates. One net-sales check is not enough for warehouse trust.

#### Q22. Why does `C_LOAD_DATES` run last and use `GREATEST`?

**Say:** Watermarks must advance only on a green run, and only forward. Moving Gold backward is exclusively the rewind script’s job.

#### Q23. How does past-day reload work?

**Say:** If `ds` < Gold high-water, rewind Gold to end of `ds−1`, load `ds`, then replay later days in order (`max_active_runs=1`). We record `GOLD_REWOUND_FROM` in `C_PARAM`.

#### Q24. Why one Snowflake session in `runner.run_sql_files`?

**Say:** TEMP tables (`TMP_INV_D`, `TMP_PRICE_D`) and multi-statement SCD2 must see prior statements in the same session.

#### Q25. What offline tests do you run?

**Say:** `tests/run_all.py` — DAG import, retries, SQL registry ↔ DAG, no hardcoding, generator determinism, defect buckets, G2 contracts — no Snowflake writes.

[← B1](#b1-easy--warm-up) · [↑ B top](#b-presentation--demo-qa-bank) · [Next → B3](#b3-business-logic--product)

---

### B3. Business logic / product

#### Q26. Why reject bad rows instead of failing the whole day?

**Say:** Retail days always have dirty POS lines. Quarantine preserves good sales for reporting while keeping a full audit of rejects. Structural problems (missing files, recon fail, PK break) still fail the run.

#### Q27. When would you fail the day instead of rejecting?

**Say:** Examples: G1/G2 (no trustworthy file), G8 (inventory file looks truncated vs prior day), G9/G11 (warehouse doesn’t reconcile), G10 (price timeline invalid), PK duplicates. Those mean the day’s product is unsafe.

#### Q28. How do you explain net sales to finance?

**Say:** Source file net = Gold `FCT_SALES` net + quarantined net for that ingest day (G11 AMOUNT). We don’t “lose” money in the pipeline — we classify it.

#### Q29. A store moves city (LOCN 1008). What should history look like?

**Say:** Two SCD2 versions on `DIM_LOCN`: old city ends the day before the move; new city is current from the move day. Facts keep the surrogate key that was current when they loaded (as-of load semantics in this design).

#### Q30. Why plant defects on purpose?

**Say:** To prove gates fire with deterministic evidence (10–14 Nov each hit a different class). Demo without controlled defects can’t show quarantine/recon clearly.

#### Q31. Valid premium outlier vs G12 anomaly — what’s the difference?

**Say:** G12 rejects values outside configured rules. We also plant a legitimate high-value line that **must remain in Gold** so stakeholders see “outlier ≠ always bad.”

#### Q32. Who consumes Gold vs Aggregate?

**Say:** Detail analysts / ops join TGT facts and dims; reporting prefers Aggregate / `VW_DAILY_ITEM_LOCN_SALES` for rolled-up net sales by day/item/store (and region rollups in evidence).

#### Q33. What business question does soft-close inventory answer?

**Say:** “What was on hand as of date X, and when did that stock picture stop being current?” — not only today’s snapshot.

#### Q34. What does `C_BATCH_SCRIPTS` buy the business?

**Say:** An in-database run book: which task, which script, which gate, fail vs reject vs alert — auditable without opening Git.

#### Q35. How do you handle “yesterday’s file arrived late today”?

**Say:** In this demo, generation is in-DAG so lateness is simulated by sensors. In production: land under the business date, run/backfill that `ds` (and rewind if Gold already moved past it). Don’t silently attach late files to “today.”

[← B2](#b2-technical--solid) · [↑ B top](#b-presentation--demo-qa-bank) · [Next → B4](#b4-hard--extreme)

---

### B4. Hard / extreme

#### Q36. You Clear an old day after newer Gold exists, without rewind. What breaks?

**Say:** SCD2/soft-close/price logic closes “current” rows that belong to the future timeline and opens versions with the wrong end dating. High-water lies. Recon may still pass for that day while history is wrong — the dangerous case.
**Handle correctly:** Backfill from bad day forward with reprocess so rewind runs first.

#### Q37. FORCE=TRUE but you forgot day DELETE. Prove the failure mode.

**Say:** Second run appends another full copy of the day’s STG rows. Silver may G4 some sales dupes but inventory/masters duplicate; identity and G11 blow up or silently double amounts depending on gates.

#### Q38. G7 is removed but INNER JOIN remains. What does G11 show?

**Say:** ROW_COUNT/AMOUNT fail: STG > FCT + rejects because orphans vanished without reject rows. ORPHANS check may look “fine” (zero G7 rejects) while data is missing — false confidence.

#### Q39. Two Airflow workers process day 12 and 13 in parallel. Describe a concrete race.

**Say:** Day 13 closes store 1008’s Spokane version and opens Portland. Day 12 rewind/load might reopen Spokane as current or delete Portland versions depending on timing. Final CURRENT_FLG set is nondeterministic. That is why `max_active_runs=1`.

#### Q40. `C_BATCH_LOG` insert fails (permissions). Does the pipeline fail? Should it?

**Say:** No — callbacks swallow errors so logging never fails the business load. Tradeoff: you can lose audit telemetry. Prefer alerting on skipped log writes in production.

#### Q41. UI timezone is local (UTC+5:45). You trigger “20 Nov 00:00.” What `ds` do you get?

**Say:** Often **19 Nov** UTC logical date. Evidence pitfall. Fix: UI timezone UTC or use CLI with explicit UTC logical date.

#### Q42. Inventory column order swaps ON_HAND and RESERVED. What happens?

**Say:** Positional COPY still succeeds (types are VARCHAR then cast). G6b may alert massively; AVAILABLE_QTY wrong; G12 may mis-fire; Gold stock lies while G2 still passes (count unchanged). **Defense:** schema contract tests, Parquet/Avro with names, or header+name mapping — we used positional by brief + G2 count only.

#### Q43. How would you reload only Silver for one day without touching Gold?

**Say:** Not supported as a first-class path today. You’d need a narrower DAG/task subset or manual SQL. Full day Clear reruns Bronze→Gold. Limitation — say it honestly.

#### Q44. SCD2 HASH omits `CITY_KY` on `DIM_LOCN`. What happens on the 1008 move?

**Say:** No version open — city change invisible. Facts still join “current” row with wrong city attribute. Classic silent SCD bug. We include parent key in the HASH for that reason.

#### Q45. After rewind to 11 Nov, you forget to replay 12–20. What do consumers see?

**Say:** Gold watermark and data only through 11 Nov (or through whatever backfill finished). Freshness G11 fails on later scheduled days until catch-up. Business thinks “pipeline green historically” but mart is stale.

#### Q46. Can MERGE `FCT_SALES` resurrect a line you intended to delete from the source?

**Say:** Yes if you only ship a file without that line but don’t delete the fact grain for the day. Our day is file-replace at Bronze + MERGE updates/inserts survivors; **lines removed from source are not automatically deleted from FCT** unless we add anti-join delete. **Limitation / extreme interview point.**

#### Q47. How do you stop PII (email/phone) from spreading?

**Say:** Today member attributes flow STG→TMP_CUSTOMER→DIM_CUSTOMER for the demo. Production: tokenize/hash in Silver, column-level masking in Snowflake, separate PII vault, minimize Gold attributes. Ethical + compliance gap to acknowledge.

#### Q48. Fernet key rotated after connections imported. What breaks?

**Say:** Existing encrypted Connections won’t decrypt. Documented “do not change lightly.” Recovery: re-enter connections or restore key.

#### Q49. Design a zero-downtime schema change to add a Bronze column.

**Say:** Add nullable column via additive DDL (not OR REPLACE); extend COPY select list; extend G2 contract; backfill nulls; update Silver cast. Never recreate STG with OR REPLACE in this project.

#### Q50. Prove idempotency mathematically for latest-day Clear.

**Say:** Let S be Snowflake state after first green run of day D. Bronze DELETE+COPY, Silver DELETE+insert/MERGE, Gold MERGE/soft-close same-day UPDATE paths are written so a second apply yields S′ with equal business fingerprints (`idem_day_fingerprint` counts/nets; SCD version counts unchanged). We showed before/after screenshots for 20 Nov.

[← B3](#b3-business-logic--product) · [↑ B top](#b-presentation--demo-qa-bank) · [Next → B5](#b5-ethics-responsibility--trust)

---

### B5. Ethics, responsibility & trust

#### Q51. Is generating fake customer emails/phones ethical for a demo?

**Say:** Synthetic data is fine for learning; label it clearly as fake; never use real customer extracts in screenshots/git. Our generator creates synthetic members.

#### Q52. Screenshots and credentials?

**Say:** Redact Snowflake account identifiers and any secrets before publishing evidence. Connections never appear in repo.

#### Q53. Quarantine still stores full `RAW_RECORD`. Is that OK?

**Say:** Needed for audit, but it retains PII/payload. Production: encrypt at rest, restrict AUDIT roles, retention TTL, hash sensitive fields in the VARIANT.

#### Q54. Who is accountable when G11 passes but a business KPI looks wrong?

**Say:** G11 proves pipeline accounting identity, not that source POS is correct. Bad source with consistent rejects still “passes.” Ownership: source systems for capture; data eng for transformation integrity; analytics for metric definitions.

#### Q55. Should alerts only go to task logs?

**Say:** No for production — on-call won’t see them. We log G6b/G7 as ALERT for the demo; production needs Slack/email/PagerDuty. Stated limitation.

#### Q56. Planted defects in a shared Snowflake account — any risk?

**Say:** Use a dedicated demo database/role; don’t plant defects in production warehouses; document that data is intentional test dirt so analysts don’t treat it as real loss.

#### Q57. How do you avoid training the business to ignore fails?

**Say:** Separate REJECT (row) from FAIL (run). Don’t soft-fail structural gates. Keep recon mandatory before watermark advance.

#### Q58. Open-source / resume portfolio: what must never ship?

**Say:** `.env`, private keys, Fernet key, connection exports, unredacted account URLs, real customer files. Keep `secrets/` gitignored; Variable JSON without secrets only.

[← B4](#b4-hard--extreme) · [↑ B top](#b-presentation--demo-qa-bank) · [Next → B6](#b6-same-problem-multiple-designs--why-we-chose-ours)

---

### B6. Same problem, multiple designs — why we chose ours

#### Problem: Idempotent daily Bronze load

| Option | Pros | Cons | Our choice |
|---|---|---|---|
| DELETE day + COPY FORCE | Simple, clear | Two statements | **Yes** |
| TRUNCATE STG + full history reload | Easy | Destroys multi-day Bronze | No |
| COPY without FORCE | Simple | Rerun loads 0 after history hit | No |
| Streams + Tasks | Very Snowflake-native | Different orchestration story | Out of scope |

#### Problem: Bad rows

| Option                      | Pros                   | Cons                  | Our choice                  |
| --------------------------- | ---------------------- | --------------------- | --------------------------- |
| Quarantine table + continue | Auditable; recon works | Must enforce identity | **Yes (**`C_REJ_TABLE`**)** |
| Fail entire run             | Strict                 | Fragile retail days   | Only for structural gates   |
| Silent drop                 | Convenient             | Lies                  | Never                       |
| Dead-letter queue external  | Scalable               | More moving parts     | Future prod                 |

#### Problem: Dimension history

| Option | Pros | Cons | Our choice |
|---|---|---|---|
| SCD2 | Full history | Complexity / rewind | **Structural attrs** |
| SCD1 | Simple | No history | **Customer; item desc** |
| SCD3 (previous-value columns) | Limited history | Awkward | No |
| Snapshot every day | Easy query-as-of | Storage heavy | Not chosen |

#### Problem: Multi-day history

| Option | Pros | Cons | Our choice |
|---|---|---|---|
| Airflow 3 backfill, 1 day/run | Clear semantics; matches schedule | Many runs | **Yes** |
| One DAG run with 5 TaskGroups | One click | Breaks day-scoped rewind/SCD mental model | Rejected (Option 1 in lessons) |
| catchup=True from start_date | Automatic | Surprise load storms | catchup False |

#### Problem: Past-day correction

| Option | Pros | Cons | Our choice |
|---|---|---|---|
| Gold rewind + forward replay | Correct history | Operability cost | **Yes** |
| Rebuild Gold from Bronze entirely | Clean | Expensive / slow | Possible nuke option |
| In-place patch facts only | Fast | Breaks SCD/inventory consistency | Unsafe |
| Ignore history | — | Wrong | No |

#### Problem: Arrival check (G1)

| Option | Pros | Cons | Our choice |
|---|---|---|---|
| FileSensor | Explicit, teachable | Polling | **Yes** |
| Asset / Dataset scheduling | Modern Airflow | Different demo arc | Not primary |
| External event (S3 notify) | Prod-like | Needs cloud stage | Limitation today |

#### Problem: Config vs hardcoding

| Option | Pros | Cons | Our choice |
|---|---|---|---|
| Connection + Variable + SQL templates | Portable; secret-safe | Indirection | **Yes** |
| Hardcoded account/db in DAG | Fast demo | Fails review / security | Forbidden by tests |

[← B5](#b5-ethics-responsibility--trust) · [↑ B top](#b-presentation--demo-qa-bank) · [Next → B7](#b7-limitations-of-this-pipeline-say-these-out-loud)

---

### B7. Limitations of this pipeline (say these out loud)

Be proactive — interviewers trust people who name limits.

1. **Demo scale** — ~800 sales lines/day; not load-tested for peak retail volume, warehouse sizing, or SLA.
2. **Sources generated in-DAG** — not a real upstream POS/OMS; sensors watch files we ourselves wrote.
3. **Internal stage only** — no S3/GCS external stage, no cross-cloud landing, no object-store lifecycle.
4. **Single-threaded days** — `max_active_runs=1` limits throughput; correct but not horizontal.
5. **Past-day fix is operationally heavy** — rewind + ordered replay; easy to misuse with a naive Clear.
6. **Alerts are logs only** — no ticket/Slack/PagerDuty integration (`SMTP_CONN_ID` unused).
7. `C_BATCH_LOG` **best-effort** — telemetry can fail silently without failing the run.
8. **Removed source lines not deleted from FCT** — MERGE upserts survivors; no systematic “file is full replace of fact grain” delete.
9. **PII in clear in AUDIT/Gold paths** — demo synthetic, not production privacy engineering.
10. **G2 is column count, not schema names for inventory** — positional file can swap meanings and still pass G2.
11. **No incremental CDC** — daily files / day partitions, not row-level change streams.
12. **No multi-region / DR story** — single Snowflake account assumption.
13. **UI timezone footgun** — logical dates confuse unless UTC disciplined.
14. **DIM_DAY seed departure / Silver not Parquet** — intentional vs some reference diagrams; know them.
15. **Partial layer replay not first-class** — usually full day path Bronze→Gold.

**Closing line:** “This is a teaching-and-evidence grade medallion with production *patterns* (idempotency, quarantine, SCD2, recon, rewind). It is not a production operations platform yet — and these are the gaps I’d close next.”

[← B6](#b6-same-problem-multiple-designs--why-we-chose-ours) · [↑ B top](#b-presentation--demo-qa-bank) · [Next → B8](#b8-rapid-fire--one-sentence-answers)

---

### B8. Rapid fire — one-sentence answers

| Q | One-sentence answer |
|---|---|
| Bronze promise? | Land as-is with lineage; no business rules. |
| Silver promise? | Typed, deduped; bad rows quarantined, not silent. |
| Gold promise? | Star schema with SCD rules and resolvable keys. |
| Reject vs fail? | Row dirt rejects; structural/total integrity fails. |
| Why identity assert? | STG = TMP + rejects or we lied in Silver. |
| Why parents-first dims? | Child needs current parent surrogate keys. |
| Why UTC in UI? | So logical date equals business date. |
| Why pause the DAG? | Stop tomorrow’s automatic scheduled run. |
| What is `GOLD_REWOUND_FROM`? | Audit param naming the high-water we rewound from. |
| Why tests without Snowflake? | Catch wiring/registry/hardcoding before cloud cost. |
| What does G8 protect? | Truncated/incomplete inventory relative to prior day. |
| What does G10 protect? | Overlapping price periods for same item/store. |
| What does G12 use? | Variable `outlier_rules` thresholds. |
| Why sequences in Gold? | Surrogate keys independent of natural ids. |
| Why `split_statements=True`? | Multi-statement SQL files must all run. |
| What’s in `RAW_RECORD`? | Full rejected row as VARIANT for audit. |
| Latest day Clear safe? | Yes — designed idempotent; no rewind. |
| Old day Clear safe? | Only via rewind/backfill path. |
| Why archive landing? | Clear landing; keep local copy under archive/ds. |
| Biggest ethical risk? | Publishing secrets or real PII in evidence/git. |

---

### B9. “How did you handle X?” story cards (demo narrative)

Use these as spoken stories while clicking the UI / Snowsight.

#### Story: Fresh start

**Ask yourself:** How do you rebuild from empty?
**Handle:** Drop schemas → `setup_platform` recreates IF NOT EXISTS → offline tests → unpause/backfill.
**Wrong way:** CREATE OR REPLACE tables every run (wipes history).

#### Story: Five-day history

**Handle:** Backfill 10–14 with `max_active_runs=1`; each day one defect class; show rejects + recon 5/5 + SCD2/SCD1.
**Wrong way:** catchup storm or parallel days.

#### Story: Idempotent rerun

**Handle:** Clear latest green run only; compare fingerprint/layer counts; SCD versions unchanged; `C_BATCH_LOG` try 1 and 2.
**Wrong way:** Clear a mid-history day to “test rerun.”

#### Story: One bad day (12 Nov)

**Handle:** Backfill 12→14 reprocess; show rewind log + `GOLD_REWOUND_FROM`; Clear 20 Nov to catch up; recon still PASS.
**Wrong way:** Clear 12 Nov alone while 20 Nov Gold exists.

#### Story: Binder / logging bug

**Handle:** Avoided `%(name)s` in SQL comments after KeyError; logging fixed without failing loads.
**Lesson:** Callbacks must be paranoid; SQL binders scan comments.

#### Story: Timezone bug

**Handle:** Set UI UTC; document local offset trap.
**Lesson:** Logical date ≠ wall-clock date string in another TZ.

---

### B10. Questions you should ask *them* (shows seniority)

1. What is the source SLA and late-arrival policy for POS files?
2. Who owns quarantine triage — data eng or merchandising ops?
3. What is the retention period for `C_REJ_TABLE` and screenshots with PII?
4. Do we need as-of-join facts to dimension versions by sale date, or load-time current only?
5. What is the RPO/RTO if Snowflake region fails?
6. Should orphan threshold fail the day or only alert above 1%?
7. Are we allowed positional CSVs in production, or is Avro/Parquet mandatory?

---

## 19. Reporting guide — what is built and what is not



This is the status of the Power BI work as saved in `report/Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip` on **1 Dec 2026**. It is a **file inventory** read from the `.pbip` (TMDL + visual JSON), not a claim that every visual was clicked in Desktop in this session, and not a fresh Snowsight total.

**Short status + guides:** [`report_guide.md`](report_guide.md) (Report 1) and [`report2_guide.md`](report2_guide.md) (Report 2). Report 1 Pages 1–2 and Report 2 (all 3 pages: Item Performance Distribution, Quarterly Distribution, hidden Item Sales Detail) are built. Report 1 Challenge page is not.

**Number to match, recorded in the guide, not re-queried here:** `MEDALLION_HIST_DB.GOLD.FCT_SALES` Net Sales **40,588,605.49**.

### How to use §19

| You want… | Read |
|---|---|
| Warehouse ↔ report wiring | §19.1 |
| Tables, relationships, hierarchies, calendar | §19.2 |
| Every measure: on canvas / in model only / missing | §19.3 |
| Page 1 visual inventory | §19.4 |
| Page 2 visual inventory | §19.5 |
| Report 2 and practice pages | §19.6 |
| Requirement checklist (built / partial / not) | §19.7 |
| Known defects in the saved file | §19.8 |
| Recommended build order | §19.9 |
| Verification without guessing | §19.10 |
| Measure encyclopedia (purpose of each) | §19.11 |
| Slicer and interaction rules | §19.12 |
| Data readiness vs report readiness | §19.13 |
| Demo script for the two pages | §19.14 |
| What the brief asked vs what shipped | §19.15 |

---

### 19.1 How the report sits on the warehouse

```
MEDALLION_HIST_DB.GOLD
  DIM_DEPARTMENT → DIM_CATEGORY → DIM_SUBCATEGORY → DIM_ITEM     (folded in Power Query)
  DIM_DIVISION → DIM_REGION → DIM_CITY → DIM_LOCN                (folded in Power Query)
  DIM_DAY, DIM_CUSTOMER, FCT_SALES, FCT_INVENTORY                (loaded)
        │
        ▼
report/Sammit_Poudyal_Sales_Performance_Dashboard  (Import mode, theme Fluent2-CY26SU10)
  Page 1  QTD Trading Dashboard
  Page 2  Running Total
  (Challenge page — not created yet)
```

| Fact                                    | What the file shows                                                                                                                                                          |
| --------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Project                                 | `report/Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip` plus `Report.Report` and `Report.SemanticModel`                                                              |
| Server                                  | `kflgvnl-hwb40045.snowflakecomputing.com`, warehouse `MEDALLION_WH` (same host as Report 2; old trial account retired)                                                       |
| Database                                | Hardcoded `MEDALLION_HIST_DB` in every M partition. **No** `pDatabase` **parameter**                                                                                         |
| Auth (Desktop)                          | `PBI_READER` / `PBI_READER_ROLE` (password / `LEGACY_SERVICE`)                                                                                                               |
| Mode                                    | **Import** (not DirectQuery). Charts work offline until Refresh                                                                                                              |
| Pages                                   | Two built. Order: QTD Trading Dashboard (`cc754cef1cf1de611fa3`), then Running Total (`784005914c920fb88160`). Canvas 1920×1080, background `#FAF7F2`. Challenge not started |
| Theme                                   | Fluent2-CY26SU10                                                                                                                                                             |
| Not imported                            | `FCT_PRICE`, `AGG_DAILY_ITEM_LOCN_SALES`, `VW_DAILY_ITEM_LOCN_SALES`                                                                                                         |
| Not created in Snowflake for the report | `VW_SALES_REPORT`, `AGG_DAILY_LOCN_SALES`, `VW_ITEM_QUARTER_BAND`, ISO/`PY_DAY_KY` columns on `DIM_DAY`                                                                      |

The six parent dimensions are **M expressions** (`expressions.tmdl`: `DIM_DEPARTMENT`, `DIM_CATEGORY`, `DIM_SUBCATEGORY`, `DIM_DIVISION`, `DIM_REGION`, `DIM_CITY`). They are not model tables. `DIM_ITEM` left-joins them and then drops `SUBCATEGORY_KY` / `CATEGORY_KY` / `DEPARTMENT_KY`. `DIM_LOCN` does the same for city → region → division and drops those keys. That is the star fold. It is done.

**Why Import + fold (say this in a demo):** Gold keeps a snowflake so SCD2 history lives at each hierarchy level and each sale is stamped with the correct `ITEM_KY` / `LOCN_KY`. Power BI wants flat columns on Item and Location so slicers are simple. Folding in Power Query copies Gold; it does not change Snowflake.

---

### 19.2 Model — made

**Loaded tables:** `DIM_DAY`, `DIM_ITEM`, `DIM_LOCN`, `DIM_CUSTOMER`, `FCT_SALES`, `FCT_INVENTORY`, calculated `Slicer Quarter`, measure table `_Measures`.

**Relationships that the report should use** (all many-to-one, facts on the many side):

| From | To | Grain note |
|---|---|---|
| `FCT_SALES.DAY_KY` | `DIM_DAY.DAY_KY` | Transaction calendar |
| `FCT_SALES.ITEM_KY` | `DIM_ITEM.ITEM_KY` | SCD2 version at sale time |
| `FCT_SALES.LOCN_KY` | `DIM_LOCN.LOCN_KY` | SCD2 version at sale time |
| `FCT_SALES.CUSTOMER_KY` | `DIM_CUSTOMER.CUSTOMER_KY` | Loaded; unused on canvas |
| `FCT_INVENTORY.ITEM_KY` | `DIM_ITEM.ITEM_KY` | Loaded; unused on canvas |
| `FCT_INVENTORY.LOCN_KY` | `DIM_LOCN.LOCN_KY` | Loaded; unused on canvas |
| `FCT_INVENTORY.SNAPSHOT_DT` | `DIM_DAY.CALENDAR_DT` | Date join, not `DAY_KY` |

`Slicer Quarter` has **no** relationship. That is required. If a line is drawn to `DIM_DAY`, Table B cannot show the previous quarters.

**Also present, and not part of the star:** a hidden `LocalDateTable_`* for many date and timestamp columns (`SALE_DT`, `INSERT_TS`, `UPDATE_TS`, SCD effective dates, and so on). Auto date/time is still on. Trading visuals use `DIM_DAY` and the measures, so those hidden tables are not the report’s calendar. They are leftover model weight. Do not build a visual on them.

**Hierarchies (drill paths, not joins):**

| Table | Hierarchy | Levels |
|---|---|---|
| `DIM_ITEM` | Product | Department → Category → Subcategory → Item name |
| `DIM_LOCN` | Location | Division → Region → City → Location name |
| `DIM_DAY` | Calendar | Year → Quarter number → Month name → Date |
| `DIM_DAY` | Trading Calendar | Year Quarter → Month Label → Week Label → Date |

**Calendar columns on** `DIM_DAY` **(DAX, not warehouse columns):** `Year Quarter` (`YEAR & " Q" & QUARTER`), `Year Quarter Sort`, `Month Label`, `Month Sort`, `Week Label`, `Week Sort`, `Quarter Start`, `Quarter End`, `Day Of Quarter` (day index inside the quarter, 1-based). Sort-by is set on the label columns.

`Slicer Quarter` is a **dynamic** calculated table (no hard-coded quarter):

```DAX
VAR _lastSale  = CALCULATE ( MAX ( FCT_SALES[SALE_DT] ) )
VAR _lastQSort = CALCULATE ( MAX ( DIM_DAY[Year Quarter Sort] ), TREATAS ( { _lastSale }, DIM_DAY[CALENDAR_DT] ) )
RETURN
    SUMMARIZE (
        FILTER ( DIM_DAY, DIM_DAY[Year Quarter Sort] <= _lastQSort ),
        DIM_DAY[Year Quarter],
        DIM_DAY[Year Quarter Sort]
    )
```

The dropdown stops at the quarter of the last sale date (today 2026 Q4), so later seed quarters (the calendar runs into 2027) stay out, and new quarters appear automatically after refresh. Full line-by-line explanation: `report_details.md` §5.3. `Year Quarter` is sorted by `Year Quarter Sort`. The Page 1/2 Quarter slicers are **strict single-select** with default **2026 Q4** (synced). Whatever quarter is selected when Desktop **Save**s becomes the open default — leave 2026 Q4.

**Name mapping used by the slicers** (same as the brief):

| Brief | Column |
|---|---|
| Region | `DIM_LOCN[DIVISION_NM]` |
| District | `DIM_LOCN[REGION_NM]` |
| Location Type | `DIM_LOCN[LOCN_TYPE]` |
| Department | `DIM_ITEM[DEPARTMENT_NM]` |
| Class | `DIM_ITEM[CATEGORY_NM]` |
| Quarter | `Slicer Quarter[Year Quarter]` (disconnected) |

Count stores with `LOCN_ID` and items with `ITEM_ID`. The measures that do this (`Active Locations`) use `LOCN_ID`. No visual displays that measure yet.

**Columns present on folded** `DIM_ITEM` **that Report 2 needs:** `SIZE_NM`, `COLOUR_NM` (and hierarchy names). They are in the model. Nothing charts them yet.

---

### 19.3 Measures — three buckets

PY for the trading set is **date − 364**, not `SAMEPERIODLASTYEAR`. The pattern in `PY Net Sales` (and the twins) is:

1. Keep only selected dates that are `<= [Last Sale Date]` so a partial quarter compares head-to-head.
2. Shift those dates by −364 and `TREATAS` them onto `DIM_DAY[CALENDAR_DT]` with `REMOVEFILTERS ( DIM_DAY )`.
3. If the current-year window starts before `[First Sale Date] + 364`, return blank rather than a fake zero.

`Last Sale Date` and `First Sale Date` ignore filters (`REMOVEFILTERS ()`), so “today” for the report is the latest sale in the whole model, not the slicer selection.

Running totals do **not** use a visual total. `RT Net Sales` reads the selected `Slicer Quarter`, takes `MAX ( Day Of Quarter )` in the current filter, and sums that quarter’s days from day 1 through that day — and returns blank when that calendar date is after the last sale. `RT PY Net Sales` is the same window on `[PY Net Sales]`.

**YoY blank rule (all level YoY measures):** `YoY * = CY − PY` returns **blank when PY is blank** (not CY − 0). First-year windows (all of **2023**) therefore show blank YoY / YoY %, not fake negatives.

#### On a visual (built and placed)

| Measure | Where |
|---|---|
| `Net Sales`, `PY Net Sales`, `YoY Net Sales`, `YoY % Net Sales` | Page 1 matrix A and matrix B (YoY / YoY % have green/red CF on all hierarchy levels + totals) |
| `Units`, `Transactioncount`, `ABV`, `Discount %` | Both Page 1 matrices |
| `Net Sales Sel`, `Units Sel`, `Transactioncount Sel`, `ABV Sel`, `Discount % Sel` | Page 1 KPI card **values** (`TREATAS` from `Slicer Quarter` → `DIM_DAY[Year Quarter]`) |
| `YoY Label Net Sales` / `Units` / `Transactioncount` / `ABV` | Card callouts → `▲ 6.40% YoY` (green/red fx) |
| `YoY Label Discount %` | Discount card callout → `▲ 1.20 pts YoY` (**points**, inverted colours) |
| `YoY % * Sel` / `YoY Discount % Sel` | Feed the YoY Label measures (not shown as bare numbers on cards) |
| `Header Subtitle` | Page 1 header. Dates = calendar quarter min/max on `DIM_DAY` (e.g. 2026 Q4 → 2026-10-01 – 2026-12-31 even if sales end 2026-11-24) |
| `Is Selected Quarter` | Visual filter = 1 on matrix A and both Page 2 **tables** only — **not** on cards, **not** on Day-of-Quarter lines |
| `Is Prior Two Quarters` | Visual filter = 1 on matrix B only |
| `RT Net Sales`, `RT PY Net Sales`, `YoY RT Net Sales`, `YoY % RT Net Sales` | Page 2 Net Sales line + table |
| `RT Units`, `RT PY Units`, `YoY RT Units`, `YoY % RT Units` | Page 2 Units line + table |

`Selected Quarter Label`, `Selected Quarter Dates`, `First Sale Date`, and `Last Sale Date` are used inside other measures. They do not need their own tile.

#### In the model, not on any visual

These formulas are saved in `_Measures`. Nothing on either page displays them.

| Measure | What it is | Why it is sitting unused |
|---|---|---|
| `LFL Net Sales`, `LFL PY Net Sales`, `LFL YoY %` | Net sales of `LOCN_ID`s with Net Sales > 0 in both the current filter and its PY | Challenge Part A — place on Challenge page (`report_guide.md` §5) |
| `Contribution %` | Net Sales ÷ Net Sales with item and location filters removed | No matrix column |
| `Active Locations` | Distinct `LOCN_ID` with Net Sales ≠ 0 | Feeds `Sales per Location` |
| `ASP` | Net Sales ÷ Units | No visual |
| `Sales per Location` | Net Sales ÷ Active Locations | No visual (different formula from ASP) |
| `Gross Sales`, `Discount` | Sum of `SALES_AMT` / `DISCOUNT_AMT` | Feed `Discount %` only |
| `PY Discount %` | Prior-year discount rate | Feeds `YoY Discount %` |
| `UPT`, `PY UPT`, `YoY UPT`, `YoY % UPT` | Units per transaction | No visual |
| `PY Units`, `YoY Units`, `PY Transactioncount`, `YoY Transactioncount`, `PY ABV`, `YoY ABV` | Level (not percent) prior-year twins | Cards show labels built from the percent / pts Sel measures |

#### Not written at all

| Missing piece | Where it was asked for |
|---|---|
| Any inventory measure (on hand, reserved, in transit, stock cover) | Guide Part D. `FCT_INVENTORY` is loaded and related. No measure sums it |
| Any customer measure | `DIM_CUSTOMER` is loaded and related to `FCT_SALES`. No page uses it |
| Performance band (A/B/C/D by cumulative Net Sales share) | Report 2 brief. Research said keep it in DAX, dynamic, grouped by `ITEM_ID` |
| “Band moved” flag from first to last of the last four quarters | Report 2 |
| Discount penetration (Net Sales where `DISCOUNT_AMT > 0` ÷ Net Sales) | Report 2 |
| Top N departments + an “Other” row, what-if for N | Challenge Part B — `report_guide.md` §5 |
| Field parameter with a constant “Total” | Research note, for a dimension switch |
| Count vs % toggle, bookmarks, reset beyond the clear button, drill-through page | Research note |
| `PY_DAY_KY` / ISO columns stored on `DIM_DAY` in Snowflake | Research note. The model uses DAX `Year Quarter` and date − 364 instead. ISO week 53 of 2026 (28 Dec 2026–3 Jan 2027) still has no partner; the blank-PY guard covers a window that starts before history, not that specific week by name |

---

### 19.4 Page 1 — QTD Trading Dashboard (made)

Display name in `page.json`: **QTD Trading Dashboard**. Page id `cc754cef1cf1de611fa3`.

| Visual | What it shows | Status |
|---|---|---|
| Image | Logo (`logo6584186787529888.png`) | Made |
| Text / shapes | Header band on `#FAF7F2` | Made |
| Card | `Header Subtitle` → “Quarter to date \| Selected quarter: … \| start – end” | Made |
| Slicers (6) | Quarter (`Slicer Quarter`), Region, District, Location Type, Department, Class. Dropdown-style titles are set | Made |
| Button | “Clear all slicers” | Made |
| Cards (5) | Values = `… Sel` / `Discount % Sel`. Callouts = `YoY Label …` (Discount uses **pts**). **No** `Is Selected Quarter` filter on cards (Sel/TREATAS handles the quarter) | Made |
| Matrix A | Title **Table - Current Quarter (Quarter → Month → Week)**. Rows: `Year Quarter`, `Month Label`, `Week Label`. Values: Net Sales, PY Net Sales, YoY Net Sales, YoY % Net Sales, Units, Transaction count, ABV, Discount %. Filter `Is Selected Quarter = 1`. YoY / YoY % CF green/red on all levels + totals (`matchingOption:0`, `hierarchyMatching:1`) | Made |
| Matrix B | Title **Table - Last 2 Quarters (by Month)**. Rows: `Year Quarter`, `Month Label` (no week). Values: Net Sales, YoY Net Sales, YoY % Net Sales, Units, Transaction count, ABV, Discount %. Filter `Is Prior Two Quarters = 1`. Same YoY CF | Made |
| LFL card / caption | — | **Not made** (Challenge page) |
| Contribution % column | — | **Not made** |
| Conditional colour (green/red) | Cards + both matrices | **Made** (Discount inverted) |
| Footnote measure | — | **Not made** |
| Product/location hierarchy in matrix | Matrix drills time only | By design for Page 1 |

`Is Prior Two Quarters` is 1 when the row’s quarter index is the two quarters **before** the selected quarter, and 0 on the selected quarter itself. Matrix B must not also be filtered to the selected quarter.

**Slicer interactions that are saved:** Quarter, Region, District, Class, and Department are `NoFilter` against the other slicers (the `visualInteractions` block on this page). They stay `DataFilter` into the matrices. That matches the rule “slicers do not filter each other; they do filter the visuals.”

---

### 19.5 Page 2 — Running Total (made, with gaps)

Display name: **Running Total**. Page id `784005914c920fb88160`.

| Visual | What it shows | Status |
|---|---|---|
| Header, logo, “Clear all slicers” | Same family as page 1 | Made |
| Slicers (5) | Quarter, Region, District, Location Type, Department. **No Class slicer** | Partial vs Page 1 |
| Line | **Running Total - Net Sales (CY vs PY)**. Axis `Day Of Quarter`. Values `RT Net Sales`, `RT PY Net Sales` | Made — **no** `Is Selected Quarter` (would blank every point) |
| Line | **Running Total - Units (CY vs PY)**. Axis `Day Of Quarter`. Values `RT Units`, `RT PY Units` | Made — **no** `Is Selected Quarter` |
| Table | **Net Sales - Running Total**. Columns: date, Net Sales, RT Net Sales, RT PY Net Sales, YoY RT Net Sales, YoY % RT Net Sales. Filter `Is Selected Quarter = 1` | Made |
| Table | **Units - Running Total**. Columns: date, Units, RT Units, RT PY Units, YoY RT Units, YoY % RT Units. Filter `Is Selected Quarter = 1` | Made |
| Full-quarter PY comparison line | Demo measure removed | **Not made** (out of scope) |

**Do not** put `Is Selected Quarter = 1` on the Day-of-Quarter lines. That filter needs a quarter on the row; the axis is day index, so every point blanks. RT measures already blank outside the selected quarter and past the last sale date.

Slicer-to-slicer interactions on this page are also `NoFilter`, same idea as page 1.

---

### 19.6 Report 2 (built) and the practice pages (not made)

**Report 2 is built** in `report/Sammit_Poudyal_Item_Location_Distribution/Report2.pbip` (`Report2.Report` + `Report2.SemanticModel`), reusing the HIST Gold star model from Report 1. Build guide and DAX source: [`report2_guide.md`](report2_guide.md).

**Report 2 model additions:**

- Helper / disconnected tables: `Slicer Period` (Year, Quarter, Quarter No, Year Quarter, capped at 2026 Q4), `Band` (A/B/C/D + Label + Sort + Link=1), `Band Link` (1-row bridge between `Band` and `FCT_SALES` so Desktop allows `Band` and `DIM_ITEM` on the same visual without filtering sales), `Band Metric`, `Mode Toggle` (Count / %), `Dimension` (field parameter: Total, Department, Class, Subclass, Size, Colour, Region, District, Location Type).
- Calculated columns: `DIM_DAY[Quarter Index]` (`YEAR_NUM * 4 + QUARTER_NUM`), `DIM_ITEM[Total]` (`"Total"`).
- **54 measures** in `_Measures.tmdl`:
  - **Dynamic ABC engine (**`Band Engine`**,** `Band Value`**):** ranks items by `ITEM_ID` (never `ITEM_KY` — SCD2 splits items) inside the active filter context (80% A, next 15% B, last 5% C, ≤ 0 D). Captures `_days = VALUES ( DIM_DAY[DAY_KY] )` and re-applies `TREATAS ( _days, FCT_SALES[DAY_KY] )` after `REMOVEFILTERS ( FCT_SALES )` so every quarter ranks on its own period rather than all-period totals (~15–46 items change band per quarter; ~37 between 2026 Q1 and 2026 Q4).
  - **Band metrics, mix & penetration:** `Items By Band`, `Net Sales By Band`, `Units By Band`, `Discounted Net Sales By Band`, `Detail Rows`, `Band Code (Item)`, `Items All Bands`, `Sales Mix %`, `Units Mix %`, `Sales Mix % Band A`, `Discount Penetration By Band`, `Discount Penetration`.
  - **Count / % toggle:** `Is Percent Mode`, `Band Items Value`, `Cell A`–`Cell D`, `Cell Total` (dynamic format `IF ( [Is Percent Mode], "0.0%", "#,0" )`).
  - **4-quarter migration & conditional colours:** `Is Last 4 Quarters`, `Last Q Idx`, `First Q Idx`, `First Q Label`, `Band Code First Q`, `Band Code Last Q`, `Band From`, `Band To`, `Band Moved`, `Band Move Direction`, `Move Font Color` (`#2E7D32` / `#C62828`), `Move Fill Color` (`#E3F2E5` / `#FBE4E4`), `Moved Title`, `Selected Quarter Title`.
  - **Drill-through detail:** `Item Band (Detail)`, `Detail Line In Scope` (both guarded with `ISEMPTY ( FCT_SALES )` to avoid Cartesian blowup, and clearing only specific `FCT_SALES` line columns + `ITEM_DESC` / `LOCN_NM` so `DIM_ITEM[ITEM_ID]` stays intact), `Filter Summary` (Quarter, Band, Department, Class, Subclass, Size, Colour, Region, District, Location, Location Type), plus dynamic titles (`Page 1 Title`, `Page 2 Title`, `Page 3 Title`, `Clustered Title`, `Table Title`).

**Report 2 pages & bookmarks:**

| Page / Bookmark | State | What is on it |
|---|---|---|
| **Item Performance Distribution** (Page 1) | **Built** | Year, Quarter, Department, Subclass, Region, Location Type slicers; `Dimension` tiles; Count/%; **By Dimension** / **Drill path** bookmarks (overlapping clustered columns: Dimension chart vs `Product` hierarchy chart; flat Table on Dimension); Stacked Bar (Sales Mix % + Discount Penetration); **Reset filters** (`Reset - Page 1`, Data + Display On); Persist hierarchy level Off |
| **Quarterly Distribution** (Page 2, 30 visuals) | **Built** | Synced Year, Quarter, Department, Region, Location Type, Count/% slicers; **Reset filters** button (`Reset – Page 2`); 100% Stacked Column (Last 4 Quarters); Selected Quarter table (Band, Items, % Items, Net Sales, Mix %); Last 4 Quarters table; Moved Items table (`Band Moved = 1`, `Item ID` key kept, Field-value font + fill conditional formatting on `To`) |
| **Item Sales Detail** (Hidden drill-through, 23 visuals) | **Built** | `HiddenInViewMode`, `Drillthrough` binding on 12 fields with **Keep all filters** ON; **Back** button; `Filter Summary` card; `Records` card (`Detail Rows`, title = `Records`); transaction-line table (`SALE_DT` ungrouped, `LINE_NUM` Don't summarize, `Detail Line In Scope = 1`, `Item Band (Detail)`) |
| **Bookmarks** | **Built** | `Reset - Page 1` (Data + Display On — restores By Dimension layout), `Reset – Page 2`, `View - Dimension`, `View - Hierarchy` (Display On) |

**Practice pages and extras — still not made:**

| Practice / challenge need | Data ready? | Report ready? |
|---|---|---|
| Like-for-like tile (Report 1 Challenge Part A) | Measures exist in Report 1 | Not placed yet (`report_guide.md` §5) |
| Top N + Other (Report 1 Challenge Part B) | Not started | Not built |
| Inventory proof page | `FCT_INVENTORY` is in both models | No measures, no page |
| Customer proof page | `DIM_CUSTOMER` is in both models | No page |
| Report 2 optional “More filters” overlay panel | Filters live in the Filters pane | Optional on-canvas overlay (§12.2) skipped |

Do not drop `FCT_INVENTORY` or `DIM_CUSTOMER` to “clean up” either report. They are the unused half of the star, kept for those pages.

---

### 19.7 Requirement checklist (built / partial / not built)

| Requirement | Status | Evidence |
|---|---|---|
| Import from HIST Gold, not the live DB | **Built** | M queries name `MEDALLION_HIST_DB` |
| Switch database with one parameter | **Not built** | No `pDatabase`. A database change means editing every partition and every expression |
| Fold snowflake dims into a star | **Built** | Merges in `DIM_ITEM` and `DIM_LOCN`; parents are expressions |
| Seven fact relationships | **Built** | `relationships.tmdl` (star edges; auto date tables are extra) |
| Disconnected quarter slicer | **Built** | `Slicer Quarter`, no relationship, capped at 2026 Q4 |
| Transaction date, not load timestamp | **Built** for sales (`DAY_KY` → `DIM_DAY`). Inventory uses `SNAPSHOT_DT` → `CALENDAR_DT` |
| PY = date − 364, head-to-head to last sale | **Built** in the PY measures |
| QTD page: 6 slicers, 5 KPI cards, current-quarter matrix, prior-two-quarters matrix | **Built** | §19.4 |
| Slicers do not filter each other | **Built** | `visualInteractions` type `NoFilter` on both pages |
| Running-total page: two lines and two tables | **Built** | §19.5 |
| Running-total lines vs selected quarter | **Built** (by design) | Tables use `Is Selected Quarter`; lines must **not** (Day Of Quarter axis) |
| Class slicer on both pages | **Partial** | Page 1 yes, Page 2 no |
| YoY up = green, down = red; Discount % inverted (pts) | **Built** | Cards + Page 1 matrices (incl. totals) |
| LFL cards | **Partial** | DAX yes; Challenge page not started |
| Top N + Other | **Not built** | Challenge Part B |
| Contribution %, ASP, UPT, Gross, Lines | **Partial** | DAX yes, canvas no |
| Inventory and customer pages | **Not built** | Tables loaded only |
| Report 2 bands, penetration, colour/size views | **Built** | `Report2.pbip` (54 measures, dynamic ABC by `ITEM_ID`, Page 1 + Page 2) |
| Drill-through, bookmarks, field parameters, drill up/down | **Built** | `Report2.pbip` (`Dimension` field parameter, Page 1 drillable Matrix, Reset bookmarks, hidden `Item Sales Detail` drill-through) |
| `FCT_PRICE` and the aggregate in the model | **Not built** | Left out on purpose in the guide. Still out |
| Published to a workspace / app | **Not in this repo** | Desktop project only |

---

### 19.8 Behaviour quirks and leftover hygiene (not blocking)

These are **not** build blockers for Challenge. See also `report_guide.md` §4.

1. **Discount YoY is points by design.** Cards show `YoY Label Discount %` → `pts YoY` from `YoY Discount %` (CY% − PY%). Other cards use ratio YoY %. Matrices show `Discount %` level only (no Discount YoY column) — intentional.
2. **Click Current Quarter row → Last 2 Quarters empties (and reverse).** Disjoint date windows + default Filter interaction. Expected.
3. **Department + unrelated Class → blank page.** Slicers do not filter each other (brief). Expected.
4. **Page 2 has no Class slicer.** Optional parity with Page 1.
5. **Auto date tables are still generated.** Hidden; trading uses `DIM_DAY`. Turning auto date/time off stops new ones. Do not delete `DIM_DAY`.
6. **Desktop Save overwrites slicer default.** Leave Quarter on **2026 Q4** before Save. Close Desktop before agent edits to the `.pbip`.

---

### 19.9 What to build next, in this order

1. **Report 1 Challenge page** — follow [`report_guide.md`](report_guide.md) §5 in order: Part A (LFL cards + Region matrix + caption), then Part B (Top N + Other).
2. Add `Contribution %` to Report 1 matrix A only if the brief still wants share of total.
3. Inventory page from `FCT_INVENTORY` (semi-additive stock measures: sum over item and location, not over days) and Customer page from `DIM_CUSTOMER`.
4. Optional hygiene: Class slicer on Report 1 Page 2, `pDatabase` parameter, turn off auto date/time, publish to a workspace if the course requires it.

---

### 19.10 How to check the report without guessing

In Snowsight, on `MEDALLION_HIST_DB`:

```sql
SELECT MIN(SALE_DT), MAX(SALE_DT), COUNT(*), ROUND(SUM(NET_SALES_AMT), 2)
FROM GOLD.FCT_SALES;
```

With Quarter **cleared** conceptually, `Net Sales Sel` equals the HIST grand total (~40,588,605.49). With **strict single-select** the UI always has one quarter — use Snowsight + a selected quarter’s matrix total to verify cards.

Then, with one quarter selected (default **2026 Q4**):

| Check | Pass looks like |
|---|---|
| Five KPI cards | `… Sel` values match matrix A quarter total; YoY labels show ▲/▼ text |
| Discount card | Callout ends in **pts YoY** (not %) |
| Matrix A | That quarter, months, weeks. YoY columns green/red on leaves **and** totals |
| Matrix B | The two previous quarters, not the selected one |
| Other slicers | Changing Region does not empty the Department slicer |
| Page 2 lines | One point per day-of-quarter, CY and PY, blank after the last sale date |
| Page 2 tables | Running total at the last day equals the quarter Net Sales / Units cards |
| 2023 Q1 | PY and YoY blank (no 2022 partner), not CY − 0 |
| Header subtitle (2026 Q4) | Dates through **2026-12-31** (calendar), even if sales end 2026-11-24 |
| LFL story (once Challenge placed) | Piedmont headline ↑ / LFL ↓; Great Lakes headline ↓ / LFL ↑ |

LFL and Top N have nothing to click until Challenge (`report_guide.md` §5).

---

### 19.11 Measure encyclopedia — purpose of every saved measure

Use this when someone asks “why does this formula exist?” Measures are listed by role, not alphabetically.

#### Anchors (define “today” and selection)

| Measure | Role |
|---|---|
| `First Sale Date` | Earliest sale in the whole model (`REMOVEFILTERS`). Used by the PY start-of-history guard |
| `Last Sale Date` | Latest sale in the whole model. Head-to-head PY and RT blanking use this as “today” |
| `Selected Quarter Label` | Text of the quarter chosen on `Slicer Quarter` |
| `Selected Quarter Dates` | Calendar min/max of the selected `Year Quarter` on `DIM_DAY` (not last-sale cut) |
| `Header Subtitle` | Concatenation shown in the page header card |
| `Is Selected Quarter` | 1 when the row’s `Year Quarter` matches the slicer; visual filter for matrix A + Page 2 tables only |
| `Is Prior Two Quarters` | 1 for the two quarters before the selected one; filter for matrix B |

#### Base additive / distinct

| Measure | Formula idea | On canvas? |
|---|---|---|
| `Net Sales` | `SUM ( NET_SALES_AMT )` | Yes (matrices / RT) |
| `Gross Sales` | `SUM ( SALES_AMT )` | No (feeds Discount %) |
| `Discount` | `SUM ( DISCOUNT_AMT )` | No (feeds Discount %) |
| `Units` | `SUM ( SOLD_QTY )` | Yes |
| `Transactioncount` | `DISTINCTCOUNT ( TRANSACTION_ID )` | Yes |
| `Active Locations` | Distinct `LOCN_ID` with Net Sales ≠ 0 | Feeds `Sales per Location` |

#### Ratios

| Measure | Formula idea | On canvas? |
|---|---|---|
| `ABV` | Net Sales ÷ Transactioncount | Yes (via `ABV Sel` on cards) |
| `UPT` | Units ÷ Transactioncount | No |
| `Discount %` | Discount ÷ Gross Sales | Yes (via `Discount % Sel` on cards) |
| `ASP` | Net Sales ÷ Units | No |
| `Sales per Location` | Net Sales ÷ Active Locations | No |
| `Contribution %` | Net Sales ÷ Net Sales with item+location filters removed | No |

#### Sel / label family (cards)

| Measure | Notes |
|---|---|
| `Net Sales Sel`, `Units Sel`, `Transactioncount Sel`, `ABV Sel`, `Discount % Sel` | `TREATAS` selected quarter onto `DIM_DAY` |
| `YoY % * Sel`, `YoY Discount % Sel` | Same pattern; feed labels |
| `YoY Label *` | `▲/▼` + formatted value + `YoY` (Discount: `pts YoY`) |

#### Prior year family (date − 364, head-to-head)

| Measure | Notes |
|---|---|
| `PY Net Sales`, `PY Units`, `PY Transactioncount`, `PY ABV`, `PY UPT`, `PY Discount %` | Same window pattern + first-sale guard |
| `YoY *` | Current − PY; **blank when PY blank** |
| `YoY % *` | YoY ÷ PY (blank when PY blank) |
| `YoY Discount %` | **Point** difference of rates (Discount card / label) |

#### Running total family

| Measure | Notes |
|---|---|
| `RT Net Sales`, `RT Units` | Sum day 1..current day-of-quarter inside selected quarter; blank after last sale |
| `RT PY Net Sales`, `RT PY Units` | Same window on PY measures |
| `YoY RT *`, `YoY % RT *` | Level and percent |

#### Like-for-like family

| Measure | Notes |
|---|---|
| `LFL Net Sales` | Only `LOCN_ID`s with sales in both CY and PY windows |
| `LFL PY Net Sales` | Prior-year side of that set |
| `LFL YoY %` | LFL change ÷ LFL PY |

---

### 19.12 Slicers and interactions — rules that are already encoded

| Rule | How it is encoded | Page 1 | Page 2 |
|---|---|---|---|
| Quarter comes from a disconnected table | `Slicer Quarter` has no relationship | Yes | Yes |
| Slicers do not filter each other | `visualInteractions` → `NoFilter` between slicers | Yes | Yes |
| Slicers filter matrices / cards / tables | Default `DataFilter` into those visuals | Yes | Yes |
| QTD matrices / RT tables ignore other quarters | `Is Selected Quarter = 1` | Matrix A | Tables only |
| KPI cards follow quarter | `… Sel` via `TREATAS` (no `Is Selected Quarter` on cards) | Yes | n/a |
| Prior-two matrix ignores selected quarter | `Is Prior Two Quarters = 1` | Matrix B | n/a |
| Quarter is strict single-select | `strictSingleSelect` + default 2026 Q4 | Yes | Yes (synced) |
| Class available | `DIM_ITEM[CATEGORY_NM]` | Yes | **Missing** |

**Spoken explanation:** “The quarter slicer does not sit on `DIM_DAY`, so Table B can still show the previous two quarters while the KPI cards stay on the selected quarter via Sel/TREATAS. Edit interactions keep Region from emptying Department.”

---

### 19.13 Data readiness vs report readiness

This table separates “the warehouse / model can support it” from “a user can click it.”

| Capability | Data / model | Canvas |
|---|---|---|
| QTD Net Sales / Units / Txns / ABV / Discount % | Ready | Ready |
| YoY and PY (date − 364) | Ready | Ready |
| Prior two quarters by month | Ready | Ready |
| Running total by day of quarter | Ready | Ready |
| Conditional YoY colours (+ Discount pts) | Ready | Ready (Page 1) |
| LFL | Ready (DAX) | Not placed (Challenge) |
| Contribution % | Ready (DAX) | Not placed |
| UPT / ASP / Gross | Ready (DAX) | Not placed |
| Size / Colour analysis | Columns on `DIM_ITEM` | Not started |
| ABC band / band moved | Grain ready; measure missing | Not started |
| Discount penetration | `DISCOUNT_AMT` ready; measure missing | Not started |
| Inventory stock views | `FCT_INVENTORY` related | Not started |
| Customer views | `DIM_CUSTOMER` related | Not started |
| Price periods | `FCT_PRICE` **not imported** | Not started |
| Aggregate mart | `AGG_*` **not imported** (report aggregates in DAX from `FCT_SALES`) | n/a |

---

### 19.14 Demo script for the two built pages

Use this when walking a reviewer through the `.pbip` without inventing features that are not there.

1. **Open** `report/Sammit_Poudyal_Sales_Performance_Dashboard/Report.pbip`. Say: “Import mode from `MEDALLION_HIST_DB.GOLD`, not the live evidence database.”
2. **Model view:** show seven star relationships; point at `Slicer Quarter` with no line; mention auto date tables are ignored.
3. **Page 1:** leave **2026 Q4** (or pick another quarter with a full PY). Show five KPI cards (`… Sel`) match matrix A’s quarter total; YoY labels are coloured text (Discount in **pts**).
4. **Matrix B:** confirm it shows the two prior quarters — proof the disconnected slicer works.
5. **Region / District:** change Region; Department list does not collapse — proof slicer independence.
6. **Page 2:** show CY vs PY lines on day-of-quarter; table’s last RT equals the quarter Net Sales card.
7. **Honest close:** “Report 2 (`Report2.pbip` — dynamic ABC bands, 4-quarter migration, drill up/down, bookmarks, and drill-through) is built alongside Report 1. Report 1 Challenge (LFL + Top N) is next — steps in `report_guide.md`. Inventory and customer tables are loaded for later pages.”

Do **not** claim: published app, `pDatabase`, Challenge canvas, Top N + Other, inventory KPIs, or warehouse `VW_SALES_REPORT`. **Do** claim green/red YoY on Page 1 — that ships.

---

### 19.15 Brief vs shipped — side-by-side

| Brief / research ask | Shipped in `report/Sammit_Poudyal_Sales_Performance_Dashboard`? | Notes |
|---|---|---|
| Sales Performance Dashboard (Report 1) | **Yes** (two pages) | Names: QTD Trading Dashboard + Running Total |
| Item and Location Distribution (Report 2) | **No** | |
| Star schema in Power BI | **Yes** | Fold in M |
| Disconnected quarter for “last 2 / last 4” | **Yes** for last 2; last 4 UI not built | Cap at 2026 Q4; strict single-select |
| PY = ISO week + weekday ≈ date − 364 | **Yes** | Via DAX, not `PY_DAY_KY` column |
| Head-to-head to last sale | **Yes** | YoY blank when PY blank |
| LFL | **DAX only** | Challenge Part A |
| Top N + Other | **No** | Challenge Part B |
| Dynamic ABC band | **No** | |
| Discount penetration | **No** | |
| Conditional formatting (Discount inverted) | **Yes** | Cards + Page 1 tables; Discount **pts** |
| Drill-through / bookmarks / field parameters | **No** | |
| Inventory proof | Table only | |
| Customer proof | Table only | |
| Database parameter | **No** | Hardcoded HIST |
| Gold report views / extra aggs | **No** | Optional research items |

---

[← Q&A bank](#b-presentation--demo-qa-bank) · [↑ Top](#1-current-project-situation) · [§20 master matrix →](#20-master-built-vs-not-built--whole-project)

---

## 20. Master built vs not built — whole project



One place that answers “is X done?” for pipeline, history, and reporting. Update this when §1 or §19 changes. Detail for any “partial” row lives in the section cited.

### 20.1 Pipeline / platform

| Item | Status | Cite |
|---|---|---|
| Snowflake bootstrap (WH, DB, role, service user, schemas) | **Built** | §0 |
| Daily DAG `retail_medallion_daily` | **Built** | §A, §4 |
| Lesson DAGs `01_`–`14_` as separate files | **Removed** (stitched into one DAG) | §1.2 |
| Bronze PUT + COPY + G1/G2 | **Built** | §A steps 05–08 |
| Silver TMP + quarantine G3–G6/G12 | **Built** | §A steps 09–14 |
| Gold dims SCD2/SCD1 + calendar seed | **Built** | §A steps 16–26 |
| Gold facts MERGE / soft-close / price | **Built** | §A steps 28–30 |
| Agg + G9 + G11 five checks + PK | **Built** | §A steps 31–34 |
| Past-day Gold rewind | **Built** | §12 |
| Internal stage only | **Built** (external dropped) | §B7 |
| Email / SMTP alerts | **Not built** | `SMTP_CONN_ID` unused |
| External cloud stage | **Not built** | Limitation |
| CDC / streaming | **Not built** | Limitation |

### 20.2 History / report data

| Item | Status | Cite |
|---|---|---|
| `generate_history.py` + `report_profile.py` | **Built** | `history_data_brief.md` |
| Bulk SQL under `include/sql/bulk/` | **Built** | `history_bulk_guide.md` |
| `MEDALLION_HIST_DB` as Power BI source | **Built** (report bound to it) | §19.1 |
| Size / Colour through all layers | **Built** | §1.2 |
| Six departments | **Built** | §1.2 |
| 58-day `MEDALLION_REPORT_DB` as report source | **Superseded** | `ASSUMPTIONS.md` / `report_guide.md` |
| Snowflake `VW_SALES_REPORT` / `AGG_DAILY_LOCN_SALES` / `VW_ITEM_QUARTER_BAND` | **Not built** | Research only |
| `DIM_DAY` ISO / `PY_DAY_KY` warehouse columns | **Not built** | DAX substitutes |

### 20.3 Power BI Report 1

| Item | Status | Cite |
|---|---|---|
| `.pbip` project + Import from HIST | **Built** | §19.1 |
| Star fold (item + location) | **Built** | §19.2 |
| Seven star relationships | **Built** | §19.2 |
| Trading calendar columns + `Slicer Quarter` | **Built** | §19.2 |
| QTD Trading Dashboard page | **Built** | §19.4 |
| Running Total page | **Built** | §19.5 |
| Core trading measures on canvas | **Built** | §19.3 |
| Sel cards + YoY labels (Discount pts) | **Built** | §19.3–§19.4 |
| LFL measures | **Partial** (DAX yes, visual no) | §19.3 / Challenge |
| Contribution / UPT / ASP / Gross on canvas | **Partial** | §19.3 |
| Page 2 Class slicer | **Partial** | Page 1 yes, Page 2 no |
| Conditional colours | **Built** | §19.4 / §19.7 |
| Top N + Other | **Not built** | Challenge Part B |
| `pDatabase` | **Not built** | §19.7 |
| Published workspace | **Not built** | §19.7 |

### 20.4 Power BI Report 2 and extras

| Item | Status | Cite |
|---|---|---|
| Report 2 project (`Report2.pbip`) | **Built** (3 pages, 54 measures) | §19.6 |
| Dynamic ABC band DAX (`Band Engine` by `ITEM_ID`, per-quarter via `_days` + `TREATAS`) | **Built** | §19.6 |
| Band-moved flag + 4-quarter migration + conditional font/fill colours | **Built** | §19.6 |
| Discount penetration measure + Sales/Units Mix % | **Built** | §19.6 |
| Size / Colour / Dimension field-parameter visuals + Count/% toggle | **Built** | §19.6 |
| Drill up/down Matrix (Department → Class → Subclass → Item) | **Built** | §19.6 |
| Reset filters bookmarks (`Reset - Page 1`, `Reset – Page 2`) | **Built** | §19.6 |
| Hidden drill-through page (`Item Sales Detail`, `Filter Summary`, `Records`) | **Built** | §19.6 |
| Optional “More filters” overlay panel on Report 2 | **Not built** (filters live in Filters pane) | §19.6 |
| Inventory page + measures | **Not built** | §19.6 |
| Customer page + measures | **Not built** | §19.6 |

### 20.5 Evidence and docs

| Item | Status | Cite |
|---|---|---|
| Evidence pack (fresh / backfill / rerun / rewind) | **Built** | §13, `evidence/EVIDENCE.md` |
| Offline `tests/run_all.py` | **Built** | §14 |
| This encyclopedia (`final_state.md`) | **Built** / living (updated 4 Dec 2026) | You are here |
| Report 1 guide (`report_guide.md`) | **Built** | Challenge not started |
| Report 2 guide (`report2_guide.md`) | **Built** | Updated with all Report 2 fixes |
| History operator guide | **Built** | `history_bulk_guide.md` |
| Assumptions record | **Built** | `ASSUMPTIONS.md` |

### 20.6 Quick answers

| Question | Answer |
|---|---|
| Can I demo the daily pipeline end-to-end? | **Yes** |
| Can I demo multi-year HIST Net Sales in Power BI? | **Yes** (Report 1: 2 pages; Report 2: 3 pages) |
| Can I demo LFL on a card? | **Not yet** (measure exists in Report 1) |
| Can I demo ABC bands / Report 2 (incl. drill-through & bookmarks)? | **Yes** (`Report2.pbip`) |
| Can I demo inventory KPIs? | **No** |
| Is the live DB safe while doing history? | **Yes**, if Variable and bulk stay on `MEDALLION_HIST_DB` |
| Is the report pointing at the live DB? | **No** — HIST only |

---

*End of the project encyclopedia for pipeline + reporting status. Update §1, §19, and §20 when the* `.pbip`*, HIST target, or DAG changes. Tracked in git (no longer gitignored). Do not copy long status tables into the other context files — those files keep one job each (§1.4).*

[← §19](#19-reporting-guide--what-is-built-and-what-is-not) · [↑ Top](#1-current-project-situation) · [Doc map](#14-doc-map--one-job-per-file)
