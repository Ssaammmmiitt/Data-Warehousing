"""Copy Snowflake GOLD tables into local Postgres schema `gold`.

Uses the Airflow Snowflake connection `snowflake_medallion` and the Docker Postgres
service (`postgres` host, database `medallion`).

    docker compose run --rm airflow-cli python /opt/airflow/evidence/copy_gold_to_postgres.py
    docker compose run --rm airflow-cli python /opt/airflow/evidence/copy_gold_to_postgres.py --db MEDALLION_HIST_DB
"""
from __future__ import annotations

import csv
import io
import os
import sys
from datetime import date, datetime
from decimal import Decimal

import psycopg2

# Load path for run_queries.connect
sys.path.insert(0, os.path.dirname(__file__))
from run_queries import connect as sf_connect, query as sf_query  # noqa: E402

# Snowflake table -> (postgres table, column list in load order)
TABLES = [
    ("DIM_DAY", "dim_day", [
        "DAY_KY", "CALENDAR_DT", "DAY_OF_MONTH", "DAY_OF_WEEK_NUM", "DAY_OF_WEEK_NM",
        "WEEK_OF_YEAR_NUM", "MONTH_NUM", "MONTH_NM", "QUARTER_NUM", "YEAR_NUM",
        "WEEKEND_FLG", "HOLIDAY_FLG",
    ]),
    ("DIM_DEPARTMENT", "dim_department", [
        "DEPARTMENT_KY", "DEPARTMENT_ID", "DEPARTMENT_NM", "DEPARTMENT_DESC",
        "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_CATEGORY", "dim_category", [
        "CATEGORY_KY", "CATEGORY_ID", "CATEGORY_NM", "CATEGORY_DESC", "DEPARTMENT_KY",
        "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_SUBCATEGORY", "dim_subcategory", [
        "SUBCATEGORY_KY", "SUBCATEGORY_ID", "SUBCATEGORY_NM", "SUBCATEGORY_DESC", "CATEGORY_KY",
        "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_ITEM", "dim_item", [
        "ITEM_KY", "ITEM_ID", "ITEM_NM", "ITEM_DESC", "BRAND_NM", "ITEM_TYPE", "SUBCATEGORY_KY",
        "ACTIVE_FLG", "SIZE_NM", "COLOUR_NM",
        "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_DIVISION", "dim_division", [
        "DIVISION_KY", "DIVISION_ID", "DIVISION_NM",
        "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_REGION", "dim_region", [
        "REGION_KY", "REGION_ID", "REGION_NM", "DIVISION_KY",
        "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_CITY", "dim_city", [
        "CITY_KY", "CITY_ID", "CITY_NM", "STATE_PROVINCE_NM", "COUNTRY_NM", "REGION_KY",
        "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_LOCN", "dim_locn", [
        "LOCN_KY", "LOCN_ID", "LOCN_NM", "LOCN_TYPE", "ADDRESS_TXT", "POSTAL_CD", "CITY_KY",
        "ACTIVE_FLG", "EFFECTIVE_START_DT", "EFFECTIVE_END_DT", "CURRENT_FLG", "INSERT_TS", "UPDATE_TS",
    ]),
    ("DIM_CUSTOMER", "dim_customer", [
        "CUSTOMER_KY", "CUSTOMER_ID", "CUSTOMER_NM", "CUSTOMER_TYPE",
        "EMAIL_TXT", "PHONE_NUM", "LAST_SEEN_DT", "INSERT_TS", "UPDATE_TS",
    ]),
    ("FCT_SALES", "fct_sales", [
        "SALES_LINE_KY", "TRANSACTION_ID", "LINE_NUM", "DAY_KY", "SALE_DT",
        "ITEM_KY", "LOCN_KY", "CUSTOMER_KY",
        "SOLD_QTY", "UNIT_PRICE_AMT", "DISCOUNT_AMT", "SALES_AMT", "TAX_AMT", "NET_SALES_AMT",
        "INSERT_TS", "UPDATE_TS",
    ]),
]


def arg(argv: list[str], name: str, default: str | None = None) -> str | None:
    return argv[argv.index(name) + 1] if name in argv else default


def pg_connect():
    return psycopg2.connect(
        host=os.environ.get("PGHOST", "postgres"),
        port=int(os.environ.get("PGPORT", "5432")),
        dbname=os.environ.get("PGDATABASE", "medallion"),
        user=os.environ.get("PGUSER", "airflow"),
        password=os.environ.get("PGPASSWORD", "airflow"),
    )


def cell(v):
    """CSV cell for Postgres COPY (NULL = empty string)."""
    if v is None:
        return ""
    if isinstance(v, bool):
        return "t" if v else "f"
    if isinstance(v, datetime):
        return v.isoformat(sep=" ", timespec="seconds")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return format(v, "f")
    return str(v)


def truncate_all(pg):
    with pg.cursor() as cur:
        cur.execute(
            """
            TRUNCATE TABLE
                gold.fct_sales,
                gold.dim_customer,
                gold.dim_locn,
                gold.dim_city,
                gold.dim_region,
                gold.dim_division,
                gold.dim_item,
                gold.dim_subcategory,
                gold.dim_category,
                gold.dim_department,
                gold.dim_day
            RESTART IDENTITY CASCADE
            """
        )
    pg.commit()


def copy_table(sf, pg, sf_db: str, sf_table: str, pg_table: str, cols: list[str]):
    col_sql = ", ".join(cols)
    _, rows = sf_query(sf, f"SELECT {col_sql} FROM {sf_db}.GOLD.{sf_table}")
    if not rows:
        print(f"  {sf_table}: 0 rows")
        return 0

    pg_cols = ", ".join(c.lower() for c in cols)
    placeholders = "(" + ",".join(["%s"] * len(cols)) + ")"
    # COPY via CSV is faster for FCT_SALES
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    for r in rows:
        w.writerow([cell(x) for x in r])
    buf.seek(0)
    with pg.cursor() as cur:
        cur.copy_expert(
            f"COPY gold.{pg_table} ({pg_cols}) FROM STDIN WITH (FORMAT csv, NULL '')",
            buf,
        )
    pg.commit()
    print(f"  {sf_table} -> gold.{pg_table}: {len(rows):,} rows")
    return len(rows)


def main(argv: list[str]) -> None:
    sf_db = arg(argv, "--db", "MEDALLION_HIST_DB")
    sf = sf_connect()
    pg = pg_connect()
    try:
        truncate_all(pg)
        total = 0
        for sf_table, pg_table, cols in TABLES:
            total += copy_table(sf, pg, sf_db, sf_table, pg_table, cols)
        print(f"done: {total:,} rows into Postgres gold")
    finally:
        sf.close()
        pg.close()


if __name__ == "__main__":
    main(sys.argv[1:])
