import unittest
from copy import deepcopy
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from parceltrack.results import Results, Series, read_results
from parceltrack.workload import ENGINES, QUERIES, SIZES, indexes


class ResultTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.results = Results({"warmups": 2, "repeats": 7})
        costs = dict.fromkeys(indexes(), 3.0)
        for size, engine in product(SIZES, ENGINES):
            self.results.costs[size, engine] = costs.copy()
            for case in "AB":
                self.results.plans[size, engine, case] = dict.fromkeys(QUERIES, "SCAN")
                for query in QUERIES:
                    self.results.series[size, engine, case, query] = Series(
                        24, "a" * 64, [1.0, 2.0, 5.0, 7.0, 6.0, 3.0, 4.0]
                    )

    def test_repeat(self):
        self.results.meta.update(seed=42, parcel=1, period=[], datasets=[])
        other = deepcopy(self.results)
        other.series[10_000, "SQLite", "B", "Q1"].samples[0] = 0.1
        self.results.check_repeat(other)
        other.meta["seed"] = 7
        with self.assertRaisesRegex(ValueError, "seed"):
            self.results.check_repeat(other)
        other.meta["seed"] = 42
        for engine, case in product(ENGINES, "AB"):
            other.series[10_000, engine, case, "Q1"].sha256 = "b" * 64
        other.validate()
        with self.assertRaisesRegex(ValueError, "Q1"):
            self.results.check_repeat(other)

    def test_round_trip(self):
        self.results.save(self.out)
        self.assertEqual(read_results(self.out), self.results)

    def test_wrong_median(self):
        self.results.save(self.out)
        summary = self.out / "summary.csv"
        summary.write_text(summary.read_text().replace(",4.0,", ",5.0,", 1))
        with self.assertRaisesRegex(ValueError, "Статистика"):
            read_results(self.out)

    def test_different_rows_with_same_count(self):
        self.results.series[10_000, "SQLite", "B", "Q1"].sha256 = "b" * 64
        with self.assertRaisesRegex(ValueError, "Различаются результаты"):
            self.results.save(self.out)

    def test_missing_plan(self):
        del self.results.plans[100_000, "PostgreSQL", "A"]["Q6"]
        with self.assertRaisesRegex(ValueError, "планы"):
            self.results.save(self.out)
