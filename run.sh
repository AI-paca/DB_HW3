#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "${1:-}" = "--docker" ]; then
    shift
    mkdir -p build
    export BENCH_UID="$(id -u)"
    exec docker compose run --rm --build bench "$@"
fi
exec python3 benchmark.py --pdf "$@"
