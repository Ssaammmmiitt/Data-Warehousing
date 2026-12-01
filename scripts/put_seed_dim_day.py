"""PUT data/seed/seed_dim_day.csv to MEDALLION_HIST_DB stage (Phase 7a).

    docker compose run --rm airflow-cli python /opt/airflow/scripts/put_seed_dim_day.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.put_history_files import connect, load_cfg  # noqa: E402

FORBIDDEN = "MEDALLION_DB"


def main() -> None:
    cfg = load_cfg()
    database = cfg["database"]
    if database == FORBIDDEN:
        raise SystemExit(f"Refuse PUT: database is {FORBIDDEN}; import variables_hist.json")
    seed = cfg.get("seed_path", "/opt/airflow/data/seed")
    path = Path(seed) / "seed_dim_day.csv"
    if not path.is_file():
        raise SystemExit(f"Missing {path}")
    stage = f"@{database}.{cfg['schemas']['bronze']}.MY_INT_STAGE/seed/"
    sql = (
        f"PUT file://{seed}/seed_dim_day.csv {stage} "
        f"AUTO_COMPRESS=TRUE OVERWRITE=TRUE SOURCE_COMPRESSION=NONE"
    )
    print(f"database={database}")
    print(sql)
    conn = connect()
    cur = conn.cursor()
    try:
        cur.execute(f"USE WAREHOUSE {cfg['warehouse']}")
        cur.execute(f"USE DATABASE {database}")
        cur.execute(sql)
        print(cur.fetchall())
    finally:
        cur.close()
        conn.close()
    print("PUT seed done. Next: include/sql/bulk/25_dim_day.sql")


if __name__ == "__main__":
    main()
