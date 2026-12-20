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
        cmp /out/summary.csv _site/summary.csv
        cmp /out/report.pdf _site/report.pdf
        sha256sum /out/summary.csv
        exit 0
        ;;
    --docker) shift ;;
    *) exec python3 benchmark.py --pdf --out build/local "$@" ;;
esac

mkdir -p build _site
export BENCH_UID="$(id -u)"
image="ghcr.io/ai-paca/db_hw3:$(sha256sum Dockerfile | cut -c1-16)"
BENCH_IMAGE=db-hw3:local

build_image() {
    docker build --provenance=false --build-arg "DEBIAN_MIRROR=${DEBIAN_MIRROR:-deb.debian.org}" -t "$BENCH_IMAGE" .
}

if [ "${1:-}" = --build ]; then
    shift
    build_image
elif log=$(docker pull "$image" 2>&1); then
    BENCH_IMAGE=$image
elif [ "${PUBLISH_MISSING_IMAGE:-}" = 1 ]; then
    echo "$log" >&2
    build_image
    if echo "$log" | grep -Eqi 'manifest unknown|not found|name unknown'; then
        docker tag "$BENCH_IMAGE" "$image"
        if docker push "$image"; then BENCH_IMAGE=$image; fi
    fi
    if [ "$BENCH_IMAGE" != "$image" ]; then
        echo "::warning::Образ в GHCR недоступен. Для замеров используется сборка из этого запуска."
    fi
else
    echo "$log" >&2
    echo "Для сборки на ПК используйте sh run.sh --docker --build" >&2
    exit 1
fi

if [ "$BENCH_IMAGE" = "$image" ]; then
    BENCH_IMAGE=$(docker image inspect --format '{{range .RepoDigests}}{{println .}}{{end}}' "$image" |
        grep -F "${image%:*}@" | head -1)
    test -n "$BENCH_IMAGE"
    BENCH_IMAGE_ID=${BENCH_IMAGE##*@}
else
    BENCH_IMAGE_ID=$(docker image inspect --format '{{.Id}}' "$BENCH_IMAGE")
fi
export BENCH_IMAGE BENCH_IMAGE_ID
echo "$BENCH_IMAGE  $BENCH_IMAGE_ID"
exec docker compose run --rm --pull never bench sh run.sh --inside "$@"
