#!/usr/bin/env bash

set -euo pipefail

SCRIPT_PATH="$(readlink -f -- "${BASH_SOURCE[0]}")"
SCRIPT_DIR="$(dirname -- "$SCRIPT_PATH")"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd -P)"
cd -- "$REPO_ROOT"

usage() {
    echo "Usage: $(basename "$SCRIPT_PATH") <config|test|build|all>" >&2
}

if [[ $# -lt 1 ]]; then
    usage
    exit 2
fi

case "$1" in
    config)
        echo "Validating configurations..."
        docker compose --env-file .env.example config -q
        docker compose --env-file .env.example run -T --rm --no-deps --entrypoint promtool prometheus check config /etc/prometheus/prometheus.yaml
        docker compose --env-file .env.example run -T --rm --no-deps --entrypoint amtool alertmanager check-config /etc/alertmanager/alertmanager.yaml
        echo "All configs valid"
        ;;
    test)
        echo "Running tests..."
        [[ -d .venv ]] || python3 -m venv .venv
        .venv/bin/python -m pip install -r requirements-dev.txt
        .venv/bin/python -m pytest
        echo "All tests completed successfully"
        ;;
    build)
        echo "Building..."
        docker compose --profile load --env-file .env.example build
        echo "Building ended successfully"
        ;;
    all)
        echo "Running all stages..."
        "$SCRIPT_PATH" config
        "$SCRIPT_PATH" test
        "$SCRIPT_PATH" build
        echo "All stages ran successfully"
        ;;
    -h|--help)
        usage
        ;;
    *)
        usage
        exit 2
esac
