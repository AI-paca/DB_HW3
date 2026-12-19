import sqlite3
import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from parceltrack.generate import generate
from parceltrack.workload import PARAMS, SQL, indexes, sections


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


class EventQueryTests(unittest.TestCase):
    def test_event_order_before_and_after_indexing(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        db = sqlite3.connect(Path(tmp.name) / "events.db")
        self.addCleanup(db.close)
        db.execute("""
            CREATE TABLE tracking_events (
                id INTEGER PRIMARY KEY, parcel_id INTEGER, warehouse_id INTEGER,
                event_type TEXT, event_time TEXT
            )
        """)
        # При равном времени первым идёт событие с большим id.
        early = "2025-02-01 12:00:00"
        late = "2025-02-01 13:00:00"
        events = [(1, 1, 1, "arrived", late)]
        events.extend((i, 1, 1, "arrived", early) for i in range(2, 12))
        events.append((12, 2, 2, "arrived", late))
        db.executemany("INSERT INTO tracking_events VALUES (?, ?, ?, ?, ?)", events)

        expected = {
            "Q1": [(1, 1, "arrived", late)] + [(i, 1, "arrived", early) for i in range(2, 12)],
            "Q3": [(1, 1, "arrived", late)] + [(i, 1, "arrived", early) for i in range(11, 2, -1)],
            "Q6": [(1, 1, 1, late), (1, 11, 1, early), (1, 10, 1, early), (2, 12, 2, late)],
        }
        queries = sections(SQL / "queries.sql")
        for case in ("A", "B"):
            if case == "B":
                for ddl in indexes().values():
                    db.execute(ddl)
            for query, rows in expected.items():
                with self.subTest(case=case, query=query):
                    result = db.execute(queries[query], PARAMS.get(query, ()))
                    self.assertEqual(result.fetchall(), rows)
