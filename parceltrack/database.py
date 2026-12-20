"""Временный кластер PostgreSQL и загрузка одного набора в обе базы."""

import os
import platform
import re
import shlex
import sqlite3
import subprocess
from contextlib import contextmanager
from pathlib import Path

import psycopg

from .generate import generate
from .workload import ROOT, SQL

DATA_DIR = Path(os.getenv("BENCH_DATA_DIR", ROOT))


@contextmanager
def postgres(directory):
    """Временный кластер доступен только через сокет в directory."""
    data = directory / "pg"
    subprocess.run(
        [
            "initdb",
            "-D",
            data,
            "-U",
            "bench",
            "--no-locale",
            "-E",
            "UTF8",
            "--auth-local=trust",
            "--auth-host=reject",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    control = ["pg_ctl", "-D", data, "-s", "-w"]
    options = f"-h '' -k {shlex.quote(str(directory))} -c autovacuum=off"
    log = directory / "pg.log"
    try:
        subprocess.run([*control, "-l", log, "-o", options, "start"], check=True)
    except subprocess.CalledProcessError:
        print(log.read_text())
        raise
    try:
        with psycopg.connect(
            host=str(directory),
            port=5432,
            dbname="postgres",
            user="bench",
            autocommit=True,
            prepare_threshold=None,
        ) as pg:
            yield pg
    finally:
        subprocess.run([*control, "-m", "fast", "stop"], check=True)


def disk_model():
    if os.getenv("BENCH_DISK"):
        return os.environ["BENCH_DISK"]
    device = DATA_DIR.stat().st_dev
    disk = Path(f"/sys/dev/block/{os.major(device)}:{os.minor(device)}").resolve()
    if (disk / "partition").exists():
        disk = disk.parent
    model = disk / "device/model"
    if not model.exists():
        return "модель диска недоступна"
    prefix = "NVMe SSD " if disk.name.startswith("nvme") else ""
    if not prefix and (disk / "queue/rotational").exists():
        prefix = "SSD " if (disk / "queue/rotational").read_text().strip() == "0" else "HDD "
    return prefix + model.read_text().strip()


def environment(pg, lite):
    cpu = re.search(r"^model name\s*: (.+)", Path("/proc/cpuinfo").read_text(), re.M)
    pg_keys = (
        "server_version",
        "shared_buffers",
        "work_mem",
        "effective_cache_size",
        "max_parallel_workers_per_gather",
        "fsync",
        "synchronous_commit",
        "autovacuum",
        "TimeZone",
    )
    lite_keys = (
        "foreign_keys",
        "journal_mode",
        "synchronous",
        "cache_size",
        "page_size",
        "temp_store",
    )
    return {
        "os": platform.freedesktop_os_release()["PRETTY_NAME"] + " " + platform.release(),
        "cpu": cpu[1] if cpu else platform.machine(),
        "ram_gib": round(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") / 2**30, 1),
        "disk": disk_model(),
        "python": platform.python_version(),
        "psycopg": f"{psycopg.__version__} ({psycopg.pq.__impl__})",
        "image": os.getenv("BENCH_IMAGE"),
        "image_id": os.getenv("BENCH_IMAGE_ID"),
        "run_url": os.getenv("BENCH_RUN_URL"),
        "postgres": {k: pg.execute(f"SHOW {k}").fetchone()[0] for k in pg_keys},
        "sqlite": {
            "version": sqlite3.sqlite_version,
            **{k: lite.execute(f"PRAGMA {k}").fetchone()[0] for k in lite_keys},
        },
    }


def load(pg, lite, size, seed):
    """Для каждого объёма создаём отдельную схему PostgreSQL и новый файл SQLite."""
    pg.execute(f"CREATE SCHEMA data_{size}")
    pg.execute(f"SET search_path TO data_{size}")
    pg.execute((SQL / "postgres.sql").read_text())
    lite.executescript((SQL / "sqlite.sql").read_text())
    data = generate(size, seed)
    counts = {table: len(rows) for table, rows in data.items()}
    if counts != dict(customers=size // 20, warehouses=20, parcels=size // 5, tracking_events=size):
        raise ValueError(f"Неверное число строк в наборе на {size} событий: {counts}")
    counts["delivered"] = sum(row[2] == "delivered" for row in data["parcels"])
    if not 0.75 <= counts["delivered"] / counts["parcels"] <= 0.90:
        raise ValueError("Доля доставленных посылок вне диапазона 75–90 %")

    if not lite.execute("PRAGMA foreign_keys").fetchone()[0]:
        raise ValueError("В SQLite отключены внешние ключи")

    with pg.transaction(), pg.cursor() as cur, lite:
        for table, rows in data.items():
            with cur.copy(f"COPY {table} FROM STDIN") as copy:
                for row in rows:
                    copy.write_row(row)
            placeholders = ", ".join(["?"] * len(rows[0]))
            lite.executemany(f"INSERT INTO {table} VALUES ({placeholders})", rows)

            for engine, db in (("PostgreSQL", pg), ("SQLite", lite)):
                total = db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                if total != len(rows):
                    raise ValueError(
                        f"{engine}, {table}: ожидалось {len(rows)} строк, получено {total}"
                    )
        if lite.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Нарушены внешние ключи SQLite")

    pg.execute("VACUUM ANALYZE " + ", ".join(data))
    lite.execute("ANALYZE")
    return counts
