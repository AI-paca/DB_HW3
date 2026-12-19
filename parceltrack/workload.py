"""SQL-запросы и параметры выборки."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
PARCEL = 1
PARAMS = {"Q1": (PARCEL,), "Q3": (PARCEL,)}
QUERIES = {
    "Q1": "История посылки",
    "Q3": "Последние 10 событий",
    "Q6": "Три последних события каждого склада",
}


def sections(path):
    """Разделить SQL по заголовкам вида -- Q1."""
    parts = re.split(r"^-- (Q\d+)\n", path.read_text(), flags=re.M)
    if parts[0].strip() or parts[1::2] != list(QUERIES) or any(not s.strip() for s in parts[2::2]):
        raise ValueError(f"{path}: нужны разделы Q1, Q3, Q6 по порядку")
    return dict(zip(parts[1::2], map(str.strip, parts[2::2])))


def indexes():
    statements = {}
    for ddl in (SQL / "indexes.sql").read_text().split(";"):
        if not ddl.strip():
            continue
        match = re.match(r"CREATE INDEX (\w+) ON ", ddl.strip(), re.I)
        if not match or match[1] in statements:
            raise ValueError(f"Проверьте определение индекса: {ddl}")
        statements[match[1]] = ddl.strip()
    return statements
