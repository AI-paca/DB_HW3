"""Один набор строк для обеих СУБД. Время в UTC с точностью до секунды."""

from datetime import datetime, timedelta
from random import Random

from .workload import PARCEL

CITIES = (
    "Москва",
    "Казань",
    "Самара",
    "Омск",
    "Уфа",
    "Новосибирск",
    "Тула",
    "Краснодар",
    "Санкт-Петербург",
    "Пермь",
    "Воронеж",
    "Екатеринбург",
    "Саратов",
    "Тверь",
    "Иркутск",
    "Владивосток",
    "Челябинск",
    "Томск",
    "Калуга",
    "Рязань",
)


def generate(size, seed):
    rng = Random(seed)
    customers = [(i, f"Клиент {i}") for i in range(1, size // 20 + 1)]
    warehouses = [(i, f"Склад {i:02d}", city) for i, city in enumerate(CITIES, 1)]
    parcels = []
    for i in range(1, size // 5 + 1):
        status = rng.choices(("delivered", "in_transit", "created"), (82, 13, 5))[0]
        if i == PARCEL:
            status = "delivered"
        parcels.append((i, rng.randint(1, len(customers)), status, rng.randint(1, 30_000)))
    lengths = route_lengths(rng, parcels, size)
    events = tracking_events(rng, warehouses, parcels, lengths)
    return dict(customers=customers, warehouses=warehouses, parcels=parcels, tracking_events=events)


def route_lengths(rng, parcels, size):
    lengths = {i: 2 for i, _, status, _ in parcels if status != "created"}
    # У контрольной посылки 24 события. Остальным распределяем остаток с весами 5 и 1.
    lengths[PARCEL] = 24
    pool = []
    for parcel in lengths:
        if parcel != PARCEL:
            pool.extend([parcel] * (5 if parcel % 5 == 0 else 1))
    for _ in range(size - sum(lengths.values())):
        lengths[rng.choice(pool)] += 1
    return lengths


def tracking_events(rng, warehouses, parcels, lengths):
    # Частота выбора склада убывает от 20/210 до 1/210.
    hubs = [i for i, _, _ in warehouses for _ in range(len(warehouses) + 1 - i)]
    events = []
    for parcel, length in lengths.items():
        if parcel == PARCEL:
            time = datetime(2025, 2, 1)
        else:
            time = datetime(2025, 1, 1) + timedelta(seconds=rng.randrange(90 * 86400))
        delivered = parcels[parcel - 1][2] == "delivered"
        warehouse = rng.choice(hubs)
        for step in range(length):
            if step == 0:
                kind = "accepted"
            elif step == length - 1 and delivered:
                kind = "delivered"
            elif step % 2:
                kind = "arrived"
                warehouse = rng.choice(hubs)
            else:
                kind = "departed"
            events.append((parcel, warehouse, kind, time.isoformat(sep=" ")))
            time += timedelta(seconds=rng.randint(1800, 43200))

    # Порядок записи в журнал не определяет порядок событий по времени.
    rng.shuffle(events)
    for i, event in enumerate(events, 1):
        events[i - 1] = (i, *event)
    return events
