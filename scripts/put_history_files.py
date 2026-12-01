"""PUT every CSV under data/history/files into MEDALLION_HIST_DB stage (Phase 5).

Refuses to run if medallion_config.database is MEDALLION_DB.

Airflow 3: do NOT use airflow.sdk.Variable outside a task (VARIABLE_NOT_FOUND).
Use airflow.models.Variable like evidence/run_queries.py.

    docker compose run --rm airflow-cli python /opt/airflow/scripts/put_history_files.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from include.medallion.config import CONFIG_VARIABLE, SNOWFLAKE_CONN_ID  # noqa: E402

FORBIDDEN = "MEDALLION_DB"


def load_cfg() -> dict:
    from airflow.models import Variable

    return json.loads(Variable.get(CONFIG_VARIABLE))


def connect():
    from airflow.models.connection import Connection
    from airflow.providers.snowflake.hooks.snowflake import SnowflakeHook

    hook = SnowflakeHook(snowflake_conn_id=SNOWFLAKE_CONN_ID)
    hook.get_connection = lambda conn_id: Connection.get_connection_from_secrets(conn_id)
    return hook.get_conn()


def main() -> None:
    cfg = load_cfg()
    database = cfg["database"]
    if database == FORBIDDEN:
        raise SystemExit(
            f"Refuse PUT: {CONFIG_VARIABLE}.database is {FORBIDDEN}. "
            f"Import variables_hist.json first (expect MEDALLION_HIST_DB)."
        )

    history_path = cfg.get("history_path", "/opt/airflow/data/history/files")
    folder = Path(history_path)
    if not folder.is_dir():
        raise SystemExit(f"Missing history folder: {folder}")
    n = len(list(folder.glob("*.csv")))
    if n == 0:
        raise SystemExit(f"No CSV files in {folder}")

    bronze = cfg["schemas"]["bronze"]
    stage = f"@{database}.{bronze}.MY_INT_STAGE/history/"
    # PUT must be the first token (no leading comments) — snowflake-connector intercepts it.
    sql = (
        f"PUT file://{history_path}/*.csv {stage} "
        f"AUTO_COMPRESS=TRUE OVERWRITE=TRUE PARALLEL=16"
    )
    print(f"database={database}")
    print(f"files={n} from {folder}")
    print(f"stage={stage}")
    print("PUT starting (this can take several minutes)…")

    wh = cfg.get("warehouse")
    conn = connect()
    cur = conn.cursor()
    try:
        if wh:
            cur.execute(f"USE WAREHOUSE {wh}")
        cur.execute(f"USE DATABASE {database}")
        cur.execute(sql)
        rows = cur.fetchall()
        print(f"PUT result rows: {len(rows)}")
        for r in rows[:3]:
            print(" ", r)
        if len(rows) > 3:
            print(f"  … {len(rows) - 3} more")
    finally:
        cur.close()
        conn.close()
    print("PUT done. Next: run include/sql/bulk/10_bronze_copy.sql then V10_verify_bronze.sql")


if __name__ == "__main__":
    main()
