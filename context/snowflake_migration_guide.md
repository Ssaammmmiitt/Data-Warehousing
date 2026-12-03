# Snowflake migration guide (old trial account → new account)

**Goal:** rebuild the whole project (pipeline, Gold data, Power BI) on a **new Snowflake account** before the old trial expires, and change the **data** so Report 2 can show **Band D** and **band moves**.

**Safety contract:** this guide is read-only for your current setup. Nothing in `copied\` is edited. You do all the work in a **second folder** (`copied_sf2\`). The old account, old Airflow, and old Power BI report keep working until you decide to stop using them.

This file is the only thing created for the guide. Scripts and SQL you need are pasted below, so you create them **in the new folder**.

---

## Contents

0. [Read this first: what moves and how](#0-read-this-first-what-moves-and-how)
1. [Finding: why there is no Band D and no band move](#1-finding-why-there-is-no-band-d-and-no-band-move)
2. [Step 1: Capture a baseline in the OLD account](#2-step-1-capture-a-baseline-in-the-old-account-read-only)
3. [Step 2: Test the DAX cause (no model change)](#3-step-2-test-the-dax-cause-no-model-change)
4. [Step 3: Make the working copy](#4-step-3-make-the-working-copy)
5. [Step 4: Create the new Snowflake account](#5-step-4-create-the-new-snowflake-account)
6. [Step 5: Keys and connection file](#6-step-5-keys-and-connection-file)
7. [Step 6: Bootstrap the new account](#7-step-6-bootstrap-the-new-account)
8. [Step 7: Start Airflow on the copy and test the connection](#8-step-7-start-airflow-on-the-copy-and-test-the-connection)
9. [Step 8: Point Airflow at the history database and create the tables](#9-step-8-point-airflow-at-the-history-database-and-create-the-tables)
10. [Step 9: Load the history (Phases 5 to 9)](#10-step-9-load-the-history-phases-5-to-9)
11. [Step 10: Parity check against the baseline](#11-step-10-parity-check-against-the-baseline)
12. [Step 11: Change the data (Band D)](#12-step-11-change-the-data-band-d)
13. [Step 12: Repoint Power BI and fix the Band Engine](#13-step-12-repoint-power-bi-and-fix-the-band-engine)
14. [Step 13: Final acceptance checklist](#14-step-13-final-acceptance-checklist)
15. [Cleanup, cost, and retiring the old account](#15-cleanup-cost-and-retiring-the-old-account)
16. [Troubleshooting](#16-troubleshooting)
17. [Learning notes](#17-learning-notes)

---

## 0. Read this first: what moves and how

### 0.1 Rebuild, do not copy

Everything in Snowflake for this project can be **rebuilt from files that already sit on your disk**. So the migration is a **rebuild**, not an export/import of tables.

| Thing | Where it lives | How it gets to the new account |
|---|---|---|
| Source CSVs (5,696 files, 1,424 days) | `data\history\files\` (371 MB) | `put_history_files.py` uploads them to the new internal stage |
| Calendar seed (2023-01-01 → 2027-12-31) | `data\seed\seed_dim_day.csv` | `put_seed_dim_day.py` |
| Bronze / Silver / Gold / Audit tables | Snowflake only | Rebuilt by the bulk worksheets `include\sql\bulk\10`–`50` |
| Warehouse, roles, service user, schemas | Snowflake only | `include\sql\setup\00_bootstrap.sql` |
| Airflow connection + Variable | Airflow metadata DB | `connections.json` + `variables_hist.json` import |
| Power BI semantic model | `report\...\*.tmdl` | Change the host name in 7 files per report |
| Surrogate keys (`*_KY`) | Gold tables | **Will be different** (new sequences). Business totals stay the same |
| `AUDIT.C_BATCH_LOG` (Airflow run history) | Snowflake only | **Not migrated.** It is only a log of old runs |

Why not export the tables? Gold has about a million sales lines. Snowsight cannot download that, and re-importing would skip the SCD2 logic you built. Rebuilding is deterministic, costs a few credits, and proves the pipeline works on a clean account.

### 0.2 The two-folder rule

| Folder | Role | Touched? |
|---|---|---|
| `...\Bootcamp\copied` | Current project, current account | **No** |
| `...\Bootcamp\copied_sf2` | Working copy for the new account | Yes |

### 0.3 Order of work (do not skip the first three)

1. Capture the baseline in the **old** account (Step 1).
2. Test the DAX cause on the **old** model (Step 2). Both only read.
3. Make the copy (Step 3), then build the new account (Steps 4 to 9).
4. Check parity with the baseline (Step 10), then change the data (Step 11), then Power BI (Step 12).

Do Steps 1 and 2 **first** because the old account is the only place the "before" numbers exist.

---

## 1. Finding: why there is no Band D and no band move

You asked two questions. The answers are different, and one of them is **not** a data problem.

### 1.1 Band D: a real data gap

Band D means an item had at least one sales line in the quarter but its Net Sales is **zero or negative**.

In the current data this cannot happen:

| Cause | Where |
|---|---|
| Returns (negative `SOLD_QTY`) are rejected by gate **G6** | `include\sql\bulk\20_silver.sql` (`SOLD_QTY <= 0`) |
| Discount is capped at the line amount, and most discounts are 10% to 40% | `generate_complex.py` `build_sales`: `discount = min(..., sales_amt)` |
| Each item sells many lines every quarter (hundreds for the slowest regular items) | so the lowest item-quarter is still about **$30** |

I replayed the generated files locally. Item-quarter Net Sales never drops below about $30, so **Band D is 0 in every quarter**.

Fix: add a few **"giveaway" windows** where every line of an item is 100% discounted (net = 0). The line still exists, so the item still counts as "has sales", and its Net Sales is 0, which makes it Band D. This is Step 11.

### 1.2 Band moves: the data is fine, the measure is wrong

I computed ABC bands per quarter from the same files. Items **do** change band all the time:

| Quarter | Items | A | B | C | D | Moved vs previous quarter | Moved vs 3 quarters earlier |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2023 Q1 | 179 | 82 | 54 | 43 | 0 | n/a | n/a |
| 2023 Q2 | 179 | 86 | 53 | 40 | 0 | 24 | n/a |
| 2023 Q3 | 179 | 85 | 54 | 40 | 0 | 20 | n/a |
| 2023 Q4 | 179 | 84 | 53 | 42 | 0 | 19 | 27 |
| 2024 Q1 | 179 | 88 | 52 | 39 | 0 | 19 | 26 |
| 2024 Q2 | 189 | 93 | 56 | 40 | 0 | 21 | 13 |
| 2024 Q3 | 189 | 94 | 57 | 38 | 0 | 19 | 26 |
| 2024 Q4 | 189 | 91 | 57 | 41 | 0 | 22 | 27 |
| 2025 Q1 | 179 | 88 | 54 | 37 | 0 | 25 | 29 |
| 2025 Q2 | 179 | 91 | 52 | 36 | 0 | 26 | 32 |
| 2025 Q3 | 179 | 90 | 53 | 36 | 0 | 21 | 32 |
| 2025 Q4 | 179 | 86 | 55 | 38 | 0 | 30 | 27 |
| 2026 Q1 | 179 | 85 | 58 | 36 | 0 | 27 | 34 |
| 2026 Q2 | 179 | 88 | 55 | 36 | 0 | 27 | 33 |
| 2026 Q3 | 179 | 88 | 53 | 38 | 0 | 28 | 49 |
| 2026 Q4 (to 24 Nov) | 179 | 85 | 54 | 40 | 0 | 25 | 40 |

"Moved" means the item has a band in both quarters and the two bands differ. This is a local replica of the gates, so Snowflake may differ by an item or two. Step 1 gets the authoritative numbers from Snowflake.

So why did your report show zero moves? Look at the 20 rows you pasted. For every item, `Label Q4`, `First Q`, and `Last Q` were identical. I compared them with the local replica:

| Item | Band you saw | Local band in 2026 Q4 | Local band over **all** 2023-2026 |
|---|---:|---:|---:|
| 100183 | 3 | 1 | 3 |
| 100185 | 1 | 3 | 1 |
| 100193 | 3 | 2 | 3 |
| 100191 | 3 | 2 | 3 |
| 100194 | 2 | 3 | 2 |

All 20 rows match the **all-period** ranking, not the quarter ranking. So `Band Engine` is ranking items over the whole history and ignoring the quarter. Then First Q and Last Q are always equal, and `Band Moved` is always 0.

The cause is one line in `Band Engine`:

```dax
REMOVEFILTERS ( FCT_SALES )
```

`FCT_SALES` is the fact table at the centre of the star. Clearing a fact table in `CALCULATE` also clears the filters that arrive from the tables around it (item, location, **day**). The measure then restores item and location with `ALLSELECTED(...)` but never restores the **day** filter. So net sales is summed over all days.

This is fixed in Step 12 (a three-line change). You can **prove** the cause now, without changing anything, in Step 2.

> **Summary:** Band D needs a data change (Step 11). Band moves need a measure fix (Step 12). The data already has about 25 moves per quarter.

---

## 2. Step 1: Capture a baseline in the OLD account (read-only)

Run these in **Snowsight on the old account**. They only read. Save the output (screenshot, or copy into a text file in `copied_sf2\context\baseline_old_account.txt` once the copy exists).

```sql
USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;

-- 1a. Row counts and totals
SELECT 'FCT_SALES' AS T, COUNT(*) AS N, ROUND(SUM(NET_SALES_AMT), 2) AS NET_SALES,
       MIN(SALE_DT) AS MIN_DT, MAX(SALE_DT) AS MAX_DT FROM GOLD.FCT_SALES
UNION ALL SELECT 'FCT_INVENTORY', COUNT(*), NULL, NULL, NULL FROM GOLD.FCT_INVENTORY
UNION ALL SELECT 'FCT_PRICE',     COUNT(*), NULL, NULL, NULL FROM GOLD.FCT_PRICE
UNION ALL SELECT 'DIM_ITEM',      COUNT(*), NULL, NULL, NULL FROM GOLD.DIM_ITEM
UNION ALL SELECT 'DIM_LOCN',      COUNT(*), NULL, NULL, NULL FROM GOLD.DIM_LOCN
UNION ALL SELECT 'DIM_CUSTOMER',  COUNT(*), NULL, NULL, NULL FROM GOLD.DIM_CUSTOMER
UNION ALL SELECT 'DIM_DAY',       COUNT(*), NULL, NULL, NULL FROM GOLD.DIM_DAY
UNION ALL SELECT 'AGG_DAILY',     COUNT(*), NULL, NULL, NULL FROM GOLD.AGG_DAILY_ITEM_LOCN_SALES
UNION ALL SELECT 'STG_SALES',     COUNT(*), NULL, NULL, NULL FROM BRONZE.STG_SALES
UNION ALL SELECT 'TMP_SALES_LINE',COUNT(*), NULL, NULL, NULL FROM SILVER.TMP_SALES_LINE;

-- 1b. Rejects by gate
SELECT GATE_ID, OBJECT_NM, COUNT(*) AS REJECTS
FROM AUDIT.C_REJ_TABLE GROUP BY 1, 2 ORDER BY 1, 2;

-- 1c. Recon and high water
SELECT COUNT(*) AS CHECK_ROWS, COUNT_IF(STATUS <> 'PASS') AS FAILED FROM AUDIT.RECON_DAILY_CHECKS;
SELECT LAYER, MAX(LAST_LOAD_DT) AS HIGH_WATER FROM AUDIT.C_LOAD_DATES GROUP BY 1;

-- 1d. SCD2 proof
SELECT COUNT(*) AS ITEM_VERSIONS, COUNT(DISTINCT ITEM_ID) AS ITEMS FROM GOLD.DIM_ITEM;
SELECT LOCN_ID, EFFECTIVE_START_DT, EFFECTIVE_END_DT, CURRENT_FLG
FROM GOLD.DIM_LOCN WHERE LOCN_ID = '1008' ORDER BY 2;
```

### 2.1 The authoritative band check (reuse this later)

This reproduces the report's ABC rule in SQL. It does not use DAX, so it tells you what the **data** says.

```sql
USE ROLE MEDALLION_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;

-- Net sales and line count per item per quarter (natural ITEM_ID, so SCD2 versions merge)
CREATE OR REPLACE TEMPORARY TABLE T_ITEM_Q AS
SELECT d.YEAR_NUM * 4 + d.QUARTER_NUM AS QIDX,
       d.YEAR_NUM || ' Q' || d.QUARTER_NUM AS QLBL,
       i.ITEM_ID,
       SUM(f.NET_SALES_AMT) AS NS,
       COUNT(*) AS LINES
FROM GOLD.FCT_SALES f
JOIN GOLD.DIM_DAY  d ON d.DAY_KY  = f.DAY_KY
JOIN GOLD.DIM_ITEM i ON i.ITEM_KY = f.ITEM_KY
GROUP BY 1, 2, 3;

-- Rank: add up Net Sales of items strictly higher, compare with 80% / 95% of the positive total
CREATE OR REPLACE TEMPORARY TABLE T_BAND AS
SELECT a.QIDX, a.QLBL, a.ITEM_ID, a.NS,
       CASE WHEN a.NS <= 0 THEN 'D'
            WHEN COALESCE(SUM(b.NS), 0) < 0.80 * t.TOT THEN 'A'
            WHEN COALESCE(SUM(b.NS), 0) < 0.95 * t.TOT THEN 'B'
            ELSE 'C' END AS BAND
FROM T_ITEM_Q a
JOIN (SELECT QIDX, SUM(IFF(NS > 0, NS, 0)) AS TOT FROM T_ITEM_Q GROUP BY 1) t
  ON t.QIDX = a.QIDX
LEFT JOIN T_ITEM_Q b ON b.QIDX = a.QIDX AND b.NS > a.NS
GROUP BY a.QIDX, a.QLBL, a.ITEM_ID, a.NS, t.TOT;

-- Items per band per quarter
SELECT QLBL,
       COUNT_IF(BAND = 'A') AS A, COUNT_IF(BAND = 'B') AS B,
       COUNT_IF(BAND = 'C') AS C, COUNT_IF(BAND = 'D') AS D, COUNT(*) AS ITEMS
FROM T_BAND GROUP BY QIDX, QLBL ORDER BY QIDX;

-- Items that changed band (both quarters present, bands differ)
SELECT c.QLBL,
       COUNT_IF(c.BAND <> p1.BAND) AS MOVED_VS_PREV_Q,
       COUNT_IF(c.BAND <> p3.BAND) AS MOVED_VS_3Q_AGO
FROM T_BAND c
LEFT JOIN T_BAND p1 ON p1.ITEM_ID = c.ITEM_ID AND p1.QIDX = c.QIDX - 1
LEFT JOIN T_BAND p3 ON p3.ITEM_ID = c.ITEM_ID AND p3.QIDX = c.QIDX - 3
GROUP BY c.QIDX, c.QLBL ORDER BY c.QIDX;
```

**Expect (old account, before any change):** `D` = 0 in every row, and `MOVED_*` clearly above 0 (about 20 to 50). If that is what you see, the data really has moves, and the report is the problem.

The ranking uses `b.NS > a.NS` (strictly higher), exactly like `Band Engine`. Equal values share the same band.

---

## 3. Step 2: Test the DAX cause (no model change)

Open your **current** `Report2.pbip` in Power BI Desktop → **DAX query view** (the left-hand icon with `{ }`). Paste and **Run**. `DEFINE MEASURE` only exists inside this query. It does not change your model.

```dax
DEFINE
    MEASURE _Measures[NS Old Way] =
        VAR _id = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
        RETURN
            CALCULATE ( [Net Sales], REMOVEFILTERS ( FCT_SALES ), DIM_ITEM[ITEM_ID] = _id )
    MEASURE _Measures[NS Keep Day] =
        VAR _id   = SELECTEDVALUE ( DIM_ITEM[ITEM_ID] )
        VAR _days = VALUES ( DIM_DAY[DAY_KY] )
        RETURN
            CALCULATE (
                [Net Sales],
                REMOVEFILTERS ( FCT_SALES ),
                DIM_ITEM[ITEM_ID] = _id,
                TREATAS ( _days, DIM_DAY[DAY_KY] )
            )

EVALUATE
CALCULATETABLE (
    SUMMARIZECOLUMNS (
        DIM_ITEM[ITEM_ID],
        "Plain",    [Net Sales],
        "Old Way",  [NS Old Way],
        "Keep Day", [NS Keep Day]
    ),
    TREATAS ( { "100183", "100185", "100193", "100191", "100194" }, DIM_ITEM[ITEM_ID] ),
    DIM_DAY[Quarter Index] = 8108      -- 2026 Q4 = 2026 * 4 + 4
)
ORDER BY DIM_ITEM[ITEM_ID]
```

**Expected (approximately; my local replica rounds a little differently):**

| ITEM_ID | Plain | Old Way | Keep Day |
|---|---:|---:|---:|
| 100183 | ~14,015 | ~30,786 | ~14,015 |
| 100185 | ~2,066 | ~150,531 | ~2,066 |
| 100193 | ~3,392 | ~56,750 | ~3,392 |
| 100191 | ~4,177 | ~51,113 | ~4,177 |
| 100194 | ~2,740 | ~70,084 | ~2,740 |

- **`Old Way` = all-period totals, `Keep Day` = `Plain` (quarter totals):** cause confirmed. Apply the fix in Step 12.
- **`Old Way` also equals `Plain`:** my theory is wrong. Stop and send me the output. Do not apply Step 12.

---

## 4. Step 3: Make the working copy

Stop the old Airflow so ports 8080 and 8025 are free. **Do not** add `-v` (that would delete the old Airflow database).

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied
docker compose down
```

Copy the project (everything except Git history and logs):

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp
robocopy copied copied_sf2 /E /XD .git logs __pycache__ /NFL /NDL
New-Item -ItemType Directory copied_sf2\logs -Force | Out-Null
cd copied_sf2
```

**Observe:** `copied_sf2\` has `data\history\files` with **5696** files:

```powershell
(Get-ChildItem data\history\files\*.csv).Count    # 5696
```

Give the copy its own Docker identity. `docker-compose.yaml` starts with `name: airflow-medallion`. If both folders use that name they share one Postgres volume (one metadata DB). In the **copy only**, edit line 47:

```yaml
name: airflow-medallion-sf2
```

Check you are in the copy before every command that writes:

```powershell
(Get-Location).Path     # must end with \copied_sf2
```

**Checkpoint 3:** the old folder is unchanged. Compare `(Get-ChildItem C:\Users\sammit.poudyal\Desktop\Bootcamp\copied -Recurse -File).Count` before and after if you want proof.

---

## 5. Step 4: Create the new Snowflake account

1. Go to [signup.snowflake.com](https://signup.snowflake.com) and create a trial account.
2. **Edition:** Standard is enough (you use no Enterprise features). **Cloud and region:** any. Pick one close to you.
3. Log in to Snowsight as the account's first user. It holds `ACCOUNTADMIN`.
4. Run this in a worksheet and write the result down:

```sql
SELECT CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME() AS ACCOUNT_IDENTIFIER;
```

Example: `ABCDEFG-XY12345`. This is `<ORGNAME>-<ACCOUNTNAME>`. Use it **without** `.snowflakecomputing.com` in Airflow. Power BI needs the full host name (Step 12).

> Keep the old account open until the end of Step 14. You will compare against it.

---

## 6. Step 5: Keys and connection file

### 6.1 Key pair

You may **reuse** your existing `secrets\rsa_key.p8` and `rsa_key.pub` (they are already in the copy). The new account just needs the public half. For learning, generating a fresh pair is better practice:

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied_sf2
$openssl = "$env:LOCALAPPDATA\Programs\Git\usr\bin\openssl.exe"
& $openssl genrsa -out secrets\rsa_key.pem 2048
& $openssl pkcs8 -topk8 -inform PEM -in secrets\rsa_key.pem -out secrets\rsa_key.p8 -nocrypt
& $openssl rsa -in secrets\rsa_key.p8 -pubout -out secrets\rsa_key.pub
Remove-Item secrets\rsa_key.pem
```

Get the one-line public key body for SQL (this prints it, so do not paste it anywhere public):

```powershell
(Get-Content secrets\rsa_key.pub | Where-Object { $_ -notmatch '-----' }) -join ''
```

### 6.2 Connection file

Edit `copied_sf2\secrets\connections.json`. Only `account` changes:

```json
"extra": {
  "account": "ABCDEFG-XY12345",
  "warehouse": "MEDALLION_WH",
  "database": "MEDALLION_DB",
  "role": "MEDALLION_ROLE",
  "private_key_file": "/opt/airflow/secrets/rsa_key.p8"
}
```

Leave `FERNET_KEY` in `.env` as it is. Because the copy has a new Postgres volume, you will import the connections again, so the same key works.

**Never commit:** `.env`, `secrets\*`, `*.p8`. They are already in `.gitignore`.

---

## 7. Step 6: Bootstrap the new account

### 7.1 Create warehouse, database, role, service user

1. In the new account's Snowsight, open a SQL worksheet as `ACCOUNTADMIN`.
2. Paste `copied_sf2\include\sql\setup\00_bootstrap.sql`.
3. Replace **both** `<PASTE_PUBLIC_KEY_BODY>` with the one-line key from 6.1.
4. **Run All.**

**Observe:** `SHOW SCHEMAS IN DATABASE MEDALLION_DB` lists `AUDIT`, `BRONZE`, `GOLD`, `SILVER`. `DESC USER AIRFLOW_SVC` shows `TYPE = SERVICE` and an `RSA_PUBLIC_KEY_FP` starting with `SHA256:`.

### 7.2 Create the history database

On the old account, `MEDALLION_HIST_DB` was a **clone** of `MEDALLION_DB`, then emptied. On a new account there is nothing to clone, so create it directly:

```sql
USE ROLE SYSADMIN;
CREATE DATABASE IF NOT EXISTS MEDALLION_HIST_DB
    COMMENT = 'History 2023-today; bulk ETL + Power BI';
GRANT USAGE, CREATE SCHEMA ON DATABASE MEDALLION_HIST_DB TO ROLE MEDALLION_ROLE;
SHOW DATABASES LIKE 'MEDALLION%';
```

**Checkpoint 7:** two databases: `MEDALLION_DB`, `MEDALLION_HIST_DB`.

> Why two? `MEDALLION_DB` is the "live daily" database, and the history guide forbids loading history into it. In the new account it stays empty. It must exist because the connection's default database is `MEDALLION_DB`.

---

## 8. Step 7: Start Airflow on the copy and test the connection

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied_sf2
docker compose up airflow-init
docker compose up -d
docker compose ps
```

**Observe:** after one to two minutes every service shows `healthy`. UI: <http://localhost:8080> (`airflow` / `airflow`). Set the UI timezone to **UTC**.

Import the connections and the history Variable:

```powershell
docker compose run --rm airflow-cli airflow connections import /opt/airflow/secrets/connections.json
docker compose run --rm airflow-cli airflow variables import /opt/airflow/include/config/variables_hist.json
docker compose run --rm airflow-cli airflow variables get medallion_config
```

**Observe:** the Variable shows `"database": "MEDALLION_HIST_DB"` and `archive_hist`.

### 8.1 Smoke test (create this file in the copy)

Create `copied_sf2\scripts\check_sf_conn.py`:

```python
"""Smoke test: who am I on the new Snowflake account?"""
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
    cur.execute(
        "SELECT CURRENT_USER(), CURRENT_ROLE(), CURRENT_WAREHOUSE(), CURRENT_DATABASE(), "
        "CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME()"
    )
    print(cur.fetchone())
    cur.close()
    conn.close()


main()
```

Run it:

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/check_sf_conn.py
```

**Expect:** `('AIRFLOW_SVC', 'MEDALLION_ROLE', 'MEDALLION_WH', 'MEDALLION_DB', 'ABCDEFG-XY12345')`.

If this fails, fix it now. See [Troubleshooting](#16-troubleshooting).

---

## 9. Step 8: Point Airflow at the history database and create the tables

The DAG's first task (`setup_platform`) creates the schemas and every table. Run **one** day through it, with the Variable set to HIST:

```powershell
docker compose run --rm airflow-cli airflow dags pause retail_medallion_daily
docker compose run --rm airflow-cli airflow dags test retail_medallion_daily 2023-01-01
```

Verify in Snowsight:

```sql
USE ROLE MEDALLION_ROLE;
USE DATABASE MEDALLION_HIST_DB;
SHOW SCHEMAS IN DATABASE MEDALLION_HIST_DB;     -- AUDIT, BRONZE, GOLD, SILVER
SELECT COUNT(*) FROM GOLD.FCT_SALES;             -- ~one day of lines
SELECT COUNT(*) FROM MEDALLION_DB.GOLD.FCT_SALES; -- error (no table): MEDALLION_DB stays empty
```

> You can skip the old Phase 3 (six parity days). That phase only proved the bulk SQL equals the DAG. You already proved it once. Step 10 proves the whole migration instead.

The history bulk worksheets truncate every table before loading, so the one day you just loaded is harmless. For a clean slate you can also run the truncate block in `context\history_bulk_guide.md` (Phase 5, Step B, Option 2).

---

## 10. Step 9: Load the history (Phases 5 to 9)

These are the same phases as `context\history_bulk_guide.md`. The verify queries are in that file. This section is the checklist with the new-account details.

### 10.1 PUT the files (PowerShell)

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/put_history_files.py
```

It refuses to run if the Variable database is `MEDALLION_DB`. It uploads 5,696 gzip files to `@MEDALLION_HIST_DB.BRONZE.MY_INT_STAGE/history/`. Allow several minutes.

```sql
USE DATABASE MEDALLION_HIST_DB;
LIST @BRONZE.MY_INT_STAGE/history/ PATTERN = '.*sales_20230101.*';   -- 1 file
```

### 10.2 Bronze, Silver, Gold (Snowsight, as `MEDALLION_ROLE`)

Open each file from `copied_sf2\include\sql\bulk\` in a worksheet and **Run All**, in this order:

| # | File | Then run | Pass when |
|---:|---|---|---|
| 1 | `10_bronze_copy.sql` | `V10_verify_bronze.sql` | ~1,424 ingest days per table |
| 2 | `20_silver.sql` | `V20_verify_silver.sql` | identity query returns **0 rows** |
| 3 | PowerShell: `put_seed_dim_day.py` | n/a | upload OK |
| 4 | `25_dim_day.sql` | n/a | ~1,826 rows, 2023-01-01 to 2027-12-31 |
| 5 | `30_gold_dims_scd2.sql` | `V30_verify_dims_facts.sql` (dims part) | no duplicate current keys; `1008` moves to Portland |
| 6 | `40_gold_facts.sql` | `V30_verify_dims_facts.sql` (facts part) | G7/G8/G9/G10 queries return 0 |
| 7 | `50_recon_and_high_water.sql` | the Phase 9 verify block | `FAILED` = 0; fail list empty |

Step 3 command:

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/put_seed_dim_day.py
```

Do **not** run `00_clone_and_empty.sql` on the new account. It clones `MEDALLION_DB` and is for the old setup.

**Stop rules (same as the history guide):**
- identity query returns rows → stop, fix Silver.
- any G7/G8/G9/G10 query returns rows → stop.
- any recon `FAIL` → do not set the high water.

### 10.3 Phase 11: report readiness

```sql
USE DATABASE MEDALLION_HIST_DB;
SELECT COUNT(*), COUNT_IF(SIZE_NM IS NULL OR COLOUR_NM IS NULL) AS MISSING
FROM GOLD.DIM_ITEM WHERE CURRENT_FLG;    -- MISSING = 0
```

---

## 11. Step 10: Parity check against the baseline

Run the Step 1 queries (1a to 1d) on the **new** account and compare to what you saved.

| Check | Must match old account? |
|---|---|
| `COUNT` of FCT_SALES, FCT_INVENTORY, FCT_PRICE, DIM_*, AGG, STG_SALES, TMP_SALES_LINE | **Yes, exactly** |
| `SUM(NET_SALES_AMT)`, min/max `SALE_DT` | **Yes, exactly** |
| Rejects per gate (`C_REJ_TABLE`) | **Yes, exactly** |
| `RECON_DAILY_CHECKS` rows and `FAILED = 0` | **Yes** |
| `DIM_ITEM` versions vs distinct items | **Yes** |
| Store 1008 Spokane → Portland | **Yes** (2026-11-13) |
| Surrogate `*_KY` values | **No**, they are new sequences. Do not compare them |

Also run the **2.1 band check** on the new account. It should reproduce the old numbers: `D` = 0, moves above 0.

**Checkpoint 11:** if every "Yes" row matches, the migration is complete and correct. Everything after this is optional improvement. If something does not match, do not continue to Step 11. See Troubleshooting.

Remember this is also your last good moment to compare with the old account.

---

## 12. Step 11: Change the data (Band D)

You change **only the source CSV files** in the **copy**. The pipeline code, gates and SQL stay as they are.

### 12.1 What the change does

For six low-selling Band C items, every sale in a chosen window becomes a **100% discount**: `DISCOUNT_AMT = SALES_AMT`, `TAX_AMT = 0`, `NET_SALES_AMT = 0`.

| Item | Free window | Calendar quarters | Band D in |
|---|---|---|---|
| 100006 | 2025-04-01 → 2025-06-30 | 2025 Q2 | 2025 Q2 |
| 100005 | 2025-04-01 → 2025-09-30 | 2025 Q2-Q3 | 2025 Q2, Q3 |
| 100196 | 2026-04-01 → 2026-09-30 | 2026 Q2-Q3 | 2026 Q2, Q3 |
| 100195 | 2026-07-01 → 2026-11-24 | 2026 Q3-Q4 | 2026 Q3, Q4 |
| 100139 | 2026-10-01 → 2026-11-24 | 2026 Q4 | 2026 Q4 |
| 100056 | 2026-10-01 → 2026-11-24 | 2026 Q4 | 2026 Q4 |

I picked these because they are the lowest-selling items with sales in **every** quarter, none is a lifecycle, growing, fading, or protected item (`100045`, `100101`), and they are all Band C. So the change moves very little money.

Why it passes every gate:

| Gate | Why it still passes |
|---|---|
| Identity `STG = TMP + QUAR` | no rows are added or removed |
| G6 (`SOLD_QTY <= 0`) | quantity is unchanged and positive |
| `NET = SALES - DISCOUNT` check (`20_silver.sql`) | net 0 = sales − discount ✓ |
| G12 outliers | net 0 is below `max_line_net_amt`; price is unchanged |
| G11 recon | net in the file and net in Gold agree |

### 12.2 What you should see (simulated)

I patched a scratch copy and recomputed the bands. Treat these as expected values, then confirm in Snowflake.

| Quarter | A | B | C | D |
|---|---:|---:|---:|---:|
| 2025 Q1 | 88 | 54 | 37 | 0 |
| 2025 Q2 | 91 | 52 | 34 | **2** |
| 2025 Q3 | 90 | 53 | 35 | **1** |
| 2025 Q4 | 86 | 55 | 38 | 0 |
| 2026 Q1 | 85 | 58 | 36 | 0 |
| 2026 Q2 | 88 | 54 | 36 | **1** |
| 2026 Q3 | 87 | 53 | 37 | **2** |
| 2026 Q4 | 84 | 54 | 38 | **3** |

Moves you will be able to see with 2026 Q4 selected (First Q = 2026 Q1, Last Q = 2026 Q4):

- about **41 items** change band;
- **3** of them go from C to D (`100056`, `100139`, `100195`);
- `100196` goes from D (2026 Q3) back to C in 2026 Q4, so compare Q3 to Q4 for a D-to-C example.

The patch removes about **$40,300** of net sales (about 0.1% of the clean total). Report 1 totals change by that amount. This is expected.

### 12.3 Create the patch script (in the copy)

Create `copied_sf2\scripts\patch_band_d.py`:

```python
"""Give a few low-selling items a 100%-discount ("giveaway") window so they land in Band D.

Rewrites sales_YYYYMMDD.csv in place, so run it on the COPY of the project only.
Idempotent: running it twice leaves the same result.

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
    "100006": [(date(2025, 4, 1), date(2025, 6, 30))],     # 2025 Q2
    "100005": [(date(2025, 4, 1), date(2025, 9, 30))],     # 2025 Q2-Q3
    "100196": [(date(2026, 4, 1), date(2026, 9, 30))],     # 2026 Q2-Q3
    "100195": [(date(2026, 7, 1), date(2026, 11, 24))],    # 2026 Q3-Q4
    "100139": [(date(2026, 10, 1), date(2026, 11, 24))],   # 2026 Q4
    "100056": [(date(2026, 10, 1), date(2026, 11, 24))],   # 2026 Q4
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
        # Leave planted defects alone: negative qty, blank keys, etc. stay as the generator made them.
        if qty <= 0 or sales <= 0 or not in_window(item, day):
            continue
        new = (f"{sales:.2f}", "0.00", "0.00")        # DISCOUNT = SALES, TAX = 0, NET = 0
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

It uses the same CSV layout as `generate_complex.py` (`csv.writer`, `\n` line ends, UTF-8), so unchanged lines stay byte-identical.

### 12.4 Run it

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied_sf2
python scripts\patch_band_d.py data\history\files --dry-run
python scripts\patch_band_d.py data\history\files
python scripts\patch_band_d.py data\history\files --dry-run
```

**Expect (I ran this against a scratch copy of your files):**

```text
would change 3107 lines in 418 of 1424 files
changed 3107 lines in 418 of 1424 files
would change 0 lines in 0 of 1424 files
```

The third line shows it is idempotent. Only columns `DISCOUNT_AMT`, `TAX_AMT`, and `NET_SALES_AMT` change.

Quick look at one line (before: `...,3.02,0.00,3.02,0.24,3.02`, after: `...,3.02,3.02,3.02,0.00,0.00`):

```powershell
Select-String -Path data\history\files\sales_20250415.csv -Pattern ",100006," | Select-Object -First 1
```

### 12.5 Reload (idempotent, same steps as Step 9)

Only sales files changed, but the bulk scripts truncate everything, so just repeat:

```powershell
docker compose run --rm airflow-cli python /opt/airflow/scripts/put_history_files.py
```

Then in Snowsight run `10_bronze_copy.sql` → `20_silver.sql` → `30_gold_dims_scd2.sql` → `40_gold_facts.sql` → `50_recon_and_high_water.sql` (skip `25_dim_day.sql`, the calendar did not change; running it again is also harmless). Run the verify queries again.

### 12.6 Prove it in SQL

Run the **2.1 band check** again:

- `D` = 2, 1, 1, 2, 3 in 2025 Q2, 2025 Q3, 2026 Q2, 2026 Q3, 2026 Q4, and 0 in every other quarter. These counts are exact, because the patch sets those item-quarters to exactly 0.
- Items at the `D` band (run in the same worksheet session, because `T_BAND` is a temporary table):

```sql
SELECT b.QLBL, b.ITEM_ID, di.ITEM_NM, b.NS
FROM T_BAND b
JOIN (SELECT DISTINCT ITEM_ID, ITEM_NM FROM GOLD.DIM_ITEM WHERE CURRENT_FLG) di
  ON di.ITEM_ID = b.ITEM_ID
WHERE b.BAND = 'D' ORDER BY b.QIDX, b.ITEM_ID;
```

- `NS` for each D row is exactly `0.00`.

> Do this check in SQL first. If SQL shows Band D and Power BI does not, the problem is the measure (Step 12), not the data.

---

## 13. Step 12: Repoint Power BI and fix the Band Engine

All of this happens in `copied_sf2\report\`. The old report keeps pointing at the old account.

### 13.1 Replace the Snowflake host

Both reports hard-code the host in their M queries: 7 files per report (`expressions.tmdl` plus six table files).

Your new Power BI host is your account identifier with underscores changed to hyphens, lower case, plus `.snowflakecomputing.com`. For `ABCDEFG-XY12345` it is `abcdefg-xy12345.snowflakecomputing.com`.

```powershell
cd C:\Users\sammit.poudyal\Desktop\Bootcamp\copied_sf2
$old = 'bgwifit-jd83290.snowflakecomputing.com'
$new = 'abcdefg-xy12345.snowflakecomputing.com'     # <-- your new host
$utf8 = New-Object System.Text.UTF8Encoding($false)
Get-ChildItem report -Recurse -Filter *.tmdl | ForEach-Object {
    $text = [System.IO.File]::ReadAllText($_.FullName)
    if ($text.Contains($old)) {
        [System.IO.File]::WriteAllText($_.FullName, $text.Replace($old, $new), $utf8)
        "patched  $($_.Name)"
    }
}
Select-String -Path report\*\*.SemanticModel\definition\*.tmdl, report\*\*.SemanticModel\definition\tables\*.tmdl -Pattern 'snowflakecomputing' |
    ForEach-Object { $_.Line.Trim() } | Sort-Object -Unique
```

I use .NET `ReadAllText`/`WriteAllText` on purpose: `Set-Content` in Windows PowerShell would re-encode the file and break characters like `–`.

**Expect:** 14 files patched (7 + 7). The last command lists only the new host.

The database name `MEDALLION_HIST_DB` and schema `GOLD` stay the same, so nothing else changes.

### 13.2 Open and refresh

1. Open `copied_sf2\report\Sammit_Poudyal_Item_Location_Distribution\Report2.pbip` in Power BI Desktop.
2. **Refresh.** Power BI asks for credentials for the new host.
3. Sign in with a **Snowflake user that can read `MEDALLION_HIST_DB.GOLD`**. In bootstrap, your own user got `MEDALLION_ROLE`, so use that user and set the role to `MEDALLION_ROLE` under **Advanced options**.
4. Wait for every table to load. Row counts in the Data view should match Step 10.

> Snowflake enforces **MFA** for human users on new accounts. If Power BI will not sign in with your user, see 13.5.

### 13.3 Fix `Band Engine` (this removes "no band moves")

First confirm Step 2 proved the cause. Then in the **copy**'s Report2: **Model view** → table `_Measures` → select `Band Engine` → in the formula bar **replace everything** with the version below, press Enter.

Three things changed: the `_days` variable, and one `TREATAS` line in each of `@ns` and `@ln`.

```dax
Band Engine =
VAR _metric = SELECTEDVALUE ( 'Band Metric'[Metric] )
VAR _bandKey = SELECTEDVALUE ( Band[Band] )
-- NEW: remember the days in context (the quarter), before REMOVEFILTERS clears them.
VAR _days = VALUES ( DIM_DAY[DAY_KY] )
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
                        DIM_ITEM[ITEM_ID] = _id,
                        TREATAS ( _days, DIM_DAY[DAY_KY] )          -- NEW
                    ),
            "@ln",
                VAR _id = DIM_ITEM[ITEM_ID]
                RETURN
                    CALCULATE (
                        COUNTROWS ( FCT_SALES ),
                        ALLSELECTED ( DIM_ITEM[DEPARTMENT_NM], DIM_ITEM[CATEGORY_NM], DIM_ITEM[SUBCATEGORY_NM], DIM_ITEM[SIZE_NM], DIM_ITEM[COLOUR_NM] ),
                        ALLSELECTED ( DIM_LOCN[DIVISION_NM], DIM_LOCN[REGION_NM], DIM_LOCN[LOCN_TYPE] ),
                        REMOVEFILTERS ( FCT_SALES ),
                        DIM_ITEM[ITEM_ID] = _id,
                        TREATAS ( _days, DIM_DAY[DAY_KY] )          -- NEW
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

What the three lines do: `_days` is evaluated in the caller's context, so it holds the days of the quarter being measured. `REMOVEFILTERS ( FCT_SALES )` still clears everything it did before. `TREATAS ( _days, DIM_DAY[DAY_KY] )` then puts the day filter back. Item and location handling is unchanged.

The same pattern is correct for any measure that uses a table-level `REMOVEFILTERS` or `ALL` on a fact table and still needs a date range. See [17.4](#174-why-removefilters-on-a-fact-table-also-removes-the-date).

### 13.4 Verify in Power BI (after refresh)

1. **DAX query view**, run the first-20-items query again (the one you ran earlier with `Slicer Period` 2026 / Q4). Expect `Label Q4`, `First Q`, and `Last Q` to **differ** for some items, and `Band Moved` = 1 for about 40.
2. **Page 1** with 2026 / Q4: the matrix now shows **Band D** with 3 items (after Step 11).
3. **Page 2** §11.4 table: filter `Band Moved is 1` now returns rows (about 41 after the patch). The "is 0" test returns the rest.
4. Change the quarter slicer to 2025 Q2: Band D shows **2** items; 2025 Q4: 0.

These numbers match the SQL in 12.6.

### 13.5 If Power BI cannot sign in because of MFA

Power BI Desktop can struggle with Snowflake MFA prompts. The clean option is a **read-only service user**. Run this after the data loads (schemas must exist for the grants), as `ACCOUNTADMIN`:

```sql
USE ROLE SECURITYADMIN;
CREATE ROLE IF NOT EXISTS PBI_READER_ROLE;
GRANT ROLE PBI_READER_ROLE TO ROLE SYSADMIN;

USE ROLE SYSADMIN;
GRANT USAGE ON WAREHOUSE MEDALLION_WH TO ROLE PBI_READER_ROLE;
GRANT USAGE ON DATABASE MEDALLION_HIST_DB TO ROLE PBI_READER_ROLE;

USE ROLE MEDALLION_ROLE;
GRANT USAGE ON SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON FUTURE TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;

USE ROLE SECURITYADMIN;
CREATE USER IF NOT EXISTS PBI_READER
    TYPE              = LEGACY_SERVICE
    PASSWORD          = '<choose a long random password>'
    DEFAULT_ROLE      = PBI_READER_ROLE
    DEFAULT_WAREHOUSE = MEDALLION_WH;
GRANT ROLE PBI_READER_ROLE TO USER PBI_READER;
```

Then in Power BI use **Database** credentials (`PBI_READER` + password). `LEGACY_SERVICE` is the user type that still allows a password without MFA. Check Snowflake's current docs, as account policies change. If you re-run Phase 5 Option 1 (`DROP SCHEMA ... CASCADE`), repeat the `GRANT USAGE/SELECT` lines.

---

## 14. Step 13: Final acceptance checklist

- [ ] Old folder `copied\` not modified; old report still opens.
- [ ] Step 1 baseline saved from the old account.
- [ ] Step 2 test: `Old Way` = all-period, `Keep Day` = quarter.
- [ ] New account: `SHOW DATABASES` shows `MEDALLION_DB` and `MEDALLION_HIST_DB`.
- [ ] `check_sf_conn.py` prints `AIRFLOW_SVC`, `MEDALLION_ROLE`.
- [ ] 5,696 files uploaded; Bronze days ≈ 1,424.
- [ ] Silver identity query returns 0 rows.
- [ ] G7/G8/G9/G10 queries return 0; recon `FAILED = 0`.
- [ ] **Parity** (Step 10): counts, net sales, rejects match the baseline.
- [ ] Patch applied: dry-run says `0` after the second run.
- [ ] SQL band check: Band D appears in 2025 Q2/Q3 and 2026 Q2/Q3/Q4; moves > 0.
- [ ] Power BI host changed in 14 files; refresh works.
- [ ] `Band Engine` replaced; First Q ≠ Last Q for some items.
- [ ] Report 2 Page 1 shows Band D; §11.4 "Band Moved is 1" lists items.

---

## 15. Cleanup, cost, and retiring the old account

**Cost.** `MEDALLION_WH` is X-Small and suspends after 60 seconds. The whole rebuild is a few minutes of compute. To be safe on a trial, set a monitor (as `ACCOUNTADMIN`):

```sql
CREATE RESOURCE MONITOR IF NOT EXISTS MEDALLION_RM WITH CREDIT_QUOTA = 20
    TRIGGERS ON 80 PERCENT DO NOTIFY ON 100 PERCENT DO SUSPEND;
ALTER WAREHOUSE MEDALLION_WH SET RESOURCE_MONITOR = MEDALLION_RM;
```

**After Step 14 passes:**

1. Keep `copied\` as an archive of the old account's state. Do not delete it.
2. Make `copied_sf2` your main folder (or rename it).
3. Do not run the old Airflow again: it points to a dead account. If you do, `docker compose up -d` in `copied\` works as before.
4. Update `context\*.md` in the **new** folder only: the account identifier and the `Band Engine` text in `report2_guide.md` §7.3 (use 13.3).

**Daily DAG on the new account (optional).** When you are done with history mode and want the daily pipeline against `MEDALLION_DB`:

```powershell
docker compose run --rm airflow-cli airflow variables import /opt/airflow/include/config/variables.json
```

The history Variable (`variables_hist.json`) and the daily Variable must never be mixed. See the guard in `put_history_files.py`.

**Old evidence data (not migrated).** The five-day proof in `MEDALLION_DB` (10 to 14 Nov 2026) is in `evidence\` as screenshots. If you ever need it live in the new account, follow `context\runbook.md` on the new `MEDALLION_DB`. The report does not need it.

---

## 16. Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| `check_sf_conn.py`: `JWT token is invalid` | Public key in Snowflake does not match `rsa_key.p8` | Re-run `ALTER USER AIRFLOW_SVC SET RSA_PUBLIC_KEY = '<one-line body>'` with the key from the same pair |
| `Incorrect username or password` / account not found | Wrong `account` in `connections.json` | Use `ORG-ACCOUNT` from `SELECT CURRENT_ORGANIZATION_NAME()...`; no `https://`, no `.snowflakecomputing.com` |
| `InvalidToken` reading a connection | `FERNET_KEY` changed or old volume reused | Check `name:` in compose is the new one; re-run `airflow connections import` |
| `Role 'MEDALLION_ROLE' does not exist or not authorized` | Bootstrap not run, or ran with the wrong role | Run `00_bootstrap.sql` as `ACCOUNTADMIN` again (idempotent) |
| `Database 'MEDALLION_HIST_DB' does not exist or not authorized` | 7.2 skipped | Run the 7.2 SQL as `SYSADMIN` |
| `Insufficient privileges to operate on schema` after a drop | Schemas recreated by a different role | Let the DAG/`MEDALLION_ROLE` create them |
| `put_history_files.py`: `Refuse PUT` | Variable is `MEDALLION_DB` | Import `variables_hist.json` |
| Silver identity query returns rows | Bronze incomplete or stale | Re-run `10_bronze_copy.sql` (truncate + FORCE), then `20_silver.sql` |
| Dim verify: duplicate current keys | Dims not truncated before rebuild | Re-run `30_gold_dims_scd2.sql` |
| Parity count differs from old | Patch applied before parity, or files differ | Parity must be run **before** Step 11. Re-check `(Get-ChildItem data\history\files\*.csv).Count` = 5696 |
| Power BI: `credentials` error on refresh | New host asks for new credentials | **Data source settings** → clear permissions for the old host; sign in again |
| Power BI: `The key didn't match any rows` | Wrong role or schema empty | Use `MEDALLION_ROLE`; check `GOLD` has tables |
| Band D still 0 in SQL after Step 11 | Reload skipped, or patch not applied | Check `Select-String ... ",100195,"` shows `0.00` net in a 2026-09 file; redo 12.5 |
| Band D in SQL but not in Power BI | `Band Engine` not updated | Apply 13.3; run the Step 2 query on the copy |
| Band Moved still 0 in Power BI | Same, or the slicer has one quarter only | Select a quarter in `Slicer Period` (Year **and** Quarter) |
| Port 8080 already in use | Old stack still running | `docker compose down` in `copied\` |

---

## 17. Learning notes

### 17.1 Why a rebuild is the right migration here

The pipeline is **idempotent**: truncate and reload the same inputs gives the same business totals. Surrogate keys differ, but natural keys and amounts do not. So parity means "same counts and totals", not "same key numbers".

### 17.2 Medallion layers (where each file runs)

| Layer | Schema | Built by |
|---|---|---|
| Bronze | `BRONZE.STG_*` | `10_bronze_copy.sql`, from `@MY_INT_STAGE/history/` |
| Silver | `SILVER.TMP_*`, rejects in `AUDIT.C_REJ_TABLE` | `20_silver.sql` (gates G3 to G6, G12) |
| Gold dims | `GOLD.DIM_*` | `25_dim_day.sql`, `30_gold_dims_scd2.sql` |
| Gold facts | `GOLD.FCT_*`, `AGG_*` | `40_gold_facts.sql` (as-of dimension keys) |
| Audit | `AUDIT.*` | `50_recon_and_high_water.sql` |

The as-of join matters: a 2023 sale must use the **2023 version** of an item or store, not the current one. That is why `CURRENT_FLG` alone is wrong in a bulk load.

### 17.3 The ABC rule used by the report

1. Rank items by Net Sales for the quarter.
2. For each item, add up Net Sales of items **strictly higher**.
3. If that sum is below 80% of the positive total → **A**; below 95% → **B**; else **C**.
4. Net Sales ≤ 0 → **D**. Only items with at least one sales line in scope count.

D is "has sales lines, but earns nothing". That is why returns (rejected rows) and 100% discounts are the two possible sources. Your pipeline rejects returns on purpose (G6), so only the discount route is left.

A **band move** needs both quarters to have a band. An item that did not sell in one of the two quarters has a blank band there, and `Band Moved` is then 0.

### 17.4 Why `REMOVEFILTERS` on a fact table also removes the date

In DAX, a filter on `DIM_DAY` reaches `FCT_SALES` through the relationship. When you pass a **table** to `ALL`/`REMOVEFILTERS`, DAX treats it as the table **plus all tables related to it** (the "expanded table"). So `REMOVEFILTERS ( FCT_SALES )` clears item, location, and day filters, not only filters on the fact's own columns.

`Band Engine` wanted to drop a few visual-level filters, then it added item and location back with `ALLSELECTED`. It never added the day back. The fix saves the days **before** the clear (`VAR _days = VALUES ( DIM_DAY[DAY_KY] )`) and re-applies them with `TREATAS` after.

Rule of thumb: whenever you clear a fact table, list what you need to keep and put each one back.

### 17.5 How to test a measure without changing the model

`DEFINE MEASURE` in DAX query view creates a temporary measure for that query only. It is the safest way to compare "old" and "new" versions of a formula. Use it before you edit the model.

### 17.6 Why the patch only touches three columns

`NET_SALES_AMT = SALES_AMT - DISCOUNT_AMT` is a rule in Silver, and `TAX_AMT` is derived from net. So when you change discount you must change net and tax together, or the line is quarantined. The patch changes the three together and leaves every key and quantity alone, so row counts and gate behaviour do not change.

### 17.7 Why not simply change the generator?

The generator seeds every random draw from the date. Adding a new branch that draws a random number would shift every later draw, and **every** number in the history would change (not just the six items). A post-processing patch is surgical and reversible: delete the patch, regenerate, and you are back to the baseline.

To undo the change later: regenerate or copy `data\history\files` from `copied\`, then repeat 12.5.

### 17.8 Quick map of files you touch in the copy

| File | Change |
|---|---|
| `docker-compose.yaml` | `name: airflow-medallion-sf2` |
| `secrets\connections.json` | `account` |
| `secrets\rsa_key.*` | optional new key pair |
| `include\sql\setup\00_bootstrap.sql` | paste public key (in the Snowsight worksheet, not saved) |
| `scripts\check_sf_conn.py` | new, smoke test |
| `scripts\patch_band_d.py` | new, Band D data change |
| `data\history\files\sales_*.csv` | patched (418 files) |
| `report\*\*.tmdl` | host name (14 files) |
| `Report2` measure `Band Engine` | three-line fix |

Nothing in `copied\` is on this list.
