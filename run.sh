#!/bin/sh
set -eu
cd "$(dirname "$0")"

case "${1:-}" in
    --inside)
        shift
        python3 -m unittest
        if ! python3 benchmark.py --pdf --out /out "$@"; then
            echo "::warning::Прогон не завершён. На сайте только сохранённые данные." >&2
            python3 report.py --pages
            if [ -n "${BENCH_RUN_URL:-}" ]; then exit 0; fi
            exit 1
        fi
        diff -r reproduction/rows /out/rows
        python3 report.py --pages --repeat /out
        cmp /out/summary.csv _site/docker/summary.csv
        cmp /out/report.pdf _site/docker/report.pdf
        sha256sum /out/summary.csv
        exit 0
        ;;
    --docker) shift ;;
    *) exec python3 benchmark.py --pdf --out build/local "$@" ;;
esac

mkdir -p build _site
export BENCH_UID="$(id -u)"
image="ghcr.io/ai-paca/db_hw3:$(sha256sum Dockerfile | cut -c1-16)"
if [ "${1:-}" = --build ]; then
    shift
    BENCH_IMAGE=db-hw3:local
    docker build --build-arg "DEBIAN_MIRROR=${DEBIAN_MIRROR:-deb.debian.org}" -t "$BENCH_IMAGE" .
    BENCH_IMAGE_ID=$(docker image inspect --format '{{.Id}}' "$BENCH_IMAGE")
else
    if ! log=$(docker pull "$image" 2>&1); then
        if [ "${PUBLISH_MISSING_IMAGE:-}" != 1 ] || ! echo "$log" | grep -Eqi 'manifest unknown|not found|name unknown'; then
            echo "$log" >&2
            echo "Для сборки на ПК используйте sh run.sh --docker --build" >&2
            exit 1
        fi
        docker build -t "$image" .
        docker push "$image"
        docker pull "$image"
    fi
    # Запускаем полученный манифест, даже если за это время тег изменился.
    BENCH_IMAGE=$(docker image inspect --format '{{index .RepoDigests 0}}' "$image")
    BENCH_IMAGE_ID=${BENCH_IMAGE##*@}
fi

export BENCH_IMAGE BENCH_IMAGE_ID
echo "$BENCH_IMAGE  $BENCH_IMAGE_ID"
exec docker compose run --rm --pull never bench sh run.sh --inside "$@"
