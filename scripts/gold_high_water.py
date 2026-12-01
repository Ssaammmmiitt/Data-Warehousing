"""Print the newest business date Gold holds, for scripts/load_report_days.ps1.

AUDIT.C_LOAD_DATES moves forward only in the DAG's last task, after every gate passed, so this
date is the proof that a run finished green. Prints two lines the loader parses:
    CONFIG_DATABASE=MEDALLION_REPORT_DB   (the database the medallion_config Variable points at)
    GOLD_HIGH_WATER=2026-11-20            (or GOLD_HIGH_WATER=NONE on an empty database)

    docker compose run --rm airflow-cli python /opt/airflow/scripts/gold_high_water.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evidence.run_queries import connect, load_cfg, query  # noqa: E402
from include.medallion.runner import render_sql  # noqa: E402


def main() -> None:
    cfg = load_cfg()
    print(f"CONFIG_DATABASE={cfg['database']}")
    conn = connect()
    try:
        _, rows = query(conn, render_sql("checks/gold_high_water.sql", ds="2026-01-01", cfg=cfg))
        value = rows[0][0] if rows and rows[0][0] else "NONE"
    except Exception as exc:  # noqa: BLE001
        if "does not exist" not in str(exc):
            raise
        value = "NONE"
    finally:
        conn.close()
    print(f"GOLD_HIGH_WATER={value}")


if __name__ == "__main__":
    main()
