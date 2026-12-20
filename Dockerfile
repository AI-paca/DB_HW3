FROM debian:trixie-slim
ARG DEBIAN_MIRROR=deb.debian.org

# initdb запускается самим тестом. Между сборками сохраняем скачанные пакеты.
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    rm -f /etc/apt/apt.conf.d/docker-clean \
    && sed -i "s|deb.debian.org|$DEBIAN_MIRROR|g" /etc/apt/sources.list.d/debian.sources \
    && mkdir -p /etc/postgresql-common \
    && echo 'create_main_cluster = false' > /etc/postgresql-common/createcluster.conf \
    && apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       postgresql-17 python3 python3-psycopg python3-jinja2 chromium-headless-shell fonts-liberation

ARG BENCH_UID=1000
RUN useradd --create-home --uid "$BENCH_UID" bench && install -d -o bench -g bench /home/bench/app
ENV PATH="/usr/lib/postgresql/17/bin:${PATH}" LANG=C.UTF-8 PYTHONUNBUFFERED=1 \
    BROWSER_BIN=/usr/bin/chromium-headless-shell
WORKDIR /home/bench/app
COPY --chown=bench:bench . .
USER bench
RUN python3 -m unittest
ENTRYPOINT ["python3", "benchmark.py", "--pdf", "--out", "/out"]
