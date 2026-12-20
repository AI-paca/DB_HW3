"""Один формат для замеров и повторной сборки отчёта из CSV."""

import csv
import json
import math
import re
from collections import defaultdict
from dataclasses import dataclass, field
from itertools import product
from statistics import median

from .workload import COLUMNS, ENGINES, LABELS, QUERIES, SIZES, indexes, sections

FIELDS = {
    "timings": "events engine case query run ms",
    "summary": "events engine case query rows runs min_ms median_ms max_ms sha256",
    "indexes": "events engine index ms",
}


@dataclass
class Series:
    rows: int
    sha256: str
    samples: list[float]

    @property
    def median(self):
        return median(self.samples)

    @property
    def stats(self):
        return min(self.samples), self.median, max(self.samples)


@dataclass
class Results:
    meta: dict
    series: dict[tuple[int, str, str, str], Series] = field(default_factory=dict)
    plans: dict[tuple[int, str, str], dict[str, str]] = field(default_factory=dict)
    costs: dict[tuple[int, str], dict[str, float]] = field(default_factory=dict)
    examples: dict[str, list] = field(default_factory=dict)

    def speed(self, size, engine, query):
        before = self.series[size, engine, "A", query]
        after = self.series[size, engine, "B", query]
        return before.median / after.median

    def growth(self, size, engine, case, query):
        previous = self.series[size // 10, engine, case, query]
        return self.series[size, engine, case, query].median / previous.median

    def check_repeat(self, other):
        for field in ("seed", "parcel", "period", "datasets", "warmups", "repeats"):
            if self.meta[field] != other.meta[field]:
                raise ValueError(f"Параметры прогонов различаются: {field}")
        for key, first in self.series.items():
            second = other.series[key]
            if (first.rows, first.sha256) != (second.rows, second.sha256):
                raise ValueError(f"Выдача в двух прогонах различается: {key}")

    def validate(self):
        if self.meta["warmups"] != 2 or self.meta["repeats"] < 7:
            raise ValueError("Нужно два прогрева и минимум семь повторов")
        if set(self.series) != set(product(SIZES, ENGINES, "AB", QUERIES)):
            raise ValueError("Неполная матрица замеров")
        for key in product(SIZES, ENGINES, "AB"):
            plans = self.plans.get(key, {})
            if list(plans) != list(QUERIES) or not all(p.strip() for p in plans.values()):
                raise ValueError(f"Проверьте планы Q1–Q6 {key}")
        if set(self.costs) != set(product(SIZES, ENGINES)):
            raise ValueError("Неполная матрица индексов")
        names = indexes().keys()
        for group, costs in self.costs.items():
            if costs.keys() != names or not all(0 < ms < math.inf for ms in costs.values()):
                raise ValueError(f"Проверьте время индексации {group}")

        expected = {}
        for key, series in self.series.items():
            size, _, _, query = key
            if len(series.samples) != self.meta["repeats"] or not all(
                0 < ms < math.inf for ms in series.samples
            ):
                raise ValueError(f"Проверьте замеры {key}")
            if series.rows < 1 or not re.fullmatch("[0-9a-f]{64}", series.sha256):
                raise ValueError(f"Проверьте число строк и SHA-256 {key}")
            result = series.rows, series.sha256
            if result != expected.setdefault((size, query), result):
                raise ValueError(f"Различаются результаты {key}")

    def save(self, out):
        self.validate()
        out.mkdir(parents=True, exist_ok=True)
        for (size, engine, case), plans in self.plans.items():
            folder = out / "plans" / str(size)
            folder.mkdir(parents=True, exist_ok=True)
            text = "\n".join(f"-- {q}\n{plan}\n" for q, plan in plans.items())
            (folder / f"{engine}_{case}.txt").write_text(text)

        for query, values in self.examples.items():
            folder = out / "rows" / str(SIZES[0])
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / f"{query}.csv").open("w", newline="") as file:
                writer = csv.writer(file, lineterminator="\n")
                writer.writerow(COLUMNS[query])
                for row in values:
                    writer.writerow(LABELS.get(v, v) for v in row)

        rows = {name: [] for name in FIELDS}
        for key, series in self.series.items():
            for i, ms in enumerate(series.samples, 1):
                rows["timings"].append((*key, i, ms))
            rows["summary"].append(
                (*key, series.rows, len(series.samples), *series.stats, series.sha256)
            )
        for group, costs in self.costs.items():
            rows["indexes"].extend((*group, name, ms) for name, ms in costs.items())
        for name, values in rows.items():
            with (out / f"{name}.csv").open("w", newline="") as file:
                writer = csv.writer(file, lineterminator="\n")
                writer.writerow(FIELDS[name].split())
                writer.writerows(values)
        (out / "metadata.json").write_text(
            json.dumps(self.meta, ensure_ascii=False, indent=2) + "\n"
        )


def csv_rows(out, name):
    with (out / f"{name}.csv").open(newline="") as file:
        reader = csv.reader(file)
        if next(reader, None) != FIELDS[name].split():
            raise ValueError(f"Неверный заголовок {name}.csv")
        yield from reader


def read_results(out):
    results = Results(json.loads((out / "metadata.json").read_text()))
    samples = defaultdict(list)
    for size, engine, case, query, run, ms in csv_rows(out, "timings"):
        key = int(size), engine, case, query
        if int(run) != len(samples[key]) + 1:
            raise ValueError(f"Неверный номер повтора {key}")
        samples[key].append(float(ms))

    for size, engine, case, query, rows, runs, low, mid, high, digest in csv_rows(out, "summary"):
        key = int(size), engine, case, query
        values = samples.pop(key, None)
        if not values or len(values) != int(runs):
            raise ValueError(f"Нет замеров или повтор сводной строки {key}")
        series = Series(int(rows), digest, values)
        if series.stats != (float(low), float(mid), float(high)):
            raise ValueError(f"Статистика не совпадает с замерами {key}")
        results.series[key] = series
    if samples:
        raise ValueError("В сводке пропущены замеры")

    for size, engine, name, ms in csv_rows(out, "indexes"):
        costs = results.costs.setdefault((int(size), engine), {})
        if name in costs:
            raise ValueError(f"Повтор индекса {size} {engine} {name}")
        costs[name] = float(ms)
    for size, engine, case in product(SIZES, ENGINES, "AB"):
        path = out / "plans" / str(size) / f"{engine}_{case}.txt"
        results.plans[size, engine, case] = sections(path)
    results.validate()
    return results
