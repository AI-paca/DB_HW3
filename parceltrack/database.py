"""Временный кластер PostgreSQL и загрузка одного набора в обе базы."""

import shlex
import subprocess
from contextlib import contextmanager

import psycopg

from .generate import generate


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


def load(pg, lite, size, seed):
    """Загрузить одинаковые данные в пустые таблицы PostgreSQL и SQLite."""
    data = generate(size, seed)
    counts = {table: len(rows) for table, rows in data.items()}
    if counts != dict(customers=size // 20, warehouses=20, parcels=size // 5, tracking_events=size):
        raise ValueError(f"Неверное число строк в наборе на {size} событий: {counts}")
    counts["delivered"] = sum(row[2] == "delivered" for row in data["parcels"])
    if not 0.75 <= counts["delivered"] / counts["parcels"] <= 0.90:
        raise ValueError("Доля доставленных посылок вне диапазона 75–90 %")

    lite.execute("PRAGMA foreign_keys = ON")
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
