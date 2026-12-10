#!/usr/bin/env bash
set -euo pipefail
# Isolated project name; never stops an operator's default deployment.
project="cmqtest${BASHPID}"
mkdir -p .artifacts
compose=(docker compose -p "$project" -f compose.yaml -f compose.test.yaml)
cleanup() {
    "${compose[@]}" logs --no-color > ".artifacts/${project}-compose.log" 2>&1 || true
    "${compose[@]}" down -v --remove-orphans
}
trap cleanup EXIT
"${compose[@]}" build
"${compose[@]}" up -d --wait broker can-bus gateway
"${compose[@]}" run --rm tests
