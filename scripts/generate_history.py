"""Write the full history (default 2023-01-01 .. 2026-11-24) for the Snowflake bulk load.

Same files as the daily DAG writes, from the same function (generate_complex.generate_pipeline_days),
so a day loaded by the DAG and the same day loaded by the bulk SQL see byte-identical input.

    data/history/files/<source>_YYYYMMDD.csv   four files per day (PUT to @MY_INT_STAGE/history/)
    data/history/defect_log.txt               planted defects per day (the live store log is untouched)

Run (inside the hist Airflow container, so it is the same Python as the DAG):
    docker compose run --rm airflow-cli python /opt/airflow/scripts/generate_history.py
    docker compose run --rm airflow-cli python /opt/airflow/scripts/generate_history.py 2023-01-01 2026-11-24
"""
from __future__ import annotations

import shutil
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import generate_complex as g

HISTORY_DIR = Path(__file__).resolve().parent.parent / "data" / "history"
FILES_DIR = HISTORY_DIR / "files"
DEFAULT_START = date(2023, 1, 1)
DEFAULT_END = date(2026, 11, 24)
CHUNK_DAYS = 90


def main() -> None:
    start = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_START
    end = date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else DEFAULT_END
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]

    # A clean folder: a file left from an older, longer run would otherwise be PUT and loaded.
    if FILES_DIR.exists():
        shutil.rmtree(FILES_DIR)
    FILES_DIR.mkdir(parents=True)
    log = HISTORY_DIR / "defect_log.txt"
    log.unlink(missing_ok=True)

    t0 = time.time()
    lines = inventory = 0
    net = 0.0
    for i in range(0, len(days), CHUNK_DAYS):
        chunk = days[i:i + CHUNK_DAYS]
        summary = g.generate_pipeline_days(chunk, landing_dir=FILES_DIR, defect_log_path=log, verbose=False)
        lines += sum(s["sales_rows"] for s in summary)
        inventory += sum(s["inventory_rows"] for s in summary)
        net += sum(s["net_sales_amt"] for s in summary)
        print(f"  {chunk[0]} .. {chunk[-1]}  ({time.time() - t0:5.1f} s)")

    files = len(list(FILES_DIR.glob("*.csv")))
    size_mb = sum(f.stat().st_size for f in FILES_DIR.glob("*.csv")) / 1e6
    print(f"history {start} .. {end}: {len(days)} days, {files} files, {size_mb:.0f} MB")
    print(f"  sales lines {lines:,}  inventory rows {inventory:,}  file net {net:,.2f}")
    print(f"  wrote {FILES_DIR} in {time.time() - t0:.1f} s")
    if files != 4 * len(days):
        raise SystemExit(f"expected {4 * len(days)} files, found {files}")


if __name__ == "__main__":
    main()
