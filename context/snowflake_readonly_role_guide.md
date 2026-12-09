# Create a read-only Snowflake user (Gold / HIST)

Use this when an app needs password auth and **SELECT-only** access to
`MEDALLION_HIST_DB.GOLD` (not the pipeline role `MEDALLION_ROLE` / `AIRFLOW_SVC`).

You need **ACCOUNTADMIN** (or SECURITYADMIN + SYSADMIN) in Snowsight.

Do **not** put the password in the repo. Keep it in a private `.env` or a password manager.

---

## 1. Get the account locator

In Snowsight, role **ACCOUNTADMIN**, run:

```sql
SELECT CURRENT_ORGANIZATION_NAME() || '-' || CURRENT_ACCOUNT_NAME() AS ACCOUNT_IDENTIFIER,
       CURRENT_ACCOUNT() AS ACCOUNT_LOCATOR,
       CURRENT_REGION() AS REGION,
       CURRENT_USER() AS ME;
```

| Env var | Use |
|---|---|
| `SNOWFLAKE_ACCOUNT` | Prefer `ACCOUNT_IDENTIFIER` (e.g. `ABCDEFG-XY12345`). Some older clients want `ACCOUNT_LOCATOR` only - try identifier first. |

---

## 2. Create the read-only role + user

Pick a long random password (12+ chars). You will paste it only into env / the client.

Run this whole block in one worksheet. Replace both password placeholders with the **same** value.

```sql
-- Role
USE ROLE SECURITYADMIN;
CREATE ROLE IF NOT EXISTS GOLD_READER_ROLE
    COMMENT = 'Read-only SELECT on MEDALLION_HIST_DB.GOLD';
GRANT ROLE GOLD_READER_ROLE TO ROLE SYSADMIN;

-- Warehouse + database usage
USE ROLE SYSADMIN;
GRANT USAGE ON WAREHOUSE MEDALLION_WH TO ROLE GOLD_READER_ROLE;
GRANT USAGE ON DATABASE MEDALLION_HIST_DB TO ROLE GOLD_READER_ROLE;

-- Schema + objects (SELECT only; future tables/views too)
USE ROLE MEDALLION_ROLE;   -- owns Gold; if this fails, use SYSADMIN
GRANT USAGE ON SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE GOLD_READER_ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE GOLD_READER_ROLE;
GRANT SELECT ON ALL VIEWS IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE GOLD_READER_ROLE;
GRANT SELECT ON FUTURE TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE GOLD_READER_ROLE;
GRANT SELECT ON FUTURE VIEWS IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE GOLD_READER_ROLE;

-- Password user (LEGACY_SERVICE = password, no MFA prompt for tools)
USE ROLE SECURITYADMIN;
CREATE USER IF NOT EXISTS GOLD_READER
    TYPE              = LEGACY_SERVICE
    PASSWORD          = '<choose a long random password>'
    DEFAULT_ROLE      = GOLD_READER_ROLE
    DEFAULT_WAREHOUSE = MEDALLION_WH
    DEFAULT_NAMESPACE = MEDALLION_HIST_DB.GOLD
    COMMENT           = 'Read-only Gold HIST; password auth';

ALTER USER GOLD_READER SET PASSWORD = '<choose a long random password>';
GRANT ROLE GOLD_READER_ROLE TO USER GOLD_READER;

DESC USER GOLD_READER;
SHOW GRANTS TO ROLE GOLD_READER_ROLE;
```

If `TYPE = LEGACY_SERVICE` is rejected on your account, create a normal user and set the password the same way (you may hit MFA with some clients).

Already have `PBI_READER` / `PBI_READER_ROLE` from the migration guide? You can reuse those instead of creating `GOLD_READER` - just grant HIST Gold the same way:

```sql
USE ROLE SYSADMIN;
GRANT USAGE ON DATABASE MEDALLION_HIST_DB TO ROLE PBI_READER_ROLE;

USE ROLE MEDALLION_ROLE;
GRANT USAGE ON SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON ALL TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON ALL VIEWS IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON FUTURE TABLES IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
GRANT SELECT ON FUTURE VIEWS IN SCHEMA MEDALLION_HIST_DB.GOLD TO ROLE PBI_READER_ROLE;
```

Then use `SNOWFLAKE_USER=PBI_READER` and `SNOWFLAKE_ROLE=PBI_READER_ROLE`.

---

## 3. Smoke-test as the reader

In Snowsight: switch to user is awkward; from a tool, or open a worksheet and:

```sql
USE ROLE GOLD_READER_ROLE;
USE WAREHOUSE MEDALLION_WH;
USE DATABASE MEDALLION_HIST_DB;
USE SCHEMA GOLD;

SELECT COUNT(*) AS lines, ROUND(SUM(NET_SALES_AMT), 2) AS net
FROM FCT_SALES;

-- Should fail (read-only):
-- CREATE TABLE scratch (id INT);
```

Expect about `1,508,097` lines / `40,588,605.49` net for the HIST load.

---

## 4. Fill the env vars

```env
SNOWFLAKE_ACCOUNT=ABCDEFG-XY12345
SNOWFLAKE_USER=GOLD_READER
SNOWFLAKE_PASSWORD=<the password you set>
SNOWFLAKE_WAREHOUSE=MEDALLION_WH
SNOWFLAKE_DATABASE=MEDALLION_HIST_DB
SNOWFLAKE_SCHEMA=GOLD
SNOWFLAKE_ROLE=GOLD_READER_ROLE
```

| Variable | Value in this project |
|---|---|
| `SNOWFLAKE_ACCOUNT` | From §1 (`ACCOUNT_IDENTIFIER`) |
| `SNOWFLAKE_USER` | `GOLD_READER` (or `PBI_READER`) |
| `SNOWFLAKE_PASSWORD` | The password you chose - never commit it |
| `SNOWFLAKE_WAREHOUSE` | `MEDALLION_WH` |
| `SNOWFLAKE_DATABASE` | `MEDALLION_HIST_DB` |
| `SNOWFLAKE_SCHEMA` | `GOLD` |
| `SNOWFLAKE_ROLE` | `GOLD_READER_ROLE` (or `PBI_READER_ROLE`) |

Optional connection extras some drivers want:

```env
SNOWFLAKE_AUTHENTICATOR=snowflake
```

---

## Notes

| Topic | Detail |
|---|---|
| Scope | SELECT on `MEDALLION_HIST_DB.GOLD` only. No Bronze/Silver/Audit, no write. |
| Pipeline user | Keep `AIRFLOW_SVC` on key pair + `MEDALLION_ROLE`. Do not give it this password. |
| Warehouse | `USAGE` on `MEDALLION_WH` is enough to run queries; the reader does not own the warehouse. |
| New tables | `FUTURE` grants cover tables/views created later in Gold. |
| Security | Prefer a private `.env` (gitignored). Rotate the password with `ALTER USER ... SET PASSWORD`. |
