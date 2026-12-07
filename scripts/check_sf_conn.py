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