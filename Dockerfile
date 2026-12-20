FROM debian:trixie-slim@sha256:353279db7fe205451ab3aaf24621c31ce51c344b72fc8a1e9e8003dc03833747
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
       postgresql-17 python3 python3-psycopg-c python3-jinja2 chromium-headless-shell fonts-liberation

LABEL org.opencontainers.image.source="https://github.com/AI-paca/DB_HW3"
ENV PATH="/usr/lib/postgresql/17/bin:${PATH}" LANG=C.UTF-8 PYTHONUNBUFFERED=1 PSYCOPG_IMPL=c \
    PYTHONDONTWRITEBYTECODE=1 BROWSER_BIN=/usr/bin/chromium-headless-shell
WORKDIR /app
# initdb требует обычного пользователя. UID совпадает с владельцем каталога результатов.
ENTRYPOINT ["sh", "-ec", "useradd -m -u \"$BENCH_UID\" bench && exec runuser -u bench -- \"$@\"", "--"]
CMD ["sh", "run.sh", "--inside"]
