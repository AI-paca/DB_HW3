# ParcelTrack: PostgreSQL и SQLite

[GitHub Pages](https://ai-paca.github.io/DB_HW3/) · [Полный отчёт](https://ai-paca.github.io/DB_HW3/report.html) · [Задание](Lab2_Database_Benchmark_Teams.pdf) · [Запросы](sql/queries.sql) · [Индексы](sql/indexes.sql)

## Команда

| Аверкина Виктория Олеговна (AI-paca) | Белов Сергей Алексеевич (clinch0) |
|---|---|
| Q1, Q3, Q6 | Q2, Q4, Q5 |
| [Генератор](parceltrack/generate.py) и [загрузка данных](parceltrack/database.py) | [Схемы и ограничения БД](sql/) |
| Локальный прогон и исходные замеры в CSV | [Сценарий замеров](benchmark.py) и [Docker Compose](compose.yaml) |
| Сверка результатов и сравнение двух прогонов на GitHub Pages | [Отчёт HTML и PDF](report.py), [публикация отчёта](.github/workflows/pages.yml) |

Для своих трёх запросов каждый отвечает за SQL, выбор индексов, тесты и разбор планов.

## Запуск

Из корня проекта на Linux с Docker и Compose v2 или новее выполните

```sh
sh run.sh --docker
xdg-open _site/index.html
```

На ПК и в GitHub Actions используется один образ из GitHub Container Registry.
До его публикации для проверки на своём компьютере выполните `sh run.sh --docker --build`.
Для закрытого образа нужен `docker login ghcr.io` с правом чтения пакетов.

Перед замерами в контейнере запускаются тесты.
Измерения выполняются в одном контейнере без сети. PostgreSQL подключается через Unix-сокет,
SQLite хранит данные в файле. Временные базы удаляются после прогона.
CSV, планы, настройки, автономный HTML и PDF сохраняются в `build/`, сайт — в `_site/`.

Для запуска без Docker нужны Python 3.10+, SQLite 3.37+, PostgreSQL с `initdb`, `pg_ctl` и `postgres` в PATH.
Для печати PDF нужен Chromium или Chrome. Запускайте от обычного пользователя.

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest -v
sh run.sh --seed 42
```

Для запуска без PDF используйте `python3 benchmark.py --seed 42 --out build/local`.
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
python3 report.py --pages --repeat build
python3 -m http.server 8000 --bind 127.0.0.1 --directory _site
```

Откройте [локальный сайт](http://127.0.0.1:8000/). Остановка — Ctrl+C.
В **Settings → Pages → Source** выберите **GitHub Actions**.
После отправки в main или ручного запуска **Actions → GitHub Pages → Run workflow**
сценарий выполняет `sh run.sh --docker`, публикует сайт и сверяет SHA-256 файла `report.html` на сайте и в сборке.
При изменении Dockerfile Actions собирает образ и отправляет его в GHCR. Тег — первые 16 символов SHA-256 файла Dockerfile.
Если GHCR отклонит загрузку, замеры пройдут в том же образе на машине Actions.

Первый график и `report.html` показывают замеры в Docker, второй график и `local/report.html` — сохранённый прогон.
Если замеры прервались, на сайте останется только сохранённый прогон.
В каждом прогоне обе СУБД работают на одном компьютере. Для сравнения сверяются параметры,
число строк и SHA-256 результатов. Нажмите на запрос, чтобы посмотреть SQL, замеры и планы.
Для сборки только по сохранённым данным выполните `python3 report.py --pages`.

В [metadata.json](https://ai-paca.github.io/DB_HW3/metadata.json) на сайте указаны идентификатор образа и ссылка на запуск Actions.
При ручном запуске на ПК поле `run_url` пустое. Для проверки скачайте «Сводка CSV» из отчёта Docker
и сравните `sha256sum summary.csv` со значением в журнале benchmark.

## Сохранённый прогон

[Отчёт PDF](reproduction/report.pdf) · [Автономный HTML](reproduction/report.html) · [Замеры](reproduction/timings.csv) · [Сводка](reproduction/summary.csv) · [Планы](reproduction/plans/) · [Строки Q1–Q6](reproduction/rows/10000/)

Локальные замеры выполнены на Intel Core i7-11850H, 62 ГиБ ОЗУ и NVMe SSD CT2000P510SSD8.
Arch Linux, ядро 7.3.9, PostgreSQL 18.7, SQLite 3.55.0, Python 3.14.10 и psycopg 3.3.10.
В PostgreSQL shared_buffers=128MB и work_mem=4MB. В SQLite journal_mode=delete и cache_size=-2000.
Результаты прогона без Docker записываются в `build/local/` отдельно от `reproduction/`.
Ускорение равно медиане A, делённой на медиану B. Значение меньше единицы означает замедление.
Параметры измерений и настройки СУБД сохранены в [metadata.json](reproduction/metadata.json).
