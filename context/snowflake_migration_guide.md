# Snowflake migration guide: move the project to a new account (same `copied\` folder)

**Goal:** run the whole project against a **new Snowflake account**:

1. Set up the new account (warehouse, databases, role, service user).
2. Point this folder's Airflow at it.
3. Prove the **daily ETL** works with **two day runs** into `MEDALLION_DB`.
4. Then do the **full historical load** (2023-01-01 → 2026-11-24) into `MEDALLION_HIST_DB`.
5. Repoint both Power BI reports and re-run the Report 2 checks.

**Ground rules for this guide**

| Rule | Why |
|---|---|
| Work in `C:\Users\sammit.poudyal\Desktop\Bootcamp\copied` only. No second folder. | Everything Snowflake needs is rebuilt from files already in this folder. |
| You never run anything on the **old** account. | It is not available. Expected numbers in this guide come from the files on disk and earlier verified runs. |
| Daily runs go to `MEDALLION_DB`. History goes to `MEDALLION_HIST_DB`. Never mix them. | Same rule as `history_bulk_guide.md`. The scripts refuse to PUT history into `MEDALLION_DB`. |
| Finish each phase's **checkpoint** before starting the next one. | Every later phase depends on the one before. |

---

## Contents

1. [The plan at a glance](#0-the-plan-at-a-glance)
2. [Phase 1: Create the new account and find its identifier](#1-phase-1-create-the-new-account-and-find-its-identifier)
3. [Phase 2: Bootstrap the warehouse, database, role and service user](#2-phase-2-bootstrap-the-warehouse-database-role-and-service-user)
4. [Phase 3: Point this folder's Airflow at the new account](#3-phase-3-point-this-folders-airflow-at-the-new-account)
5. [Phase 4: Daily ETL test, day 1 and day 2 (MEDALLION_DB)](#4-phase-4-daily-etl-test-day-1-and-day-2-medallion_db)
6. [Phase 5: Switch to history mode and create the history database](#5-phase-5-switch-to-history-mode-and-create-the-history-database)
7. [Phase 6: Load the full history (bulk worksheets)](#6-phase-6-load-the-full-history-bulk-worksheets)
8. [Phase 7: Final data acceptance checks](#7-phase-7-final-data-acceptance-checks)
9. [Phase 8: Repoint Power BI and refresh](#8-phase-8-repoint-power-bi-and-refresh)
10. [Phase 9: After the migration](#9-phase-9-after-the-migration)
11. [Appendix A (optional): Band D data patch](#appendix-a-optional-band-d-data-patch)
12. [Troubleshooting](#troubleshooting)
13. [Final checklist](#final-checklist)

---

## 0. The plan at a glance

### 0.1 What gets rebuilt, and from what

Nothing is exported from the old account. Everything is rebuilt from this folder:

| Thing | Comes from | How it reaches the new account |
|---|---|---|
| Warehouse, role, service user, `MEDALLION_DB` + 4 schemas | `include\sql\setup\00_bootstrap.sql` | You run it once in Snowsight (Phase 2) |
| Daily tables, stage, file formats | `include\sql\ddl\...` | The DAG's first task `setup_platform` creates them (Phase 4) |
| Daily source files | `scripts\generate_complex.py` | The DAG task `generate_landing_day` writes them to `data\landing\` |
| History CSVs (5,696 files, 1,424 days) | `data\history\files\` | `scripts\put_history_files.py` (Phase 6) |
| Calendar (2023-01-01 → 2027-12-31) | `data\seed\seed_dim_day.csv` | DAG task (daily) or `scripts\put_seed_dim_day.py` (history) |
| Bronze / Silver / Gold / Audit for history | `include\sql\bulk\10`–`50` | You run the worksheets in Snowsight (Phase 6) |
| Power BI connection | 7 `.tmdl` files per report | Host name replaced by a script (Phase 8) |

Two things will **differ** from the old account, and that is fine:

- Surrogate keys (`ITEM_KY`, `LOCN_KY`, …) are new sequence numbers. Business totals and natural IDs are the same.
- `AUDIT.C_BATCH_LOG` starts empty (it is only the log of Airflow runs).

### 0.2 Phases, where you run them, and rough time

| Phase | Where | What you end up with | Time |
|---|---|---|---|
| 1 | Browser | New account + account identifier | 10 min |
| 2 | Snowsight | `MEDALLION_WH`, `MEDALLION_DB`, `MEDALLION_ROLE`, `AIRFLOW_SVC`, plus `PBI_READER` (password for Power BI) | 15 min |
| 3 | PowerShell | Airflow in `copied\` talks to the new account | 15 min |
| 4 | PowerShell + Snowsight | 2 green daily runs in `MEDALLION_DB` | 20 min |
| 5 | Snowsight + PowerShell | Empty `MEDALLION_HIST_DB` with all tables | 10 min |
| 6 | PowerShell + Snowsight | 1,424 days loaded and verified | 45–60 min |
| 7 | Snowsight | Acceptance numbers recorded | 10 min |
| 8 | PowerShell + Power BI | Both reports refresh from the new account | 20 min |

### 0.3 The two databases (same as before)

| Database | Filled by | Used by |
|---|---|---|
| `MEDALLION_DB` | Daily DAG (`variables.json`) | Proof that the daily ETL works (Phase 4) |
| `MEDALLION_HIST_DB` | Bulk worksheets (`variables_hist.json`) | Power BI reports (Phase 8) |

On the old account `MEDALLION_HIST_DB` was a clone of `MEDALLION_DB`. On the new account you **create it directly**. Do **not** run `include\sql\bulk\00_clone_and_empty.sql` or `V00_verify_clone.sql` here.

---

## 1. Phase 1: Create the new account and find its identifier

You have already created the account. Do these three things in it.

### 1.1 Log in as the first user

Log in to Snowsight with the user you created at sign-up. That user holds `ACCOUNTADMIN`. In the bottom-left user menu, switch the role to **ACCOUNTADMIN**.

### 1.2 Write down the account identifier

Open a new SQL worksheet (**Projects → Worksheets → +**) and run:

```sql
SELECT CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME() AS ACCOUNT_IDENTIFIER,
       CURRENT_USER() AS ME,
       CURRENT_REGION() AS REGION;
```

Write down `ACCOUNT_IDENTIFIER`, for example `ABCDEFG-XY12345`. You use it in two forms:

| Used in | Form | Example |
|---|---|---|
| Airflow (`secrets\connections.json`) | `ORG-ACCOUNT` as returned | `ABCDEFG-XY12345` |
| Power BI (`.tmdl` files) | lower case, `_` replaced by `-`, plus `.snowflakecomputing.com` | `abcdefg-xy12345.snowflakecomputing.com` |

Also write down `ME` (your user name). You need it in Phase 2.4.

### Checkpoint 1

- [x] Logged in, role `ACCOUNTADMIN`.
- [x] Account identifier and your user name written down.

---

## 2. Phase 2: Bootstrap the warehouse, database, role and service user

You create **two** Snowflake users here. They are not the same:

| User | Auth | Used by |
|---|---|---|
| `AIRFLOW_SVC` | Key pair only (`TYPE = SERVICE`) | Airflow. No password, no Snowsight login. |
| `PBI_READER` | **Password** (`TYPE = LEGACY_SERVICE`) | Power BI Desktop. Easy Database credentials, no MFA prompt. |

Do **not** put a password on `AIRFLOW_SVC`. Keep key-pair auth for the pipeline.

### 2.1 Get the public key body (PowerShell)

Reuse the key pair already in `secrets\`. Airflow keeps the private half (`rsa_key.p8`). Snowflake only needs the public half. This prints the public key as one line (a public key is safe to paste into Snowsight, but do not post it anywhere public):

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied
(Get-Content secrets\rsa_key.pub | Where-Object { $_ -notmatch '-----' }) -join ''
```

Copy the output. It is one long line starting with `MIIB...`.

> Want a fresh key pair instead? See [Troubleshooting → New key pair](#new-key-pair). Not needed for the migration.

### 2.2 Run the bootstrap (Snowsight)

1. New worksheet, role **ACCOUNTADMIN**.
2. Open `include\sql\setup\00_bootstrap.sql` in Cursor, copy **all** of it, paste it into the worksheet.
3. Replace **both** `<PASTE_PUBLIC_KEY_BODY>` with the line from 2.1. Keep the single quotes around it.
4. Click the dropdown next to **Run** → **Run All**.

Do **not** save the key into the `.sql` file in the repo. Paste it only in the worksheet.

**Observe (last two results):**

| Statement | You should see |
|---|---|
| `DESC USER AIRFLOW_SVC` | `TYPE` = `SERVICE`, `RSA_PUBLIC_KEY_FP` starts with `SHA256:` |
| `SHOW SCHEMAS IN DATABASE MEDALLION_DB` | `AUDIT`, `BRONZE`, `GOLD`, `SILVER` (plus `INFORMATION_SCHEMA`, `PUBLIC`) |

### 2.3 Create `PBI_READER` with a password (Snowsight) — use this in Power BI

New trial accounts enforce **MFA** for your human login. Power BI Desktop often fails or loops on that MFA prompt. The clean fix is a dedicated read-only user that signs in with **user name + password** (Database credentials).

Pick a long random password now (at least 12 characters, mix of letters, digits and a symbol). Write it down somewhere private. You will type it into Power BI in Phase 8. Do **not** put it in any file in the repo.

Run this whole block as one worksheet (role can stay `ACCOUNTADMIN`; the script switches roles):

```sql
-- 1) Role for Power BI (read-only)
USE ROLE SECURITYADMIN;
CREATE ROLE IF NOT EXISTS PBI_READER_ROLE
    COMMENT = 'Read-only Gold for Power BI Desktop';
GRANT ROLE PBI_READER_ROLE TO ROLE SYSADMIN;

-- 2) Warehouse + current database (MEDALLION_DB schemas already exist from bootstrap)
USE ROLE SYSADMIN;
GRANT USAGE ON WAREHOUSE MEDALLION_WH TO ROLE PBI_READER_ROLE;
GRANT USAGE ON DATABASE MEDALLION_DB TO ROLE PBI_READER_ROLE;

USE ROLE MEDALLION_ROLE;
GRANT USAGE ON SCHEMA MEDALLION_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA MEDALLION_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON ALL VIEWS IN SCHEMA MEDALLION_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON FUTURE TABLES IN SCHEMA MEDALLION_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON FUTURE VIEWS IN SCHEMA MEDALLION_DB.GOLD TO ROLE PBI_READER_ROLE;

-- 3) Password user (LEGACY_SERVICE = password auth without MFA)
USE ROLE SECURITYADMIN;
CREATE USER IF NOT EXISTS PBI_READER
    TYPE              = LEGACY_SERVICE
    PASSWORD          = '<choose a long random password>'
    DEFAULT_ROLE      = PBI_READER_ROLE
    DEFAULT_WAREHOUSE = MEDALLION_WH
    DEFAULT_NAMESPACE = MEDALLION_DB.GOLD
    COMMENT           = 'Power BI Desktop; password auth, no MFA';

-- Re-running with a new password: this updates an existing user.
ALTER USER PBI_READER SET PASSWORD = '<choose a long random password>';

GRANT ROLE PBI_READER_ROLE TO USER PBI_READER;

-- Verify
DESC USER PBI_READER;   -- TYPE = LEGACY_SERVICE, DEFAULT_ROLE = PBI_READER_ROLE
```

Replace **both** `<choose a long random password>` with the **same** password you picked. Keep the single quotes.

**Observe:** `DESC USER PBI_READER` shows `TYPE = LEGACY_SERVICE` and `DEFAULT_ROLE = PBI_READER_ROLE`.

> `MEDALLION_HIST_DB` does not exist yet. You grant that database to `PBI_READER_ROLE` in Phase 5 (right after you create it). Phase 8 then uses this user to refresh both reports.

If `CREATE USER ... TYPE = LEGACY_SERVICE` fails (some accounts disable it), see [Troubleshooting → Power BI password user](#power-bi-password-user).

### 2.4 Make your own Snowsight user default to the pipeline role (optional)

Useful for running worksheets as yourself without switching role every time. Not required for Power BI if you use `PBI_READER`.

```sql
USE ROLE SECURITYADMIN;
ALTER USER IDENTIFIER('"<ME>"') SET DEFAULT_ROLE = MEDALLION_ROLE DEFAULT_WAREHOUSE = MEDALLION_WH;
```

Replace `<ME>` with the user name from 1.2, exactly as printed (case matters inside the double quotes).

### 2.5 Cost guard (Snowsight, recommended on a trial)

`MEDALLION_WH` is X-Small and suspends after 60 seconds idle. The whole migration uses only a few credits. This monitor stops it if something runs away:

```sql
USE ROLE ACCOUNTADMIN;
CREATE RESOURCE MONITOR IF NOT EXISTS MEDALLION_RM WITH CREDIT_QUOTA = 20
    TRIGGERS ON 80 PERCENT DO NOTIFY
             ON 100 PERCENT DO SUSPEND;
ALTER WAREHOUSE MEDALLION_WH SET RESOURCE_MONITOR = MEDALLION_RM;
```

### Checkpoint 2

```sql
USE ROLE MEDALLION_ROLE;
SELECT CURRENT_ROLE(), CURRENT_WAREHOUSE();
SHOW DATABASES LIKE 'MEDALLION%';

USE ROLE SECURITYADMIN;
DESC USER AIRFLOW_SVC;   -- TYPE = SERVICE, RSA_PUBLIC_KEY_FP starts with SHA256:
DESC USER PBI_READER;    -- TYPE = LEGACY_SERVICE, DEFAULT_ROLE = PBI_READER_ROLE
```

- [x] Role switch to `MEDALLION_ROLE` works.
- [x] `MEDALLION_DB` exists with 4 schemas.
- [x] `AIRFLOW_SVC` has a `SHA256:` fingerprint.
- [x] `PBI_READER` exists with `LEGACY_SERVICE` and you have the password written down privately.

---

## 3. Phase 3: Point this folder's Airflow at the new account

The Airflow metadata database (Postgres volume) still holds the **old** connection. You overwrite it. `.env` and `FERNET_KEY` stay as they are.

### 3.1 Change the account in the connection file

Open `secrets\connections.json` in Cursor. In the `snowflake_medallion` block, change **only** `account`:

```json
"extra": {
  "account": "ABCDEFG-XY12345",
  "warehouse": "MEDALLION_WH",
  "database": "MEDALLION_DB",
  "role": "MEDALLION_ROLE",
  "private_key_file": "/opt/airflow/secrets/rsa_key.p8"
}
```

Rules for `account`: the value from 1.2, **no** `https://`, **no** `.snowflakecomputing.com`. Everything else stays the same as `include\config\connections.example.json`.

`secrets\` is gitignored. Never commit it.

### 3.2 Start Airflow

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied
docker compose up -d
docker compose ps
```

**Observe:** after 1–2 minutes every service shows `healthy`. UI: <http://localhost:8080> (`airflow` / `airflow`). Set the UI timezone to **UTC** (user menu → timezone).

If the stack was never initialised on this machine, run `docker compose up airflow-init` once before `up -d`.

### 3.3 Re-import the connection and the DAILY Variable

```powershell
docker compose run --rm airflow-cli airflow connections import /opt/airflow/secrets/connections.json --overwrite
docker compose run --rm airflow-cli airflow variables import /opt/airflow/include/config/variables.json
docker compose run --rm airflow-cli airflow variables get medallion_config
```

**Observe:** the Variable shows `"database": "MEDALLION_DB"` and `"archive_path": "/opt/airflow/data/archive"`. This is **daily mode**.

`--overwrite` matters: without it, Airflow keeps the old connection (old account) and skips yours.

### 3.4 Smoke test the connection

Create `scripts\check_sf_conn.py` (new file, safe to commit, it holds no secrets):

```python
"""Smoke test: print who Airflow is on Snowflake (user, role, warehouse, database, account)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from include.medallion.config import SNOWFLAKE_CONN_ID  # noqa: E402


def main() -> None:
    from airflow.models.connection import Connection
    from airflow.providers.snowflake.hooks.snowflake import SnowflakeHook

    hook = SnowflakeHook(snowflake_conn_id=SNOWFLAKE_CONN_ID)
    hook.get_connection = lambda conn_id: Connection.get_connection_from_secrets(conn_id)
    conn = hook.get_conn()
    cur = conn.cursor()
    try:
    cur.execute(
        "SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE(), "
        "CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME()"
    )
    print(cur.fetchone())
    finally:
    cur.close()
    conn.close()


if __name__ == "__main__":
main()
```

Run it:

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/check_sf_conn.py
```

**Expect:** `('AIRFLOW_SVC', 'MEDALLION_ROLE', 'MEDALLION_WH', 'MEDALLION_DB', 'ABCDEFG-XY12345')` with **your** new identifier.

If it fails, fix it before going on. See [Troubleshooting](#troubleshooting).

### 3.5 Optional: offline tests

These do not touch Snowflake. They prove the DAG still parses and the generator still works:

```powershell
docker compose run --rm airflow-cli python /opt/airflow/tests/run_all.py
```

### Checkpoint 3

- [x] `check_sf_conn.py` prints `AIRFLOW_SVC`, `MEDALLION_ROLE` and the **new** identifier.
- [x] Variable = `MEDALLION_DB` (daily mode).

---

## 4. Phase 4: Daily ETL test, day 1 and day 2 (MEDALLION_DB)

You run the real DAG for two consecutive business days. Use the original evidence days, because their files and defects are known:

| Business day | Defect bucket (`toordinal() % 5`) | What the gates should catch |
|---|---|---|
| **2026-11-10** | 0 | G12 outliers: anomaly sales lines and inventory rows quarantined; the premium item `100101` at 2499.99 still reaches Gold |
| **2026-11-11** | 1 | G3: two sales lines at store 1001 with a blank `ITEM_ID` |

The DAG generates the landing files itself (`generate_landing_day`). They are byte-identical to `data\history\files\` for the same date (checked: same MD5 for `sales_20261110.csv`). Source sizes: `sales_20261110.csv` has 1,109 data rows, `sales_20261111.csv` has 1,157. Inventory has 1,922 rows on both days.

### 4.1 Keep the DAG paused

The DAG is scheduled `@daily`. If you unpause it, Airflow immediately creates a run for **today**. Keep it paused and run days explicitly:

```powershell
docker compose run --rm airflow-cli airflow dags pause retail_medallion_daily
```

### 4.2 Day 1

```powershell
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2026-11-10
```

This takes a few minutes. The first task `setup_platform` creates the file formats, stage and every table in `MEDALLION_DB`. The last lines of the output should show the run state as `success`. A task failure ends with `AirflowFailException` naming the gate.

### 4.3 Verify day 1 (Snowsight)

Run this as one worksheet:

```sql
USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_DB;

-- A. Tables exist in every layer
SELECT TABLE_SCHEMA, COUNT(*) AS TABLES
FROM INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA IN ('BRONZE', 'SILVER', 'GOLD', 'AUDIT')
GROUP BY 1 ORDER BY 1;

-- B. Row flow: ROW_DIFF must be 0 (every source line is in Gold or in rejects)
SELECT s._INGEST_DT AS DT,
       COUNT(*) AS BRONZE_ROWS,
       (SELECT COUNT(*) FROM SILVER.TMP_SALES_LINE t WHERE t._INGEST_DT = s._INGEST_DT) AS SILVER_ROWS,
       (SELECT COUNT(*) FROM AUDIT.C_REJ_TABLE q WHERE q.INGEST_DT = s._INGEST_DT) AS REJECTED,
       (SELECT COUNT(*) FROM GOLD.FCT_SALES f WHERE f.SALE_DT = s._INGEST_DT) AS GOLD_ROWS
FROM BRONZE.STG_SALES s
GROUP BY 1 ORDER BY 1;

-- C. Rejects by gate (day 1: G12 only)
SELECT INGEST_DT, GATE_ID, OBJECT_NM, COUNT(*) AS N
FROM AUDIT.C_REJ_TABLE GROUP BY 1, 2, 3 ORDER BY 1, 2, 3;

-- D. Reconciliation: 5 checks per day, all PASS
SELECT BUSINESS_DT, COUNT(*) AS CHECKS, COUNT_IF(STATUS = 'PASS') AS PASSED
FROM AUDIT.RECON_DAILY_CHECKS GROUP BY 1 ORDER BY 1;

-- E. High water
SELECT LAYER, MAX(LAST_LOAD_DT) AS HIGH_WATER FROM AUDIT.C_LOAD_DATES GROUP BY 1 ORDER BY 1;

-- F. Task log written by the Airflow callbacks
SELECT BUSINESS_DT, STATUS, COUNT(*) AS TASKS
FROM AUDIT.C_BATCH_LOG GROUP BY 1, 2 ORDER BY 1, 2;

-- G. Gold has data
SELECT COUNT(*) AS LINES, ROUND(SUM(NET_SALES_AMT), 2) AS NET_SALES FROM GOLD.FCT_SALES;
SELECT COUNT(*) AS ITEMS FROM GOLD.DIM_ITEM WHERE CURRENT_FLG;
SELECT COUNT(*) AS STORES FROM GOLD.DIM_LOCN WHERE CURRENT_FLG;
SELECT COUNT(*) AS CAL_DAYS, MIN(CALENDAR_DT), MAX(CALENDAR_DT) FROM GOLD.DIM_DAY;
```

**Pass for day 1:**

| Query | Pass when |
|---|---|
| A | 4 rows, each with tables |
| B | `BRONZE_ROWS` = 1,109; `SILVER_ROWS + sales rejects` = `BRONZE_ROWS`; `GOLD_ROWS` > 1,000 |
| C | Only `G12` rows (sales and inventory) |
| D | `CHECKS` = 5, `PASSED` = 5 |
| E | `GOLD` = `2026-11-10` |
| F | `SUCCESS` rows only (an `UP_FOR_RETRY` followed by `SUCCESS` is OK) |
| G | lines > 0, ~25 stores, ~199 items, calendar 2023-01-01 → 2027-12-31 |

### 4.4 Day 2

```powershell
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2026-11-11
```

Re-run the same worksheet. **Pass for day 2:**

| Query | Pass when |
|---|---|
| B | A second row for `2026-11-11`: `BRONZE_ROWS` = 1,157 |
| C | `2026-11-11` has **2** rows of `G3` for `TMP_SALES_LINE` |
| D | Both days: 5 / 5 |
| E | `GOLD` = `2026-11-11` |

### 4.5 Optional: prove a rerun is idempotent

Run day 2 again. It is the latest day, so this is a plain rerun, not a reload:

```powershell
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2026-11-11
```

Query B, C, D and G must return **the same numbers** as before. Nothing doubles.

You can also run the evidence worksheets in `evidence\snowsight\` (`01_layer_row_flow.sql`, `03_rejects_by_rule.sql`, `04_reconciliation.sql`, `06_control_tables.sql`). They already use `MEDALLION_DB`. Set `TO_DT` at the top to `'2026-11-11'`.

### 4.6 Record the daily baseline

Write this number down. During the history load it must **not** change (the `V`* verify files check it as "live unchanged"):

```sql
SELECT COUNT(*) AS LIVE_FCT_SALES FROM MEDALLION_DB.GOLD.FCT_SALES;
```

### Checkpoint 4 (the ETL works on the new account)

- [x] Two green day runs.
- [x] `ROW_DIFF` 0, recon 10 / 10 PASS, G12 on day 1, G3 on day 2.
- [x] High water `2026-11-11`.
- [x] `LIVE_FCT_SALES` written down: 2261

Only go on when all four are ticked.

---

## 5. Phase 5: Switch to history mode and create the history database

### 5.1 Create `MEDALLION_HIST_DB` and grant Power BI access (Snowsight)

```sql
USE ROLE SYSADMIN;
CREATE DATABASE IF NOT EXISTS MEDALLION_HIST_DB
    COMMENT = 'History 2023-01-01 to 2026-11-24: bulk ETL + Power BI';
GRANT USAGE, CREATE SCHEMA ON DATABASE MEDALLION_HIST_DB TO ROLE MEDALLION_ROLE;

-- Power BI user from Phase 2.3: can see the database now (Gold tables get SELECT after 5.3)
GRANT USAGE ON DATABASE MEDALLION_HIST_DB TO ROLE PBI_READER_ROLE;

SHOW DATABASES LIKE 'MEDALLION%';
```

**Observe:** `MEDALLION_DB` and `MEDALLION_HIST_DB`.

Do not create the schemas yourself. `MEDALLION_ROLE` must own them, so Airflow creates them in 5.3.

### 5.2 Switch the Airflow Variable to history mode

```powershell
docker compose run --rm airflow-cli airflow variables import /opt/airflow/include/config/variables_hist.json
docker compose run --rm airflow-cli airflow variables get medallion_config
```

**Observe:** `"database": "MEDALLION_HIST_DB"`, `"archive_path": "/opt/airflow/data/archive_hist"` and `"history_path": "/opt/airflow/data/history/files"`.

From now until Phase 9, the Variable must stay on `MEDALLION_HIST_DB`.

### 5.3 Create every table in HIST (one task, no data)

Run **only** the `setup_platform` task. It creates the 4 schemas, file formats, stage, sequences and all tables. It loads no business day:

```powershell
docker compose run --rm airflow-cli airflow tasks test retail_medallion_daily setup_platform 2023-01-01
```

If your Airflow version rejects `tasks test`, use the full day run instead. It also loads 2023-01-01, which is harmless because every bulk worksheet truncates first:

```powershell
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2023-01-01
```

### Checkpoint 5

```sql
USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;

SHOW SCHEMAS IN DATABASE MEDALLION_HIST_DB;     -- AUDIT, BRONZE, GOLD, SILVER

SELECT TABLE_SCHEMA, COUNT(*) AS TABLES
FROM MEDALLION_HIST_DB.INFORMATION_SCHEMA.TABLES
WHERE TABLE_SCHEMA IN ('BRONZE', 'SILVER', 'GOLD', 'AUDIT')
GROUP BY 1 ORDER BY 1;                           -- same table counts as MEDALLION_DB in 4.3 A

SHOW STAGES IN SCHEMA MEDALLION_HIST_DB.BRONZE;  -- MY_INT_STAGE

-- Give PBI_READER SELECT on the new empty Gold (FUTURE covers tables created later by bulk)
USE ROLE MEDALLION_ROLE;
GRANT USAGE ON SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON ALL VIEWS IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON FUTURE TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON FUTURE VIEWS IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;

SELECT COUNT(*) AS LIVE_FCT_SALES FROM MEDALLION_DB.GOLD.FCT_SALES;  -- = Phase 4.6 number
```

- [x] 4 schemas and the same table counts as `MEDALLION_DB`.
- [x] `MY_INT_STAGE` exists.
- [x] `PBI_READER_ROLE` has USAGE + SELECT on `MEDALLION_HIST_DB.GOLD`.
- [x] `MEDALLION_DB` count unchanged.

---

## 6. Phase 6: Load the full history (bulk worksheets)

Same phases as `history_bulk_guide.md` Phases 5–9, with only what the new account needs. Every worksheet starts with `USE ROLE MEDALLION_ROLE; USE WAREHOUSE MEDALLION_WH; USE DATABASE MEDALLION_HIST_DB;`, so it cannot write to `MEDALLION_DB`.

**How to run a worksheet:** open the file in Cursor → copy all → paste into a new Snowsight worksheet → **Run All**. Check the bottom result before you move on.

### 6.1 Confirm the files on disk (PowerShell)

```powershell
(Get-ChildItem data\history\files\*.csv).Count    # 5696
Get-ChildItem data\history\files\sales_2023*.csv | Select-Object -First 1 -ExpandProperty Name   # sales_20230101.csv
Get-ChildItem data\history\files\sales_2026*.csv | Select-Object -Last 1 -ExpandProperty Name    # sales_20261124.csv
```

If the count is not 5,696, regenerate (takes a few minutes, deletes and rewrites the folder):

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/generate_history.py
```

### 6.2 PUT the history files (PowerShell)

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/put_history_files.py
```

**Observe:** `database=MEDALLION_HIST_DB`, `files=5696`, then `PUT result rows: 5696` after several minutes. If it says `Refuse PUT`, the Variable is on `MEDALLION_DB`: redo 5.2.

Check in Snowsight:

```sql
USE ROLE MEDALLION_ROLE;
USE DATABASE MEDALLION_HIST_DB;
LIST @BRONZE.MY_INT_STAGE/history/ PATTERN = '.*sales_20230101.*';   -- 1 file
LIST @BRONZE.MY_INT_STAGE/history/;
SELECT COUNT(*) AS FILES FROM TABLE(RESULT_SCAN(LAST_QUERY_ID()));    -- 5696
```

### 6.3 Bronze

| Run | File |
|---|---|
| Load | `include\sql\bulk\10_bronze_copy.sql` |
| Verify | `include\sql\bulk\V10_verify_bronze.sql` |

**Pass:** each of the 4 `STG_`* tables has **1,424** distinct `_INGEST_DT`, min `2023-01-01`, max `2026-11-24`. `LIVE_FCT_SALES` = your Phase 4.6 number.

### 6.4 Silver (gates G3–G6, G12)

| Run | File |
|---|---|
| Load | `include\sql\bulk\20_silver.sql` (a few minutes) |
| Verify | `include\sql\bulk\V20_verify_silver.sql` |

**Pass:** the identity query (`STG <> TMP + QUAR`) returns **0 rows**. `TMP_SALES_LINE`, `TMP_ITEM_HIER`, `TMP_LOCN_HIER` each have ~1,424 days.

**Stop if** the identity query returns rows. Re-run 6.3, then 6.4.

### 6.5 Calendar

PowerShell:

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/put_seed_dim_day.py
```

Snowsight: **Run All** on `include\sql\bulk\25_dim_day.sql`.

**Pass:** `DIM_DAY` has **1,826** rows, 2023-01-01 → 2027-12-31.

### 6.6 Gold dimensions (SCD2 / SCD1)

**Run All** on `include\sql\bulk\30_gold_dims_scd2.sql`, then the **dimension** part of `include\sql\bulk\V30_verify_dims_facts.sql`.

**Pass:**

| Check | Pass when |
|---|---|
| Duplicate current keys (`DIM_ITEM`, `DIM_LOCN`) | 0 rows |
| Store `1008` | 2+ versions; Spokane, then Portland from `2026-11-13` |
| Item versions | `VERSIONS` > `ITEMS` (SCD2 happened) |

### 6.7 Gold facts and aggregate (G7, G8, G9, G10)

**Run All** on `include\sql\bulk\40_gold_facts.sql`, then the **fact** part of `V30_verify_dims_facts.sql`.

**Pass:**

| Check | Pass when |
|---|---|
| `FCT_SALES` days | 1,424, from `2023-01-01` to `2026-11-24` |
| G7 orphans over 1% | 0 rows |
| G8 inventory drift over 20% | 0 rows |
| G10 price overlaps | 0 |
| G9 aggregate vs fact | 0 |

### 6.8 Reconciliation (G11) and high water

**Run All** on `include\sql\bulk\50_recon_and_high_water.sql`. It ends with a fail list and then the high-water `MERGE`.

```sql
USE ROLE MEDALLION_ROLE;
USE DATABASE MEDALLION_HIST_DB;

SELECT COUNT(*) AS CHECK_ROWS, COUNT_IF(STATUS <> 'PASS') AS FAILED
FROM AUDIT.RECON_DAILY_CHECKS;                 -- CHECK_ROWS = 7,120 (5 x 1,424), FAILED = 0

SELECT LAYER, MAX(LAST_LOAD_DT) AS HIGH_WATER
FROM AUDIT.C_LOAD_DATES GROUP BY 1;            -- GOLD = 2026-11-24

SELECT COUNT(*) AS LIVE_FCT_SALES FROM MEDALLION_DB.GOLD.FCT_SALES;   -- = Phase 4.6 number
```

**Stop if** `FAILED` > 0. The worksheet is idempotent: fix the cause and run it again.

### Stop rules (all of Phase 6)

| You see | Do |
|---|---|
| Silver identity query returns rows | Re-run `10_bronze_copy.sql`, then `20_silver.sql` |
| Duplicate current dimension keys | Re-run `30_gold_dims_scd2.sql`, then `40` and `50` |
| Any G7 / G8 / G9 / G10 row | Stop, check which day, fix, re-run from that worksheet |
| Recon `FAIL` | Do not trust the high water. Fix and re-run `50` |
| `MEDALLION_DB` count changed | Stop. Something ran with the wrong Variable. Re-check 5.2 |

Every worksheet truncates its own tables first, so re-running any step is safe.

### Checkpoint 6

- [x] Bronze 1,424 days × 4 tables.
- [x] Silver identity 0 rows.
- [x] Dims: no duplicates, 1008 moves to Portland.
- [x] Facts: 1,424 days, G7–G10 clean.
- [x] Recon 7,120 checks, 0 failed, high water `2026-11-24`.

---

## 7. Phase 7: Final data acceptance checks

These are the numbers the reports depend on. Save the results (screenshot or a line each in `evidence\`).

### 7.1 Totals and report readiness

```sql
USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;

-- Totals: Net Sales should be about 40,588,605.49 (Report 2 guide §14.3 V1)
SELECT COUNT(*) AS LINES,
       COUNT(DISTINCT SALE_DT) AS DAYS,
       MIN(SALE_DT) AS FIRST_DAY, MAX(SALE_DT) AS LAST_DAY,
       ROUND(SUM(NET_SALES_AMT), 2) AS NET_SALES
FROM GOLD.FCT_SALES;

-- Rejects per gate (G3, G4, G6, G7, G12 should all appear)
SELECT GATE_ID, OBJECT_NM, COUNT(*) AS REJECTS
FROM AUDIT.C_REJ_TABLE GROUP BY 1, 2 ORDER BY 1, 2;

-- Size / Colour present on current items (MISSING = 0)
SELECT COUNT(*) AS CURRENT_ITEMS, COUNT_IF(SIZE_NM IS NULL OR COLOUR_NM IS NULL) AS MISSING
FROM GOLD.DIM_ITEM WHERE CURRENT_FLG;

-- SCD2 proof
SELECT COUNT(*) AS ITEM_VERSIONS, COUNT(DISTINCT ITEM_ID) AS ITEMS FROM GOLD.DIM_ITEM;
```

**Pass:** `DAYS` = 1,424, `FIRST_DAY` = 2023-01-01, `LAST_DAY` = 2026-11-24, `NET_SALES` ≈ **40,588,605.49**, `MISSING` = 0.

If `NET_SALES` differs slightly, it is still fine as long as every gate check above passed. Note the exact figure: Report 2 §14.3 V1 compares Power BI against it.

### 7.2 ABC band check in SQL (proves bands and moves exist in the data)

This reproduces the report's ABC rule without DAX. Run it as one worksheet (it uses temporary tables):

```sql
USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;

-- Net sales per item per quarter (natural ITEM_ID, so SCD2 versions merge)
CREATE OR REPLACE TEMPORARY TABLE T_ITEM_Q AS
SELECT d.YEAR_NUM * 4 + d.QUARTER_NUM AS QIDX,
       d.YEAR_NUM || ' Q' || d.QUARTER_NUM AS QLBL,
       i.ITEM_ID,
       SUM(f.NET_SALES_AMT) AS NS
FROM GOLD.FCT_SALES f
JOIN GOLD.DIM_DAY  d ON d.DAY_KY  = f.DAY_KY
JOIN GOLD.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
GROUP BY 1, 2, 3;

-- Band: add up Net Sales of items strictly higher; compare with 80% / 95% of the positive total
CREATE OR REPLACE TEMPORARY TABLE T_BAND AS
SELECT a.QIDX, a.QLBL, a.ITEM_ID, a.NS,
       CASE WHEN a.NS <= 0 THEN 'D'
            WHEN COALESCE(SUM(b.NS), 0) < 0.80 * t.TOT THEN 'A'
            WHEN COALESCE(SUM(b.NS), 0) < 0.95 * t.TOT THEN 'B'
            ELSE 'C' END AS BAND
FROM T_ITEM_Q a
JOIN (SELECT QIDX, SUM(IFF(NS > 0, NS, 0)) AS TOT FROM T_ITEM_Q GROUP BY 1) t ON t.QIDX = a.QIDX
LEFT JOIN T_ITEM_Q b ON b.QIDX = a.QIDX AND b.NS > a.NS
GROUP BY a.QIDX, a.QLBL, a.ITEM_ID, a.NS, t.TOT;

-- Items per band per quarter
SELECT QLBL,
       COUNT_IF(BAND = 'A') AS A, COUNT_IF(BAND = 'B') AS B,
       COUNT_IF(BAND = 'C') AS C, COUNT_IF(BAND = 'D') AS D, COUNT(*) AS ITEMS
FROM T_BAND GROUP BY QIDX, QLBL ORDER BY QIDX;

-- Items that changed band vs the previous quarter and vs 3 quarters earlier
SELECT c.QLBL,
       COUNT_IF(c.BAND <> p1.BAND) AS MOVED_VS_PREV_Q,
       COUNT_IF(c.BAND <> p3.BAND) AS MOVED_VS_3Q_AGO
FROM T_BAND c
LEFT JOIN T_BAND p1 ON p1.ITEM_ID = c.ITEM_ID AND p1.QIDX = c.QIDX - 1
LEFT JOIN T_BAND p3 ON p3.ITEM_ID = c.ITEM_ID AND p3.QIDX = c.QIDX - 3
GROUP BY c.QIDX, c.QLBL ORDER BY c.QIDX;
```

**Expected (from a local replay of the same files; Snowflake may differ by an item or two):**

| Quarter | Items | A | B | C | D | Moved vs 3 quarters earlier |
|---|---:|---:|---:|---:|---:|---:|
| 2025 Q4 | 179 | 86 | 55 | 38 | 0 | 27 |
| 2026 Q1 | 179 | 85 | 58 | 36 | 0 | 34 |
| 2026 Q2 | 179 | 88 | 55 | 36 | 0 | 33 |
| 2026 Q3 | 179 | 88 | 53 | 38 | 0 | 49 |
| 2026 Q4 | 179 | 85 | 54 | 40 | 0 | 40 |

`D` = 0 everywhere is expected with the unpatched data (see [Appendix A](#appendix-a-optional-band-d-data-patch)). Moves clearly above 0 prove the band-move story is in the data.

### Checkpoint 7

- [x] 1,424 days, Net Sales ≈ 40,588,605.49 (exact figure written down: ________).
- [x] Every expected gate appears in rejects.
- [x] Band table looks like the expected one; moves > 0.

---

## 8. Phase 8: Repoint Power BI and refresh

Both reports hard-code the Snowflake host in 7 files each (`expressions.tmdl` plus six table files). The old host is `bgwifit-jd83290.snowflakecomputing.com`. Database `MEDALLION_HIST_DB`, warehouse `MEDALLION_WH` and schema `GOLD` stay the same.

### 8.1 Close Power BI Desktop

Close both reports first. Power BI overwrites `.tmdl` files on save.

### 8.2 Replace the host (PowerShell)

Set `$new` to your host from 1.2 (lower case, `.snowflakecomputing.com`):

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied
$old = 'bgwifit-jd83290.snowflakecomputing.com'
$new = 'abcdefg-xy12345.snowflakecomputing.com'     # <-- your new host
$utf8 = New-Object System.Text.UTF8Encoding($false)
Get-ChildItem report -Recurse -Filter *.tmdl | ForEach-Object {
    $text = [System.IO.File]::ReadAllText($_.FullName)
    if ($text.Contains($old)) {
        [System.IO.File]::WriteAllText($_.FullName, $text.Replace($old, $new), $utf8)
        "patched  $($_.FullName.Substring($PWD.Path.Length + 1))"
    }
}
Select-String -Path report\*\*.SemanticModel\definition\*.tmdl, report\*\*.SemanticModel\definition\tables\*.tmdl -Pattern 'snowflakecomputing' |
    ForEach-Object { $_.Line.Trim() } | Sort-Object -Unique
```

**Expect:** 14 `patched` lines (7 for `Report`, 7 for `Report2`). The last command prints only lines with the **new** host.

The script uses .NET `ReadAllText`/`WriteAllText` on purpose. `Set-Content` in Windows PowerShell would re-encode the files and break characters like `–`.

`git diff --stat` now shows those 14 files changed. Commit them when the refresh works.

### 8.3 Refresh Report 2 (then Report 1) — sign in as `PBI_READER`

Use the password user from Phase 2.3. Do **not** sign in with your human Snowsight user (MFA will fight you).

1. Open `report\Sammit_Poudyal_Item_Location_Distribution\Report2.pbip`.
2. **Home → Refresh.** Power BI asks for credentials for the new host.
3. Choose **Database** (or Snowflake user name + password — not Microsoft account, not SSO):
   - **User name:** `PBI_READER`
   - **Password:** the password you set in Phase 2.3
4. Under **Advanced options** (if shown), set **Role** = `PBI_READER_ROLE` and **Warehouse** = `MEDALLION_WH`. The user's defaults already point there, so this is only a safety net.
5. Wait for every table to load. Row counts in Data view should match Phase 7.
6. If it still tries the old host or shows a credentials error: **File → Options and settings → Data source settings** → remove the old `bgwifit-jd83290...` entry → Refresh again.
7. Save. Repeat for `report\Sammit_Poudyal_Sales_Performance_Dashboard\Report.pbip` with the **same** `PBI_READER` credentials.

### 8.4 If Power BI still cannot sign in

| Problem | Fix |
|---|---|
| MFA / interactive login still appears | You picked your human user. Switch to **Database** credentials and type `PBI_READER` exactly. |
| `Incorrect username or password` | Reset the password in Snowsight: `USE ROLE SECURITYADMIN; ALTER USER PBI_READER SET PASSWORD = '<new password>';` then retry. |
| `not authorized` / empty tables | Phase 5 grants were skipped. Re-run the `GRANT … PBI_READER_ROLE` block at the end of Checkpoint 5 (after Gold exists). Also: `GRANT SELECT ON ALL TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;` |
| `LEGACY_SERVICE` was rejected in Phase 2 | See [Troubleshooting → Power BI password user](#power-bi-password-user). |

### 8.5 Re-run the Report 2 validation

Follow `context\report2_guide.md` **§14.3** (V1–V5) on the refreshed model and fill its evidence table. Short version:

| Check | Pass when |
|---|---|
| V1 all-period Net Sales | Power BI card = Phase 7.1 `NET_SALES` |
| V2 2026 Q4 items | ≈ Selected Quarter table Items total |
| V4 moved items 2026 Q1 → Q4 | ≈ 37, and the Page 2 "Band Moved = 1" table lists them |
| V5 drill-through | Records > 0, Band column filled |

`Band Engine` already contains the `_days` + `TREATAS` fix, so band moves show as soon as the refresh finishes.

### Checkpoint 8

- [x] 14 `.tmdl` files show the new host.
- [x] Both reports refresh without errors.
- [x] §14.3 V1–V5 pass.

---

## 9. Phase 9: After the migration

### 9.1 Choose which mode Airflow stays in

| You want | Variable | Rule |
|---|---|---|
| Normal daily runs (default) | `variables.json` → `MEDALLION_DB` | Next day to run is `2026-11-12` (high water is `2026-11-11`) |
| Extend the history the report reads | stay on `variables_hist.json` | Only run days **after** `2026-11-24`. An older `ds` rewinds Gold and deletes bulk history |

Back to daily mode:

```powershell
docker compose run --rm airflow-cli airflow variables import /opt/airflow/include/config/variables.json
docker compose run --rm airflow-cli airflow variables get medallion_config    # MEDALLION_DB
```

Keep the DAG paused unless you really want the scheduler to create a run for today.

### 9.2 Update the notes

- `context\final_state.md`: new account identifier and the date the migration passed.
- Commit `scripts\check_sf_conn.py` and the 14 `.tmdl` files. Do **not** commit `secrets\` or `.env`.

### 9.3 Cost

The warehouse suspends itself. To check usage:

```sql
USE ROLE ACCOUNTADMIN;
SHOW RESOURCE MONITORS;   -- USED_CREDITS
```

---

## Appendix A (optional): Band D data patch

**Only if you want Band D items to appear in Report 2.** With the current files, Band D is 0 in every quarter. The pipeline rejects returns (G6), and discounts never wipe out a whole item-quarter. This patch gives six low-selling Band C items a "100% discount" window, so their Net Sales in those quarters is exactly 0 and they become Band D.

Do this **after** Phase 7 passes, so you have a clean result to compare against.

> This edits `data\history\files\sales_*.csv` in place in this folder. To undo, regenerate the files (`generate_history.py`, see 6.1) and reload.

| Item | Free window | Band D in |
|---|---|---|
| 100006 | 2025-04-01 → 2025-06-30 | 2025 Q2 |
| 100005 | 2025-04-01 → 2025-09-30 | 2025 Q2, Q3 |
| 100196 | 2026-04-01 → 2026-09-30 | 2026 Q2, Q3 |
| 100195 | 2026-07-01 → 2026-11-24 | 2026 Q3, Q4 |
| 100139 | 2026-10-01 → 2026-11-24 | 2026 Q4 |
| 100056 | 2026-10-01 → 2026-11-24 | 2026 Q4 |

Every gate still passes: no rows are added or removed, quantity stays positive, `NET = SALES − DISCOUNT` holds (0 = sales − sales), and tax becomes 0 with net. Net Sales drops by about **$40,300** (about 0.1%). Report 1 totals change by that amount.

### A.1 Create `scripts\patch_band_d.py`

```python
"""Give a few low-selling items a 100%-discount ("giveaway") window so they land in Band D.

Rewrites sales_YYYYMMDD.csv in place. Idempotent: running it twice leaves the same result.

    python scripts\\patch_band_d.py data\\history\\files            # apply
    python scripts\\patch_band_d.py data\\history\\files --dry-run  # count only
"""
from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

# ITEM_ID -> list of (first_day, last_day) windows in which every sale is free (net = 0).
GIVEAWAYS: dict[str, list[tuple[date, date]]] = {
    "100006": [(date(2025, 4, 1), date(2025, 6, 30))],
    "100005": [(date(2025, 4, 1), date(2025, 9, 30))],
    "100196": [(date(2026, 4, 1), date(2026, 9, 30))],
    "100195": [(date(2026, 7, 1), date(2026, 11, 24))],
    "100139": [(date(2026, 10, 1), date(2026, 11, 24))],
    "100056": [(date(2026, 10, 1), date(2026, 11, 24))],
}

# Column positions in sales_YYYYMMDD.csv (the header row has 16 columns).
SALE_DT, ITEM_ID, SOLD_QTY, DISCOUNT, SALES, TAX, NET = 2, 4, 10, 12, 13, 14, 15


def in_window(item: str, day: date) -> bool:
    return any(a <= day <= b for a, b in GIVEAWAYS.get(item, []))


def patch_file(path: Path, dry: bool) -> int:
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    changed = 0
    for row in rows[1:]:
        if len(row) != 16:
            continue
        item = row[ITEM_ID].strip()
        if item not in GIVEAWAYS:
            continue
        try:
            day = date.fromisoformat(row[SALE_DT].strip())
            qty = float(row[SOLD_QTY])
            sales = float(row[SALES])
        except ValueError:
            continue
        # Planted defects (negative qty, blank keys) stay as the generator made them.
        if qty <= 0 or sales <= 0 or not in_window(item, day):
            continue
        new = (f"{sales:.2f}", "0.00", "0.00")  # DISCOUNT = SALES, TAX = 0, NET = 0
        if (row[DISCOUNT], row[TAX], row[NET]) != new:
            row[DISCOUNT], row[TAX], row[NET] = new
            changed += 1
    if changed and not dry:
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows(rows)
    return changed


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    folder = Path(args[0]) if args else Path("data/history/files")
    files = sorted(folder.glob("sales_*.csv"))
    if not files:
        raise SystemExit(f"No sales_*.csv in {folder}")
    total = touched = 0
    for p in files:
        n = patch_file(p, dry)
        total += n
        touched += bool(n)
    print(f"{'would change' if dry else 'changed'} {total} lines in {touched} of {len(files)} files")


if __name__ == "__main__":
    main()
```

### A.2 Run it

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied
python scripts\patch_band_d.py data\history\files --dry-run   # would change 3107 lines in 418 of 1424 files
python scripts\patch_band_d.py data\history\files             # changed 3107 lines in 418 of 1424 files
python scripts\patch_band_d.py data\history\files --dry-run   # would change 0 lines (idempotent)
```

### A.3 Reload and check

Variable must be `MEDALLION_HIST_DB`. Then repeat 6.2 (PUT), 6.3, 6.4, 6.6, 6.7, 6.8 (skip 6.5, the calendar did not change). Re-run the 7.2 band check:

| Quarter | A | B | C | D |
|---|---:|---:|---:|---:|
| 2025 Q2 | 91 | 52 | 34 | **2** |
| 2025 Q3 | 90 | 53 | 35 | **1** |
| 2026 Q2 | 88 | 54 | 36 | **1** |
| 2026 Q3 | 87 | 53 | 37 | **2** |
| 2026 Q4 | 84 | 54 | 38 | **3** |

D is 0 in every other quarter. Then refresh Power BI. Report 2 Page 1 with 2026 Q4 shows 3 Band D items. Update the expected values in `report2_guide.md` §14.3 (V1 total drops by about $40,300; V4 moves rise to about 41).

---

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `check_sf_conn.py`: `JWT token is invalid` | Public key in Snowflake does not match `secrets\rsa_key.p8` | Redo 2.1, then in Snowsight: `USE ROLE SECURITYADMIN; ALTER USER AIRFLOW_SVC SET RSA_PUBLIC_KEY = '<one-line body>';` |
| `check_sf_conn.py` prints the **old** account, or `account not found` | Connection not overwritten, or wrong `account` value | Fix `account` (no `https://`, no `.snowflakecomputing.com`), re-run 3.3 **with** `--overwrite` |
| `InvalidToken` reading a connection | `FERNET_KEY` in `.env` changed | Put the old key back, or re-import the connections after changing it |
| `Role 'MEDALLION_ROLE' does not exist or not authorized` | Bootstrap not run fully | Re-run `00_bootstrap.sql` as `ACCOUNTADMIN` (safe to re-run) |
| `Database 'MEDALLION_HIST_DB' does not exist or not authorized` | 5.1 skipped | Run 5.1 as `SYSADMIN` |
| `Insufficient privileges to operate on schema` | Schemas created by a different role | Drop that schema as `SYSADMIN`, then re-run 5.3 so `MEDALLION_ROLE` creates it |
| Day run fails at `wait_for_files` | Landing files not written | Check `data\landing\` has the 4 files for that date; check `fs_landing` was imported in 3.3 |
| Day run fails on a gate | Real data problem for that day | Open the red task log; the `AirflowFailException` names the gate. Fix, then re-run the same `dags test` |
| `put_history_files.py`: `Refuse PUT` | Variable is in daily mode | Redo 5.2 |
| Silver identity query returns rows | Bronze incomplete | Re-run `10_bronze_copy.sql`, then `20_silver.sql` |
| Recon `FAIL` on some days | An earlier worksheet skipped or partial | Re-run from `30` through `50` in order |
| `MEDALLION_DB` count changed during Phase 6 | Something ran with the daily Variable | Stop. Check the Variable. Re-run Phase 4 days if needed (they are idempotent) |
| Power BI credentials error | Old host still cached | Data source settings → remove old host → Refresh |
| Power BI loads empty tables / `not authorized` | Missing HIST grants, or wrong user | Sign in as `PBI_READER`; re-run Checkpoint 5 grants for `PBI_READER_ROLE` on `MEDALLION_HIST_DB.GOLD` |
| Power BI MFA loop | Signed in as your human user | Use Database credentials: `PBI_READER` + Phase 2.3 password |
| Port 8080 already in use | Another Airflow stack running | `docker ps`, stop the other stack |

### Power BI password user

`TYPE = LEGACY_SERVICE` is what lets `PBI_READER` use a password without MFA. If your account rejects that type:

1. Check whether `CREATE USER … TYPE = SERVICE` with a password is allowed on your edition (Snowflake is changing service-user rules). Prefer whatever the current docs call a **password / programmatic** user that Power BI can use with Database credentials.
2. As a last resort for a short demo, you can try setting a password on your human user and hope Power BI completes MFA once — that is brittle. Prefer fixing `PBI_READER`.
3. To rotate the password later:

```sql
USE ROLE SECURITYADMIN;
ALTER USER PBI_READER SET PASSWORD = '<new long random password>';
```

Then update the saved credentials in Power BI (**Data source settings → Edit permissions**).

### New key pair

Only if you want to rotate keys. Git for Windows ships `openssl`:

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied
$openssl = "$env:ProgramFiles\Git\usr\bin\openssl.exe"   # or "$env:LOCALAPPDATA\Programs\Git\usr\bin\openssl.exe"
& $openssl genrsa -out secrets\rsa_key.pem 2048
& $openssl pkcs8 -topk8 -inform PEM -in secrets\rsa_key.pem -out secrets\rsa_key.p8 -nocrypt
& $openssl rsa -in secrets\rsa_key.p8 -pubout -out secrets\rsa_key.pub
Remove-Item secrets\rsa_key.pem
```

Then redo 2.1 and run the `ALTER USER AIRFLOW_SVC SET RSA_PUBLIC_KEY = ...` statement. No Airflow change is needed: the connection points at the same file path.

---

## Final checklist

**Account and Airflow**

- [ ] Account identifier and host written down (Phase 1).
- [ ] Bootstrap done; `AIRFLOW_SVC` has a key fingerprint (Phase 2.2).
- [ ] `PBI_READER` created with a password; password stored privately (Phase 2.3).
- [ ] `check_sf_conn.py` shows the new account (Phase 3).

**Daily ETL (MEDALLION_DB)**

- [ ] 2026-11-10 and 2026-11-11 green; `ROW_DIFF` 0; recon 10 / 10 PASS (Phase 4).
- [ ] G12 rejects on day 1, G3 rejects on day 2.
- [ ] `LIVE_FCT_SALES` recorded and unchanged through Phase 6.

**History (MEDALLION_HIST_DB)**

- [ ] 5,696 files on the stage; Bronze 1,424 days (Phase 6).
- [ ] Silver identity 0 rows; dims clean; 1008 moves to Portland.
- [ ] G7–G10 clean; recon 7,120 / 0 failed; high water 2026-11-24.
- [ ] Net Sales ≈ 40,588,605.49; band table shows moves (Phase 7).

**Reports**

- [ ] 14 `.tmdl` files on the new host; both reports refresh as `PBI_READER` (Phase 8).
- [ ] Report 2 §14.3 V1–V5 pass.
- [ ] Variable back to `variables.json` if you are leaving history mode (Phase 9).
