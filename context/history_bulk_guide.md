# History bulk load guide (2023-01-01 → today)

## What changed (SQL / architecture) — short

The **daily DAG SQL under `include/sql/ddl|load|gates` is unchanged in shape** (same STG → TMP → SCD2 dims → facts → gates). History work adds a **parallel path** on a clone; it does not rewrite the live medallion contracts.

| Change | Where | Why |
|---|---|---|
| New DB target `MEDALLION_HIST_DB` (clone of live) | `variables_hist.json`, `bulk/00_clone_and_empty.sql` | Keep `MEDALLION_DB` / working ETL untouched |
| Bulk worksheets (set-based, all dates) | `include/sql/bulk/10`–`50_*.sql` + `V*_verify_*.sql` | Load ~4 years without 1,400 DAG runs; stage checks |
| Bronze COPY from `@…/history/` | `bulk/10_bronze_copy.sql` | `_INGEST_DT` from filename; `TRUNCATE` + `FORCE` = idempotent |
| Silver gates for **all** days in one pass | `bulk/20_silver.sql` | Same G3–G6/G12 as `load/silver/tmp_sales_line.sql`, multi-day |
| SCD2 rebuild via `LAG`/`LEAD` + hash | `bulk/30_gold_dims_scd2.sql` | Same tracked attrs as daily dims; full history in one shot |
| Facts join **as-of** effective dates | `bulk/40_gold_facts.sql` | After full SCD2 rebuild, `CURRENT_FLG` alone is wrong for past days |
| Soft-close inventory/price in one pass | same `40` | Same semantics as daily `fct_inventory` / `fct_price` |
| Recon + high water for every day | `bulk/50_recon_and_high_water.sql` | G11 × N days; lets a later DAG run continue on HIST only |
| Calendar seed `2023-01-01` → `2027-12-31` | `scripts/generate_seed_dim_day.py`, `data/seed/seed_dim_day.csv` | Cover history + PY years |
| DAG `start_date` → `2023-01-01` | `dags/retail_medallion_daily.py` | Hist dates are valid logical dates on the clone |
| Richer 2023–2026 story + SCD events | `scripts/report_profile.py`, `generate_complex.py`, `generate_history.py` | Report-worthy YoY / LFL / bands; efficient O(1)/day files |
| Simple view + lane note | `architecture.drawio`, `architecture_simple.md` | Document hist bulk path next to daily medallion |

**Not changed:** table names, gate IDs, SCD2 attr lists, quarantine → `C_REJ_TABLE`, soft-close inventory, Variable `outlier_rules` limits. Power BI / reports read `MEDALLION_HIST_DB` only.

---

**Hard rule:** `MEDALLION_DB` is the live ETL database used by the working daily pipeline. **Never load into it. Never point Airflow at it for this work. Never rewind it.**

All history work uses a **clone**:

| Database | Role |
|---|---|
| `MEDALLION_DB` | Untouched. Production evidence + daily ETL. |
| `MEDALLION_DB_SNAPSHOT_YYYYMMDD` | Optional frozen clone before you start (safety copy). |
| `MEDALLION_HIST_DB` | **Only** place you generate, bulk-load, backfill-parity, and point Power BI. |

Airflow Variable for this work: `include/config/variables_hist.json` → `"database": "MEDALLION_HIST_DB"`.

When finished with history work, re-import `include/config/variables.json` so the daily DAG returns to `MEDALLION_DB`.

---

## Checklist (tick as you go)

- [ ] Phase 0 — Clone + empty `MEDALLION_HIST_DB`; prove `MEDALLION_DB` row counts unchanged
- [ ] Phase 1 — Calendar seed from 2023; offline generate + gate replay
- [ ] Phase 2 — Point Airflow Variable at `MEDALLION_HIST_DB` (guard: refuse `MEDALLION_DB`)
- [ ] Phase 3 — DAG parity backfill (2 short ranges only) into the clone
- [ ] Phase 4 — Generate full history files to `data/history/files/`
- [ ] Phase 5 — Bulk Bronze → verify
- [ ] Phase 6 — Bulk Silver + G3–G6/G12 → verify
- [ ] Phase 7 — Bulk Gold dims (SCD2/SCD1/seed) → verify
- [ ] Phase 8 — Bulk Gold facts (as-of key lookup) + G7/G8/G10 → verify
- [ ] Phase 9 — Aggregate + G9 + G11 + PK → verify
- [ ] Phase 10 — Set `C_LOAD_DATES` high water; optional daily continue on clone
- [ ] Phase 11 — Report readiness checks (YoY, LFL, bands)
- [ ] Rollback — Variable back to `MEDALLION_DB` when you leave history mode

---

## Idempotency (yes — with these rules)

| Layer | Pattern | Re-run safe? |
|---|---|---|
| Bronze | `DELETE`/`TRUNCATE` then `COPY … FORCE = TRUE` | Yes — same files → same rows |
| Silver | Delete day’s (or all) TMP + matching `C_REJ_TABLE`, then re-insert | Yes — identity `STG = TMP + QUAR` holds |
| Gold dims SCD2 | **Full rebuild** from all Silver snapshots (window + `LAG` hash), not day-by-day MERGE on a dirty table | Yes if you `TRUNCATE` dims first then rebuild |
| Facts | `TRUNCATE`/`DELETE` then insert with **as-of** join (`SALE_DT BETWEEN EFFECTIVE_START_DT AND EFFECTIVE_END_DT`) | Yes |
| Inventory / price soft-close | Build periods from ordered snapshots in one pass (same close/open logic as the DAG) | Yes |
| Aggregate / recon | Delete + recompute for all days | Yes |
| Surrogate keys | Sequences give **new** `*_KY` values after truncate; **business totals and natural keys** stay identical. Parity vs DAG compares natural keys / amounts, not KY values |

**Not safe:** running bulk SQL against a half-loaded Gold without truncate, or pointing bulk at `MEDALLION_DB`.

**Safe recovery:** drop the four schemas in `MEDALLION_HIST_DB` and restart from Phase 0 step 3. The clone of empty schemas is cheap; regenerating files is local.

---

## SCD2 / SCD1 (same architecture as the daily DAG)

Matches `ASSUMPTIONS.md`, `architecture_simple.md`, `AGENT_CONTEXT.md`:

| Object | Rule |
|---|---|
| Product hierarchy | SCD2 parents first: Department → Category → Subcategory → Item |
| Location hierarchy | SCD2 parents first: Division → Region → City → Locn |
| `DIM_ITEM` tracked | Name, brand, type, subcategory parent, `ACTIVE_FLG`, `SIZE_NM`, `COLOUR_NM` |
| `DIM_ITEM.ITEM_DESC` | SCD1 in-place on current version |
| `DIM_LOCN` | SCD2; brief “district change” = `CITY_ID` move (1008 Spokane → Portland from 2026-11-13) |
| `DIM_CUSTOMER` | SCD1 MERGE |
| `DIM_DAY` | Seed straight to Gold (departure) |
| `FCT_INVENTORY` | Soft-close (`EFFECTIVE_END_DT`, `CURRENT_FLG`), never delete history rows in daily mode; bulk rebuild truncates then rebuilds |
| `FCT_PRICE` | Periods; G10 no overlap |
| Fact key lookup (bulk) | **As-of** the sale/snapshot date — **not** `CURRENT_FLG` alone (that only works in day-by-day DAG order) |

Planted defects stay calendar buckets `toordinal() % 5` (G3/G4/G6/G7/G12). Extra SCD events for 2023–2026 live in `scripts/report_profile.py`.

---

## Phase 0 — Clone (do this first)

Run in Snowsight as a role that can use SYSADMIN (same pattern as the report-data guide).

```sql
USE ROLE SYSADMIN;
USE WAREHOUSE MEDALLION_WH;

-- 0a. Optional freeze of today's working DB (never load into this).
CREATE DATABASE IF NOT EXISTS MEDALLION_DB_SNAPSHOT_20261125 CLONE MEDALLION_DB
  COMMENT = 'Frozen copy of MEDALLION_DB before history bulk work';

-- 0b. Working clone for history + Power BI.
CREATE DATABASE IF NOT EXISTS MEDALLION_HIST_DB CLONE MEDALLION_DB
  COMMENT = 'History 2023-today; bulk ETL + report. MEDALLION_DB untouched.';

-- Clones do NOT copy database-level grants.
GRANT USAGE, CREATE SCHEMA ON DATABASE MEDALLION_HIST_DB TO ROLE MEDALLION_ROLE;

-- 0c. Empty the clone so new columns / 2023 dates start clean.
-- (CREATE TABLE IF NOT EXISTS would keep old shapes; a 2026 high water would rewind on 2023 loads.)
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.BRONZE CASCADE;
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.SILVER CASCADE;
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.GOLD   CASCADE;
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.AUDIT  CASCADE;
```

### Verify 0 — clone is empty; live DB unchanged

```sql
SHOW SCHEMAS IN DATABASE MEDALLION_HIST_DB;
-- expect: INFORMATION_SCHEMA, PUBLIC only

SELECT COUNT(*) AS live_sales FROM MEDALLION_DB.GOLD.FCT_SALES;
SELECT COUNT(*) AS snap_sales FROM MEDALLION_DB_SNAPSHOT_20261125.GOLD.FCT_SALES;
-- live_sales = snap_sales, both > 0

-- Must fail or return 0 objects — Gold is gone on the hist clone:
SHOW TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD;  -- error or empty is OK
```

**Stop if** `MEDALLION_DB.GOLD.FCT_SALES` count dropped. Something pointed at the wrong database.

---

## Phase 1 — Calendar + offline generate checks

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied

# Extend seed 2023-01-01 .. 2027-12-31 (script already uses ISO week numbers).
# Edit START in scripts/generate_seed_dim_day.py if needed, then:
python scripts\generate_seed_dim_day.py

# Smoke: five evidence days (same function the DAG uses).
python scripts\generate_complex.py

# Full history files (idempotent: deletes data/history/files first).
docker compose run --rm airflow-cli python /opt/airflow/scripts/generate_history.py
# or locally: python scripts\generate_history.py 2023-01-01 2026-11-25
```

### Verify 1 — files and defects

```powershell
# File count = 4 × days
(Get-ChildItem data\history\files\*.csv).Count

# Spot-check contracts (17 item cols, 16 sales, 14 store, 8 inventory no header)
Get-Content data\history\files\item_master_20230101.csv -TotalCount 1
Get-Content data\history\files\sales_20261120.csv -TotalCount 2
```

Offline gate replay (extend `scripts/check_report_days.py` or run a short Python loop over buckets 0–4 on sample weeks): every five consecutive days must plant all defect classes; G8 inventory drift must stay under 20% day-to-day for trading stores.

**Stop if** sales lines for a day fall below ~600, or a FLOOR store (1001/1002/1013) is missing (defect planting breaks).

---

## Phase 2 — Point Airflow at the clone only

```powershell
docker compose up -d
docker compose run --rm airflow-cli airflow variables import /opt/airflow/include/config/variables_hist.json
docker compose run --rm airflow-cli airflow variables get medallion_config
```

Must show `"database": "MEDALLION_HIST_DB"` and `archive_hist`.

**Guard:** any loader / bulk script that reads the Variable must **abort** if database is `MEDALLION_DB`.

Keep the Snowflake connection’s *default* database as `MEDALLION_DB` if that is what bootstrap used — unqualified TEMP tables may land there; the schema must exist, but **tasks qualify objects with the Variable database**, so Gold writes go to the clone.

---

## Phase 3 — DAG parity backfill (short, into the clone)

Purpose: a **reference** Gold shape from the real DAG, so bulk SQL can be proven with `EXCEPT`.

```powershell
# Pause scheduled DAG first.
docker compose run --rm airflow-cli airflow dags pause retail_medallion_daily

# Range A — first days of history (creates schemas via setup_platform).
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2023-01-01
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2023-01-02
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2023-01-03

# Range B — known evidence window (SCD2 13th, SCD1 14th).
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2026-11-12
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2026-11-13
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2026-11-14
```

### Verify 3 — only the clone changed

```sql
USE DATABASE MEDALLION_HIST_DB;
SELECT MAX(LAST_LOAD_DT) FROM AUDIT.C_LOAD_DATES WHERE LAYER = 'GOLD';
SELECT COUNT(*), MIN(SALE_DT), MAX(SALE_DT) FROM GOLD.FCT_SALES;

SELECT COUNT(*) FROM MEDALLION_DB.GOLD.FCT_SALES;  -- unchanged vs Phase 0

-- All recon PASS for loaded days
SELECT BUSINESS_DT, COUNT_IF(STATUS <> 'PASS') AS bad
FROM AUDIT.RECON_DAILY_CHECKS GROUP BY 1 HAVING bad > 0;  -- 0 rows

-- SCD2 1008
SELECT LOCN_ID, EFFECTIVE_START_DT, EFFECTIVE_END_DT, CURRENT_FLG, CITY_KY
FROM GOLD.DIM_LOCN WHERE LOCN_ID = '1008' ORDER BY 2;
```

**Optional parity scratch:** clone `MEDALLION_HIST_DB` → `MEDALLION_HIST_PARITY_DB`, drop schemas there, run **only** bulk SQL for the same six dates, then compare natural-key fingerprints (see Phase 10). Or: after Phase 3, note fingerprints; wipe hist schemas; bulk-load **all** history; re-check the six dates’ amounts match what you recorded.

---

## Where this guide sits (28 Nov 2026)

This file is the **operator worksheet** for loading history. Project-wide built vs not built (pipeline + report): [`final_state.md`](final_state.md) §1, §19, §20. The saved Power BI project already imports `MEDALLION_HIST_DB.GOLD`. An empty checkbox below is not proof the clone is empty — re-run the verify SQL in each phase if you need to re-prove a layer.

## Phase 3 note — short DAG parity, then bulk

### What is actually in `MEDALLION_HIST_DB`?

| If Phase 0 emptied schemas (DROP SCHEMA ×4) before DAG runs | HIST holds **only** what Phase 3 loaded: the **6** dates (plus dims/seed from those runs). Not the old live evidence calendar. |
| If you cloned and **skipped** emptying | HIST still has a copy of whatever was in `MEDALLION_DB` **plus** the 6 DAG days (messy). |

**Check once (Snowsight, HIST only):**

```sql
USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;

SELECT COUNT(DISTINCT SALE_DT) AS SALE_DAYS, MIN(SALE_DT), MAX(SALE_DT), COUNT(*) AS LINES
FROM GOLD.FCT_SALES;

SELECT SALE_DT, COUNT(*) FROM GOLD.FCT_SALES GROUP BY 1 ORDER BY 1;
-- Expect exactly the 6 Phase-3 dates if Phase 0 wipe was done.
-- If you see Nov 2026 evidence days (10–14, 20, …) that you never DAG-tested → clone residue; wipe before bulk.
```

**Do not merge** “6 DAG days + full history bulk” on top of each other. For the full 2023→today load: **wipe HIST table data (or drop schemas), then PUT + bulk SQL.** `MEDALLION_DB` is never wiped.

Optional: jot Phase-3 totals before wipe (for later parity):

```sql
SELECT SALE_DT, COUNT(*) AS N, ROUND(SUM(NET_SALES_AMT), 2) AS NET
FROM GOLD.FCT_SALES GROUP BY 1 ORDER BY 1;
```

---

## Phase 4 — Full history files ready for PUT

**Status: done on disk** if `(Get-ChildItem data\history\files\*.csv).Count` = **5696**. No Snowflake step in Phase 4.

```
data/history/files/sales_YYYYMMDD.csv
data/history/files/inventory_YYYYMMDD.csv
data/history/files/item_master_YYYYMMDD.csv
data/history/files/store_master_YYYYMMDD.csv
```

Target stage: `@MEDALLION_HIST_DB.BRONZE.MY_INT_STAGE/history/`

---

## Phase 5 — Wipe HIST → PUT → Bronze COPY (step by step)

Live `MEDALLION_DB` stays untouched. Variable must stay `MEDALLION_HIST_DB`.

### Step A — Confirm Variable

```powershell
docker compose run --rm airflow-cli airflow variables get medallion_config
# must show "database": "MEDALLION_HIST_DB"
```

### Step B — Wipe the clone (pick one)

**Option 1 — drop schemas (cleanest; same as Phase 0c):**

```sql
USE ROLE SYSADMIN;
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.BRONZE CASCADE;
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.SILVER CASCADE;
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.GOLD   CASCADE;
DROP SCHEMA IF EXISTS MEDALLION_HIST_DB.AUDIT  CASCADE;
```

Then recreate empty platform **once** (DAG setup only; does not need a business day of sales if you only need DDL — easiest path):

```powershell
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2023-01-01
```

That reloads **one** day again. Either leave it (bulk will truncate STG/Gold anyway) or accept it and continue — bulk worksheets truncate before reload.

**Option 2 — truncate in place** (schemas stay; faster if DDL already OK):

```sql
USE ROLE MEDALLION_ROLE;
USE DATABASE MEDALLION_HIST_DB;

-- Bronze
TRUNCATE TABLE IF EXISTS BRONZE.STG_SALES;
TRUNCATE TABLE IF EXISTS BRONZE.STG_INVENTORY;
TRUNCATE TABLE IF EXISTS BRONZE.STG_ITEM_MASTER;
TRUNCATE TABLE IF EXISTS BRONZE.STG_STORE_MASTER;
-- Silver
TRUNCATE TABLE IF EXISTS SILVER.TMP_SALES_LINE;
TRUNCATE TABLE IF EXISTS SILVER.TMP_ITEM_LOC_SNAPSHOT;
TRUNCATE TABLE IF EXISTS SILVER.TMP_CUSTOMER;
TRUNCATE TABLE IF EXISTS SILVER.TMP_ITEM_HIER;
TRUNCATE TABLE IF EXISTS SILVER.TMP_LOCN_HIER;
-- Gold facts / agg
TRUNCATE TABLE IF EXISTS GOLD.FCT_SALES;
TRUNCATE TABLE IF EXISTS GOLD.FCT_INVENTORY;
TRUNCATE TABLE IF EXISTS GOLD.FCT_PRICE;
TRUNCATE TABLE IF EXISTS GOLD.AGG_DAILY_ITEM_LOCN_SALES;
-- Gold dims (SCD2 rebuild needs empty tables)
TRUNCATE TABLE IF EXISTS GOLD.DIM_ITEM;
TRUNCATE TABLE IF EXISTS GOLD.DIM_SUBCATEGORY;
TRUNCATE TABLE IF EXISTS GOLD.DIM_CATEGORY;
TRUNCATE TABLE IF EXISTS GOLD.DIM_DEPARTMENT;
TRUNCATE TABLE IF EXISTS GOLD.DIM_LOCN;
TRUNCATE TABLE IF EXISTS GOLD.DIM_CITY;
TRUNCATE TABLE IF EXISTS GOLD.DIM_REGION;
TRUNCATE TABLE IF EXISTS GOLD.DIM_DIVISION;
TRUNCATE TABLE IF EXISTS GOLD.DIM_CUSTOMER;
TRUNCATE TABLE IF EXISTS GOLD.DIM_DAY;
-- Audit
DELETE FROM AUDIT.C_REJ_TABLE;
DELETE FROM AUDIT.RECON_DAILY_CHECKS;
DELETE FROM AUDIT.C_LOAD_DATES;
```

Confirm empty:

```sql
SELECT COUNT(*) FROM GOLD.FCT_SALES;  -- 0
SELECT COUNT(*) FROM MEDALLION_DB.GOLD.FCT_SALES;  -- unchanged, still > 0
```

### Step C — PUT history files into the stage

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/put_history_files.py
```

Uploads `data/history/files/*.csv` → `@MEDALLION_HIST_DB.BRONZE.MY_INT_STAGE/history/` (gzip). Several minutes. Aborts if Variable is `MEDALLION_DB`.

Snowsight check:

```sql
USE DATABASE MEDALLION_HIST_DB;
LIST @BRONZE.MY_INT_STAGE/history/ PATTERN='.*sales_20230101.*';  -- 1 file
-- optional: SELECT COUNT(*) FROM TABLE(RESULT_SCAN(LAST_QUERY_ID())); after a broader LIST
```

### Step D — Bronze COPY

In Snowsight, run the full worksheet:

`include/sql/bulk/10_bronze_copy.sql`

(It `TRUNCATE`s each `STG_*` again, then `COPY … FORCE` with `_INGEST_DT` from the filename.)

### Step E — Verify 5

```sql
USE DATABASE MEDALLION_HIST_DB;

SELECT 'SALES' t, COUNT(*), COUNT(DISTINCT _INGEST_DT), MIN(_INGEST_DT), MAX(_INGEST_DT) FROM BRONZE.STG_SALES
UNION ALL SELECT 'INV', COUNT(*), COUNT(DISTINCT _INGEST_DT), MIN(_INGEST_DT), MAX(_INGEST_DT) FROM BRONZE.STG_INVENTORY
UNION ALL SELECT 'ITEM', COUNT(*), COUNT(DISTINCT _INGEST_DT), MIN(_INGEST_DT), MAX(_INGEST_DT) FROM BRONZE.STG_ITEM_MASTER
UNION ALL SELECT 'STORE', COUNT(*), COUNT(DISTINCT _INGEST_DT), MIN(_INGEST_DT), MAX(_INGEST_DT) FROM BRONZE.STG_STORE_MASTER;

-- expect ~1424 days, min 2023-01-01, max 2026-11-24 (or your generate_history end)
SELECT COUNT(*) FROM MEDALLION_DB.GOLD.FCT_SALES;  -- live unchanged
```

**Stop if** distinct ingest days ≠ ~1424, or live DB count changed.

Then continue Phase 6 → `20_silver.sql` + `V20_verify_silver.sql`, then 7–10 as below.

---

## Phase 6 — Bulk Silver + gates G3–G6 / G12

**You need:** Phase 5 done (1424 days in `BRONZE.STG_*`). Do **not** touch `MEDALLION_DB`.

### What this phase does
Reads all Bronze rows → quarantines bad sales/inventory into `AUDIT.C_REJ_TABLE` (G3/G4/G5/G6/G12) → writes clean rows to Silver TMP tables (all dates in one run). Same rules as the daily DAG Silver tasks.

### Step 1 — Run the worksheet (Snowsight)
Open and **Run All** on:

`include/sql/bulk/20_silver.sql`

First lines already set `USE DATABASE MEDALLION_HIST_DB`, truncate TMP + `DELETE` from `C_REJ_TABLE`, then load. Can take a few minutes on 1424 days. Confirm `CURRENT_DATABASE()` = `MEDALLION_HIST_DB` before continuing if you run statements one-by-one.

### Step 2 — Verify (Run All on this file, or paste below)
`include/sql/bulk/V20_verify_silver.sql`

| Check | Pass when |
|---|---|
| Identity query (`STG <> TMP + QUAR`) | **0 rows** |
| Quarantine by day/gate | Every day has rejects matching its bucket (1→G3, 2→G6, 3 only later in G7, 4→G4, 0→G12; inv G12 on bucket 0) |
| `ITEM_HIER` / `LOCN_HIER` distinct days | **~1424** each |
| `MEDALLION_DB.GOLD.FCT_SALES` count | Unchanged |

```sql
USE DATABASE MEDALLION_HIST_DB;

-- must return 0 rows
SELECT s._INGEST_DT, COUNT(*) AS STG,
       (SELECT COUNT(*) FROM SILVER.TMP_SALES_LINE t WHERE t._INGEST_DT = s._INGEST_DT) AS TMP,
       (SELECT COUNT(*) FROM AUDIT.C_REJ_TABLE q
         WHERE q.INGEST_DT = s._INGEST_DT AND q.OBJECT_NM = 'TMP_SALES_LINE') AS QUAR
FROM BRONZE.STG_SALES s
GROUP BY 1 HAVING STG <> TMP + QUAR;

SELECT COUNT(DISTINCT _INGEST_DT) AS TMP_SALES_DAYS FROM SILVER.TMP_SALES_LINE;
SELECT COUNT(*) AS LIVE FROM MEDALLION_DB.GOLD.FCT_SALES;
```

**Stop if** identity returns rows, or live DB count changed.  
**Next:** Phase 7.

---

## Phase 7 — Gold calendar + SCD2 dimensions

**You need:** Phase 6 passed (`V20`). HIST only.

### What this phase does
Loads `DIM_DAY` from the seed file, then rebuilds all SCD2/SCD1 dimensions from Silver hierarchy snapshots (same tracked attributes as the daily DAG).

### Step 1 — PUT the calendar seed (PowerShell)
```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/put_seed_dim_day.py
```

### Step 2 — Load DIM_DAY (Snowsight)
Open and **Run All:** `include/sql/bulk/25_dim_day.sql`  
Pass: ~1826 rows, min `2023-01-01`, max `2027-12-31`.

### Step 3 — Rebuild dimensions (Snowsight)
Open and **Run All:** `include/sql/bulk/30_gold_dims_scd2.sql`  
(Truncates dims, rebuilds Division→…→Locn and Department→…→Item, then customers.)

### Step 4 — Verify 7
```sql
USE DATABASE MEDALLION_HIST_DB;

-- must return 0 rows
SELECT 'ITEM' AS T, ITEM_ID AS K, COUNT(*) AS C FROM GOLD.DIM_ITEM WHERE CURRENT_FLG GROUP BY 1, 2 HAVING COUNT(*) > 1
UNION ALL
SELECT 'LOCN', LOCN_ID, COUNT(*) FROM GOLD.DIM_LOCN WHERE CURRENT_FLG GROUP BY 1, 2 HAVING COUNT(*) > 1;

-- SCD2: 1008 should show Spokane then Portland (from 2026-11-13)
SELECT l.LOCN_ID, l.EFFECTIVE_START_DT, l.EFFECTIVE_END_DT, l.CURRENT_FLG, c.CITY_NM, r.REGION_NM
FROM GOLD.DIM_LOCN l
JOIN GOLD.DIM_CITY c ON c.CITY_KY = l.CITY_KY
JOIN GOLD.DIM_REGION r ON r.REGION_KY = c.REGION_KY
WHERE l.LOCN_ID = '1008' ORDER BY 2;

-- versions > distinct items (SCD2 happened)
SELECT COUNT(*) AS VERSIONS, COUNT(DISTINCT ITEM_ID) AS ITEMS FROM GOLD.DIM_ITEM;

SELECT COUNT(*) AS LIVE FROM MEDALLION_DB.GOLD.FCT_SALES;
```

| Check | Pass when |
|---|---|
| Current-key duplicates | **0 rows** |
| Store 1008 | ≥2 versions; later city = Portland |
| Item versions | `VERSIONS` > `ITEMS` |
| Live DB | Unchanged |

**Stop if** duplicates, or 1008 never moves.  
**Next:** Phase 8.

---

## Phase 8 — Gold facts + G7 / G8 / G10 + aggregate

**You need:** Phase 7 passed.

### What this phase does
Writes `FCT_SALES` / `FCT_INVENTORY` / `FCT_PRICE` using **as-of** dim keys (`SALE_DT` / snapshot between `EFFECTIVE_START_DT` and `EFFECTIVE_END_DT`). Quarantines G7 orphans. Builds `AGG_DAILY_ITEM_LOCN_SALES`.

### Step 1 — Run facts (Snowsight)
Open and **Run All:** `include/sql/bulk/40_gold_facts.sql`

### Step 2 — Verify 8
Open and run the fact sections of `include/sql/bulk/V30_verify_dims_facts.sql`, or:

```sql
USE DATABASE MEDALLION_HIST_DB;

SELECT COUNT(*) AS LINES, MIN(SALE_DT), MAX(SALE_DT), ROUND(SUM(NET_SALES_AMT), 2) AS NET
FROM GOLD.FCT_SALES;
-- expect ~1424 distinct days in range 2023-01-01 .. 2026-11-24

-- G7 orphans over 1% (must return 0 rows)
SELECT INGEST_DT, COUNT(*) AS G7
FROM AUDIT.C_REJ_TABLE
WHERE GATE_ID = 'G7' AND OBJECT_NM = 'FCT_SALES'
GROUP BY 1
HAVING G7 > 0.01 * (SELECT COUNT(*) FROM BRONZE.STG_SALES s WHERE s._INGEST_DT = INGEST_DT);

-- G8 inventory drift > 20% (must return 0 rows)
WITH cnt AS (
  SELECT _INGEST_DT, COUNT(*) AS N FROM SILVER.TMP_ITEM_LOC_SNAPSHOT GROUP BY 1
), d AS (
  SELECT _INGEST_DT, N, LAG(N) OVER (ORDER BY _INGEST_DT) AS PRIOR_N FROM cnt
)
SELECT * FROM d WHERE PRIOR_N IS NOT NULL AND ABS(N - PRIOR_N) / PRIOR_N > 0.20;

-- G10 price overlaps (must be 0)
SELECT COUNT(*) AS PRICE_OVERLAPS
FROM GOLD.FCT_PRICE a
JOIN GOLD.FCT_PRICE b
  ON a.ITEM_KY = b.ITEM_KY AND a.LOCN_KY = b.LOCN_KY AND a.PRICE_KY < b.PRICE_KY
 AND a.EFFECTIVE_START_DT <= b.EFFECTIVE_END_DT
 AND b.EFFECTIVE_START_DT <= a.EFFECTIVE_END_DT;

-- G9 agg = fact (must return 0)
SELECT COUNT(*) AS G9_FAILS FROM (
  SELECT f.DAY_KY
  FROM GOLD.FCT_SALES f
  LEFT JOIN (
    SELECT DAY_KY, SUM(NET_SALES_AMT) ANET, SUM(SALES_LINE_CNT) ACNT
    FROM GOLD.AGG_DAILY_ITEM_LOCN_SALES GROUP BY 1
  ) a ON a.DAY_KY = f.DAY_KY
  GROUP BY f.DAY_KY, a.ANET, a.ACNT
  HAVING ABS(SUM(f.NET_SALES_AMT) - COALESCE(a.ANET, 0)) > 0.01
      OR COUNT(*) <> COALESCE(a.ACNT, 0)
);

SELECT COUNT(*) AS LIVE FROM MEDALLION_DB.GOLD.FCT_SALES;
```

| Check | Pass when |
|---|---|
| Fact day span | ~1424 days, min/max match history |
| G7 / G8 / G10 / G9 queries | **0 rows** (or PRICE_OVERLAPS / G9_FAILS = 0) |
| Live DB | Unchanged |

**Stop if** any gate query fails.  
**Next:** Phase 9.

---

## Phase 9 — Recon (G11) + high water

**You need:** Phase 8 passed.

### What this phase does
Writes 5 `RECON_DAILY_CHECKS` rows per business day (G11). Sets `C_LOAD_DATES` so the high water = last loaded date (DAG can continue after that later).

### Step 1 — Run worksheet (Snowsight)
Open and **Run All:** `include/sql/bulk/50_recon_and_high_water.sql`

The worksheet ends with a “fail list” query and a high-water `MERGE`. **Do not set high water if the fail list has rows** — fix first, re-run the worksheet (idempotent).

### Step 2 — Verify 9
```sql
USE DATABASE MEDALLION_HIST_DB;

SELECT COUNT(*) AS CHECK_ROWS, COUNT_IF(STATUS <> 'PASS') AS FAILED
FROM AUDIT.RECON_DAILY_CHECKS;
-- CHECK_ROWS ≈ 5 × 1424; FAILED must be 0

SELECT BUSINESS_DT, CHECK_NM, ACTUAL_VAL
FROM AUDIT.RECON_DAILY_CHECKS
WHERE STATUS <> 'PASS'
ORDER BY 1, CHECK_NM;
-- 0 rows

SELECT LAYER, MAX(LAST_LOAD_DT) AS HIGH_WATER
FROM AUDIT.C_LOAD_DATES GROUP BY 1;
-- GOLD ≈ 2026-11-24 (your history end)

SELECT COUNT(*) AS LIVE FROM MEDALLION_DB.GOLD.FCT_SALES;
```

| Check | Pass when |
|---|---|
| `FAILED` | **0** |
| Fail list | **0 rows** |
| High water | Last history date |
| Live DB | Unchanged |

**Stop if** any recon FAIL.  
**Next:** Phase 10 (optional) / Phase 11.

---

## Phase 10 — Optional: parity vs Phase 3 + daily continue

**You need:** Phase 9 passed. Skip if you only care about the full bulk load.

### Optional A — compare the 6 Phase-3 dates
If you saved `COUNT` / `SUM(NET)` before the wipe, re-check those dates on HIST now (business totals, not `*_KY`).

### Optional B — keep loading new days with the DAG
Variable must stay `MEDALLION_HIST_DB`. Only run `ds` **after** the high water. Never run an older `ds` (rewind deletes bulk).

```powershell
docker compose run --rm airflow-cli airflow variables get medallion_config
# database must still be MEDALLION_HIST_DB
```

When finished with history work and you want the live ETL again:

```powershell
docker compose run --rm airflow-cli airflow variables import /opt/airflow/include/config/variables.json
```

---

## Phase 11 — Report readiness (HIST only)

**You need:** Phase 9 passed. Power BI / reports read **`MEDALLION_HIST_DB` only**.

```sql
USE DATABASE MEDALLION_HIST_DB;

SELECT COLOUR_NM, COUNT(DISTINCT ITEM_ID)
FROM GOLD.DIM_ITEM WHERE CURRENT_FLG GROUP BY 1 ORDER BY 1;

SELECT COUNT(DISTINCT SALE_DT), MIN(SALE_DT), MAX(SALE_DT), ROUND(SUM(NET_SALES_AMT), 2)
FROM GOLD.FCT_SALES;

-- Size/Colour present
SELECT COUNT(*), COUNT_IF(SIZE_NM IS NULL OR COLOUR_NM IS NULL) AS MISSING
FROM GOLD.DIM_ITEM WHERE CURRENT_FLG;
-- MISSING = 0
```

Power BI: the saved `.pbip` **hardcodes** `MEDALLION_HIST_DB` in every M query (`pDatabase` was never created — see `final_state.md` §19.7). Refresh against HIST. Do not point the report at `MEDALLION_DB` while experimenting.

---

## Recovery map

| Problem | Fix |
|---|---|
| Accidentally imported `variables.json` mid-work | Re-import `variables_hist.json` before any DAG/bulk write |
| Bulk wrote to wrong DB | Stop. Check `MEDALLION_DB` counts vs snapshot. Restore from snapshot clone if damaged |
| Gate fail mid-bulk | Fix SQL; `TRUNCATE` affected layer; re-run from that phase (idempotent) |
| SCD overlaps | Truncate dims + facts + agg; rebuild from Phase 7 |
| Need clean slate | `DROP SCHEMA` BRONZE/SILVER/GOLD/AUDIT on **HIST only**; Phase 0c → setup → Phase 5 |
| Done with history mode | `airflow variables import …/variables.json` → back to `MEDALLION_DB` |
| Discard hist DB | `DROP DATABASE MEDALLION_HIST_DB` (SYSADMIN). Live ETL unaffected |

---

## Gates coverage in bulk

| Gate | Where bulk implements it |
|---|---|
| G1 | File count / non-empty after PUT + COPY row counts |
| G2 | File format `ERROR_ON_COLUMN_COUNT_MISMATCH` + offline contract check |
| G3–G6, G12 | Silver worksheet → `C_REJ_TABLE` |
| G6b | Alert query only (reserved > on hand) |
| G7 | Before fact insert |
| G8 | Drift query across consecutive ingest dates |
| G9 | Agg vs fact |
| G10 | Price overlap |
| G11 | `RECON_DAILY_CHECKS` 5 rows/day |
| PK | `gates/pk_*.sql` over Gold |

---

## Related files

| File | Purpose |
|---|---|
| `scripts/report_profile.py` | 2023–2026 trading + SCD story |
| `scripts/generate_complex.py` | Efficient O(1)/day generator (DAG + history) |
| `scripts/generate_history.py` | Writes `data/history/files/` |
| `include/config/variables_hist.json` | Airflow → `MEDALLION_HIST_DB` |
| `include/sql/bulk/*.sql` | Snowsight bulk worksheets |
| `context/report_guide.md` | Report 1 status + Challenge steps |
| `context/architecture_simple.md` | Layer/SCD/gate names (Simple view) |

---

## What you run vs what the agent prepares

You run: Snowsight clone SQL, PowerShell generate/import, DAG tests, bulk worksheets, verify queries.  
Agent prepares: generator/profile, bulk SQL, Variable file, drawio Simple view note for the hist/bulk path, this guide.
