"""Замеры ParcelTrack в локальном PostgreSQL и файловой SQLite."""

import argparse
import hashlib
import signal
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from parceltrack import workload
from parceltrack.database import DATA_DIR, environment, load, postgres
from parceltrack.results import Results, Series
from report import print_pdf, render


def build_indexes(db, statements):
    costs = {}
    for name, statement in statements.items():
        start = perf_counter_ns()
        db.execute(statement)
        db.commit()
        costs[name] = (perf_counter_ns() - start) / 1e6
    db.execute("ANALYZE")
    return costs


def normalize(query, rows):
    # SQLite уже возвращает текст UTC. Только Q2 не задаёт порядок.
    if isinstance(rows[0][-1], datetime):
        rows = [(*row[:-1], row[-1].isoformat(sep=" ")) for row in rows]
    if query == "Q2":
        rows.sort()
    return rows


def select(cur, sql, params):
    start = perf_counter_ns()
    cur.execute(sql, params)
    rows = cur.fetchall()
    elapsed = perf_counter_ns() - start
    return elapsed / 1e6, rows


def measure(cur, query, sql, params):
    for _ in range(workload.WARMUPS):
        select(cur, sql, params)
    samples = []
    for _ in range(workload.REPEATS):
        ms, rows = select(cur, sql, params)
        samples.append(ms)
    if not rows or (query == "Q1" and not 15 <= len(rows) <= 50):
        raise ValueError(f"{query} вернул {len(rows)} строк")
    rows = normalize(query, rows)
    digest = hashlib.sha256(repr(rows).encode()).hexdigest()
    return Series(len(rows), digest, samples), rows


def run_case(db, key, queries, results):
    size, engine, case = key
    print(f"  {engine} {case}", flush=True)
    pg = engine == "PostgreSQL"
    explain = "EXPLAIN (ANALYZE, BUFFERS) " if pg else "EXPLAIN QUERY PLAN "
    plans = {}
    with closing(db.cursor()) as cur:
        for query, sql in queries.items():
            if pg:
                sql = sql.replace("?", "%s")
            params = workload.PARAMS.get(query, ())
            series, rows = measure(cur, query, sql, params)
            results.series[size, engine, case, query] = series
            if key == (workload.SIZES[0], "SQLite", "B"):
                results.examples[query] = rows
            del rows
            cur.execute(explain + sql, params)
            plans[query] = "\n".join(" | ".join(map(str, row)) for row in cur.fetchall())
    results.plans[key] = plans


def benchmark(seed):
    queries = workload.sections(workload.SQL / "queries.sql")
    statements = workload.indexes()
    results = Results(
        {
            "seed": seed,
            "warmups": workload.WARMUPS,
            "repeats": workload.REPEATS,
            "parcel": workload.PARCEL,
            "period": workload.PERIOD,
            "started": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "datasets": [],
        }
    )
    with TemporaryDirectory(prefix=".parcel-", dir=DATA_DIR) as tmp, postgres(Path(tmp)) as pg:
        for size in workload.SIZES:
            print(f"{size:,} событий. Генерация и загрузка", flush=True)
            dbfile = Path(tmp) / f"{size}.sqlite"
            with closing(sqlite3.connect(dbfile, cached_statements=0)) as lite:
                results.meta["datasets"].append(load(pg, lite, size, seed))
                if "environment" not in results.meta:
                    results.meta["environment"] = environment(pg, lite)
                for engine, db in (("PostgreSQL", pg), ("SQLite", lite)):
                    run_case(db, (size, engine, "A"), queries, results)
                    results.costs[size, engine] = build_indexes(db, statements)
                    run_case(db, (size, engine, "B"), queries, results)
    return results


def terminate(signum, frame):
    # При docker stop даём контекстным менеджерам закрыть PostgreSQL и удалить БД.
    raise SystemExit(128 + signum)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, terminate)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", type=Path, default=workload.ROOT / "build")
    parser.add_argument("--pdf", action="store_true")
    args = parser.parse_args()
    out = args.out.resolve()
    results = benchmark(args.seed)
    results.save(out)
    render(out)
    if args.pdf:
        print_pdf(out)
    runs = sum(len(s.samples) for s in results.series.values())
    print(f"Серий: {len(results.series)}, замеров: {runs}. Результаты в {out}")
