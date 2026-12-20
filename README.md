# ParcelTrack: PostgreSQL и SQLite

[Задание](Lab2_Database_Benchmark_Teams.pdf) · [Запросы](sql/queries.sql) · [Индексы](sql/indexes.sql)

## Команда

| Аверкина Виктория Олеговна (AI-paca) | Белов Сергей Алексеевич (clinch0) |
|---|---|
| Q1, Q3, Q6 | Q2, Q4, Q5 |
| [Генератор](parceltrack/generate.py) и [загрузка данных](parceltrack/database.py) | [Схемы и ограничения БД](sql/) |
| Исходные замеры в CSV | [Сценарий замеров](benchmark.py) и [Docker Compose](compose.yaml) |
| Сверка результатов PostgreSQL и SQLite | [Отчёт HTML и PDF](report.py), [публикация отчёта](.github/workflows/pages.yml) |

Для своих трёх запросов каждый отвечает за SQL, выбор индексов, тесты и разбор планов.

## Запуск

Из корня проекта на Linux с Docker и Compose v2 или новее выполните

```sh
sh run.sh --docker --seed 42
xdg-open build/report.html
```

Во время сборки образа запускаются тесты. На первом запуске нужен интернет.
Измерения выполняются в одном контейнере без сети. PostgreSQL подключается через Unix-сокет,
SQLite хранит данные в файле. Временные базы удаляются после прогона.
CSV, планы, настройки, автономный HTML и PDF сохраняются в `build/`.

Для локального запуска нужны Python 3.10+, SQLite 3.37+, PostgreSQL с `initdb`, `pg_ctl` и `postgres` в PATH.
Для печати PDF нужен Chromium или Chrome. Запускайте от обычного пользователя.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest -v
sh run.sh --seed 42
```

Для запуска без PDF используйте `python3 benchmark.py --seed 42`.
Если тип диска недоступен в контейнере, задайте `BENCH_DISK` перед запуском.

## Как устроен эксперимент

Один набор строк на объём загружается через COPY и executemany. У посылки № 1 в Q1 и Q3 есть 24 события.
Q5 выбирает события arrived с 1 февраля до начала 8 февраля 2025 года по UTC.
В A есть только первичные ключи. В B добавлено пять индексов. Статистика обновляется после загрузки и индексации.

Каждая серия состоит из двух прогревов и семи замеров от execute до конца fetchall.
Время создания индексов и планы снимаются отдельно. После последнего повтора сверяются число строк
и SHA-256 выдачи обеих СУБД в A и B. Даты приводятся к единому формату UTC, строки Q2 сортируются вне таймера.

## Отчёт и GitHub Pages

Имена в HTML и PDF берутся из заголовка таблицы «Команда». После правки имён выполните `python3 report.py --pdf`.
Для сборки сайта из готового прогона достаточно Python и Jinja2.
В HTML откройте «SQL и замеры» и выберите запрос и объём. На 10 000 событий доступны примеры строк.

```sh
python3 report.py --out build --pages
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Откройте [локальный сайт](http://127.0.0.1:8000/). Остановка — Ctrl+C.
В **Settings → Pages → Source** выберите **GitHub Actions**.
После полного прогона на одном компьютере обновите весь каталог `reproduction/` результатами этого прогона. Не смешивайте замеры из разных окружений. Для публикации откройте Actions → GitHub Pages → Run workflow. Сценарий публикует сохранённый прогон без повторных измерений.

## Сохранённый прогон

[Отчёт PDF](reproduction/report.pdf) · [Автономный HTML](reproduction/report.html) · [Замеры](reproduction/timings.csv) · [Сводка](reproduction/summary.csv) · [Планы](reproduction/plans/) · [Строки Q1–Q6](reproduction/rows/10000/)

Предварительные данные из архива получены в одном контейнере на Intel Core i7-11850H, 62 ГиБ ОЗУ и NVMe SSD CT2000P510SSD8.
Debian 13, PostgreSQL 17.12, SQLite 3.46.1 и Python 3.13.5.
В PostgreSQL shared_buffers=128MB и work_mem=4MB. В SQLite journal_mode=delete и cache_size=-2000.
Повторные прогоны пишутся в `build/` отдельно от `reproduction/`.
Ускорение равно медиане A, делённой на медиану B. Значение меньше единицы означает замедление.
Параметры измерений и настройки СУБД сохранены в [metadata.json](reproduction/metadata.json).
