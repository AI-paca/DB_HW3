"""Общие параметры замеров, тестов и отчёта."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQL = ROOT / "sql"
SIZES = (10_000, 100_000, 1_000_000)
ENGINES = ("PostgreSQL", "SQLite")
WARMUPS, REPEATS = 2, 7
PARCEL = 1
PERIOD = ("arrived", "2025-02-01 00:00:00", "2025-02-08 00:00:00")
PARAMS = {"Q1": (PARCEL,), "Q3": (PARCEL,), "Q5": PERIOD}
QUERIES = {
    "Q1": "История посылки",
    "Q2": "Доставленные посылки",
    "Q3": "Последние 10 событий",
    "Q4": "Статистика складов",
    "Q5": "События за неделю",
    "Q6": "Три последних события каждого склада",
}


def sections(path):
    """Пары идентификатор → текст из queries.sql или файла планов."""
    parts = re.split(r"^-- (Q\d+)\n", path.read_text(), flags=re.M)
    if parts[0].strip() or parts[1::2] != list(QUERIES) or any(not s.strip() for s in parts[2::2]):
        raise ValueError(f"{path}: нужны разделы Q1–Q6 по порядку")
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


# Названия столбцов в CSV с выдачей на 10 000 событий.
EVENT_FIELDS = ("Событие", "Склад", "Тип события", "Дата и время, UTC")
COLUMNS = {
    "Q1": EVENT_FIELDS,
    "Q2": ("Посылка", "Клиент", "Статус", "Вес, г"),
    "Q3": EVENT_FIELDS,
    "Q4": ("Склад", "Название", "События", "Уникальные посылки"),
    "Q5": ("Событие", "Посылка", "Склад", "Тип события", "Дата и время, UTC"),
    "Q6": ("Склад", "Событие", "Посылка", "Дата и время, UTC"),
}

LABELS = {
    "accepted": "Принята",
    "delivered": "Доставлена",
    "departed": "Отправлена",
    "arrived": "Прибыла",
}
