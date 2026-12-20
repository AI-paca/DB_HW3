import sqlite3
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from parceltrack.generate import generate
from parceltrack.workload import SQL, sections


class GeneratorTests(unittest.TestCase):
    def test_seed_and_distribution(self):
        data = generate(10_000, 42)
        self.assertEqual(data, generate(10_000, 42))
        self.assertNotEqual(data["parcels"], generate(10_000, 43)["parcels"])
        self.assertEqual(len(data["customers"]), 500)
        self.assertEqual(len(data["warehouses"]), 20)
        self.assertEqual(len(data["parcels"]), 2_000)
        self.assertEqual(len(data["tracking_events"]), 10_000)
        delivered = sum(row[2] == "delivered" for row in data["parcels"])
        self.assertTrue(0.75 <= delivered / 2000 <= 0.90)
        self.assertEqual(Counter(e[1] for e in data["tracking_events"])[1], 24)


class ParcelTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = sqlite3.connect(Path(tmp.name) / "fixture.sqlite")
        self.addCleanup(self.db.close)
        self.db.executescript((SQL / "sqlite.sql").read_text())
        self.db.executescript("""
            INSERT INTO customers VALUES (1, 'Клиент');
            INSERT INTO warehouses VALUES (1, 'А', 'Омск'), (2, 'Б', 'Уфа'), (3, 'В', 'Тула');
            INSERT INTO parcels VALUES (1, 1, 'delivered', 100), (2, 1, 'in_transit', 200),
                                       (3, 1, 'created', 50);
        """)

        # Совпадения по времени, границы периода, пустой склад и склад с одной записью.
        self.start, self.end = "2025-02-01 00:00:00", "2025-02-08 00:00:00"
        self.events = [(i, 1, 1, "accepted", self.start) for i in range(1, 12)]
        self.events += [
            (12, 1, 1, "arrived", self.start),
            (13, 2, 1, "arrived", self.end),
            (14, 1, 2, "arrived", "2025-01-31 23:59:59"),
        ]
        self.db.executemany("INSERT INTO tracking_events VALUES (?, ?, ?, ?, ?)", self.events)

    def test_constraints(self):
        for values in (
            "4, 99, 'delivered', 1",
            "4, 1, 'created', 0",
            "4, 1, 'created', 1.5",
            "4, 1, NULL, 5",
            "4, 1, 'lost', 5",
        ):
            with self.subTest(values=values), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute(f"INSERT INTO parcels VALUES ({values})")

    def test_event_constraints(self):
        for values in (
            (15, 99, 1, "arrived", self.start),
            (15, 1, 99, "arrived", self.start),
            (15, 1, 1, None, self.start),
            (15, 1, 1, "arrived", "invalid"),
            (15, 1, 1, "arrived", None),
        ):
            with self.subTest(values=values), self.assertRaises(sqlite3.IntegrityError):
                self.db.execute("INSERT INTO tracking_events VALUES (?, ?, ?, ?, ?)", values)

    def check_queries(self, cases):
        queries = sections(SQL / "queries.sql")
        for case in ("A", "B"):
            if case == "B":
                self.db.executescript((SQL / "indexes.sql").read_text())
            for q, params, expected in cases:
                with self.subTest(query=q, case=case):
                    rows = self.db.execute(queries[q], params).fetchall()
                    self.assertEqual(rows, expected)

    def test_filters_and_warehouse_counts(self):
        self.check_queries(
            [
                ("Q2", (), [(1, 1, "delivered", 100)]),
                ("Q4", (), [(1, "А", 13, 2), (2, "Б", 1, 1)]),
                ("Q5", ("arrived", self.start, self.end), [(12, 1, 1, "arrived", self.start)]),
            ]
        )

    def test_history_and_latest_events(self):
        history = [(i, w, kind, t) for i, p, w, kind, t in self.events if p == 1]
        latest = sorted(history, key=lambda row: (row[3], row[0]), reverse=True)
        self.check_queries(
            [
                ("Q1", (1,), history),
                ("Q3", (1,), latest[:10]),
                (
                    "Q6",
                    (),
                    [
                        (1, 13, 2, self.end),
                        (1, 12, 1, self.start),
                        (1, 11, 1, self.start),
                        (2, 14, 1, "2025-01-31 23:59:59"),
                    ],
                ),
            ]
        )
