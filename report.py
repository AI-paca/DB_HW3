"""Сборка автономного HTML и печатной версии из сохранённого эксперимента."""

import argparse
import csv
import math
import os
import re
import shutil
import subprocess
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from parceltrack.results import read_results
from parceltrack.workload import COLUMNS, ENGINES, QUERIES, ROOT, SIZES, SQL, indexes, sections

DOWNLOADS = {
    "report.pdf": "Отчёт PDF",
    "timings.csv": "Замеры CSV",
    "summary.csv": "Сводка CSV",
    "indexes.csv": "Индексы CSV",
    "metadata.json": "Окружение JSON",
}
TEAM_HEADER = re.compile(r"^## Команда\n+\| ([^|\n]+) \| ([^|\n]+) \|$", re.M)


def team():
    header = TEAM_HEADER.search((ROOT / "README.md").read_text())
    if not header:
        raise ValueError("В заголовке таблицы «Команда» нужны два имени")
    return tuple(name.split(" (")[0] for name in header.groups())


def chart_axes(results):
    times = []
    for engine, query in product(ENGINES, QUERIES):
        times.extend(results.series[SIZES[1], engine, "B", query].samples)
    ratios = [results.speed(n, e, q) for n, e, q in product(SIZES[:2], ENGINES, QUERIES)]
    return log_axis(times), log_axis([0.8, 1, *ratios], detailed=True)


def number(value, decimals=0):
    return f"{value:,.{decimals}f}".replace(",", "\u00a0").replace(".", ",")


def log_axis(values, detailed=False):
    low, high = math.log10(min(values)), math.log10(max(values))
    start = low - 0.1 if detailed else math.floor(low)
    end = high + 0.1 if detailed else math.ceil(high)
    ticks = {}
    for power in range(math.floor(start), math.ceil(end) + 1):
        for factor in [1, 3] if detailed else [1]:
            t = factor * 10**power
            if start <= math.log10(t) <= end:
                ticks[t] = number(t, max(0, -power))
    return dict(ticks=ticks, pos=lambda v: (math.log10(v) - start) / (end - start))


def examples(out, results):
    for q in QUERIES:
        path = out / "rows" / str(SIZES[0]) / f"{q}.csv"
        with path.open(newline="") as source:
            headers, *rows = csv.reader(source)
        if (
            tuple(headers) != COLUMNS[q]
            or len(rows) != results.series[SIZES[0], "SQLite", "B", q].rows
        ):
            raise ValueError(f"Проверьте заголовок и число строк в {path}")
        yield q, (headers, rows[:6])


def templates():
    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters["num"] = number
    return env


def render(out, *, site=None, results=None, summary_link="index.html"):
    results = results or read_results(out)
    times, ratios = chart_axes(results)
    html = templates().get_template("report.html").render(
        team=team(),
        examples=dict(examples(out, results)),
        engines=ENGINES,
        sizes=SIZES,
        queries=QUERIES,
        downloads=DOWNLOADS if site else {},
        summary_link=summary_link,
        meta=results.meta,
        data=results.series,
        plans=results.plans,
        costs=results.costs,
        speed=results.speed,
        growth=results.growth,
        times=times,
        ratios=ratios,
        indexes=list(indexes()),
        sql=sections(SQL / "queries.sql"),
        ddl=(SQL / "indexes.sql").read_text(),
    )
    target = out / "report.html"
    if site:
        site.mkdir(exist_ok=True, parents=True)
        for filename in DOWNLOADS:
            shutil.copyfile(out / filename, site / filename)
        folder = site / "rows" / str(SIZES[0])
        folder.mkdir(parents=True, exist_ok=True)
        for q in QUERIES:
            shutil.copyfile(out / "rows" / str(SIZES[0]) / f"{q}.csv", folder / f"{q}.csv")
        target = site / "report.html"
    target.write_text(html)
    return target


def build_pages(out, repeat=None):
    site = ROOT / "_site"
    local = read_results(out)
    docker = read_results(repeat) if repeat else None
    if docker:
        if not docker.meta["environment"].get("image_id"):
            raise ValueError("Для сравнения нужен прогон Docker. Выполните sh run.sh --docker")
        local.check_repeat(docker)
        render(repeat, site=site, results=docker)
        render(out, site=site / "local", results=local, summary_link="../index.html")
    else:
        render(out, site=site, results=local)
    shutil.copytree(ROOT / "templates/fonts", site / "fonts", dirs_exist_ok=True)
    summary = templates().get_template("compare.html").render(
        local=local, docker=docker, sizes=SIZES, engines=ENGINES, queries=QUERIES,
    )
    target = site / "index.html"
    target.write_text(summary)
    return target


def print_pdf(out):
    browsers = ["chromium", "chromium-browser", "google-chrome-stable", "google-chrome", "vivaldi"]
    browser = os.getenv("BROWSER_BIN") or next(filter(None, map(shutil.which, browsers)), None)
    if not browser:
        raise SystemExit("HTML готов. Для PDF установите Chromium или укажите BROWSER_BIN.")
    with TemporaryDirectory() as profile, TemporaryDirectory(dir=out) as tmp:
        pdf = Path(tmp) / "report.pdf"
        cmd = [
            browser,
            "--headless=new",
            "--disable-background-networking",
            "--no-first-run",
            "--no-pdf-header-footer",
            f"--user-data-dir={profile}",
            f"--print-to-pdf={pdf}",
            (out / "report.html").as_uri(),
        ]
        if os.getenv("BENCH_CONTAINER") == "1":
            # Chromium в контейнере без сети и без доступа к пользовательскому профилю.
            cmd.insert(1, "--no-sandbox")
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        if proc.returncode or not pdf.exists():
            raise SystemExit(f"Не удалось собрать PDF. {proc.stderr}")
        pdf.replace(out / "report.pdf")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "reproduction", help="Каталог замеров")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pdf", action="store_true", help="Напечатать HTML в PDF")
    mode.add_argument("--pages", action="store_true", help="Собрать сайт в _site/")
    parser.add_argument("--repeat", type=Path, help="Второй прогон для GitHub Pages")
    args = parser.parse_args()
    if args.repeat and not args.pages:
        parser.error("--repeat используется вместе с --pages")
    out = args.out.resolve()
    try:
        print(build_pages(out, args.repeat) if args.pages else render(out))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    if args.pdf:
        print_pdf(out)
        print(out / "report.pdf")
