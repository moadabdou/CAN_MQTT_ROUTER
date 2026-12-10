#!/usr/bin/env bash
set -euo pipefail
project="cmqmon${BASHPID}"
output="$PWD/.artifacts/$project"
mkdir -p "$output"
export GRAFANA_PORT=0 PROMETHEUS_PORT=0
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$PWD/.scratch/browsers}"
compose=(docker compose -p "$project" -f compose.yaml -f compose.monitoring.yaml --profile monitoring --profile demo)
cleanup() {
    "${compose[@]}" logs --no-color > "$output/compose.log" 2>&1 || true
    docker rm -f "$project-traffic" >/dev/null 2>&1 || true
    "${compose[@]}" down -v --remove-orphans
}
trap cleanup EXIT
"${compose[@]}" build gateway can-bus simulator
"${compose[@]}" run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
"${compose[@]}" up -d --wait broker can-bus gateway prometheus grafana
"${compose[@]}" run --rm --name "$project-traffic" simulator load --count 180000 --rate 1000 > "$output/traffic.log" 2>&1 &
traffic_pid=$!
grafana="http://$("${compose[@]}" port grafana 3000)"
prometheus="http://$("${compose[@]}" port prometheus 9090)"
.venv/bin/python scripts/verify-monitoring.py --project "$project" --grafana "$grafana" --prometheus "$prometheus" --output "$output"
# Stop only this test's traffic container; keep the report and screenshots.
docker rm -f "$project-traffic" >/dev/null
wait "$traffic_pid" || true
