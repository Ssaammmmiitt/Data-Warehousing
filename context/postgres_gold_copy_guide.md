# Copy Snowflake GOLD → local Postgres

Short setup: create a Postgres database, build the `gold` schema, then load tables from Snowflake.

Related: [warehouse_schema.md](warehouse_schema.md) · DDL `include/sql/ddl/postgres/gold_schema.sql` · script `evidence/copy_gold_to_postgres.py`

---

## 1. Create the Postgres database

Docker Compose already runs Postgres 16 for Airflow (`user/password/db` = `airflow`). Do **not** put warehouse tables in the `airflow` database. Create a second database on the same container:

```powershell
docker compose up -d postgres
docker compose exec -T postgres psql -U airflow -d airflow -c "CREATE DATABASE medallion;"
```

If it already exists, Postgres says so - that is fine.

Check:

```powershell
docker compose exec -T postgres psql -U airflow -d medallion -c "\conninfo"
```

---

## 2. Create the `gold` schema and tables

```powershell
Get-Content include\sql\ddl\postgres\gold_schema.sql -Raw |
  docker compose exec -T postgres psql -U airflow -d medallion
```

What you get:

- Schema `gold`
- Dimensions: `dim_day`, product hierarchy (`dim_department` → `dim_category` → `dim_subcategory` → `dim_item`), location hierarchy (`dim_division` → `dim_region` → `dim_city` → `dim_locn`), `dim_customer`
- Fact: `fct_sales` (with FKs and indexes on day / item / location)

Column names are lowercase mirrors of Snowflake GOLD.

---

## 3. Copy data from Snowflake

The script reads `MEDALLION_HIST_DB.GOLD` via the Airflow connection `snowflake_medallion`, truncates Postgres `gold`, and bulk-loads with `COPY` (dims first, then `fct_sales`).

```powershell
docker compose run --rm airflow-cli python /opt/airflow/evidence/copy_gold_to_postgres.py
```

Other Snowflake database:

```powershell
docker compose run --rm airflow-cli python /opt/airflow/evidence/copy_gold_to_postgres.py --db MEDALLION_HIST_DB
```

Expect ~1.5M sales lines; allow a few minutes. Re-run any time to refresh (full replace).

---

## 4. Smoke-check

```powershell
docker compose exec -T postgres psql -U airflow -d medallion -c "
SELECT 'dim_item' AS t, COUNT(*) FROM gold.dim_item
UNION ALL SELECT 'dim_locn', COUNT(*) FROM gold.dim_locn
UNION ALL SELECT 'fct_sales', COUNT(*) FROM gold.fct_sales;
"
```

```powershell
docker compose exec -T postgres psql -U airflow -d medallion -c "
SELECT COUNT(*) AS lines,
       ROUND(SUM(net_sales_amt)::numeric, 2) AS net_sales
FROM gold.fct_sales;
"
```

Those should match Snowflake GOLD (`1,508,097` lines / `40,588,605.49` net for the HIST load).

Example join (same grain as Snowflake):

```sql
SELECT d.year_num, d.quarter_num,
       SUM(f.net_sales_amt) AS net_sales
FROM gold.fct_sales f
JOIN gold.dim_day d ON d.day_ky = f.day_ky
GROUP BY 1, 2
ORDER BY 1, 2;
```

---

## 5. Connect from your machine (optional)

Postgres is not published on a host port by default. Either:

**A.** Use `docker compose exec` / `run` as above, or

**B.** Add a port to `docker-compose.yaml` under `postgres`:

```yaml
ports:
  - "5433:5432"
```

Then connect with: host `localhost`, port `5433`, db `medallion`, user/password `airflow`.

---

## Notes

| Topic | Detail |
|---|---|
| Scope | Core dims + `fct_sales` only. Inventory / price / agg / audit are not copied. |
| SCD | Full history is copied (`current_flg` included). Filter `current_flg = true` when you want current versions only. |
| Types | Snowflake `NUMBER` → `bigint` / `numeric`; `TIMESTAMP_NTZ` → `timestamp`. |
| Safety | Warehouse lives in `medallion`, separate from Airflow metadata. |
| Refresh | Re-run the Python script; it truncates then reloads. |
