#!/usr/bin/env bash
set -euo pipefail
export TEST_PROJECT="cmqfull${BASHPID}"
export ARTIFACT_HOST_DIR="${ARTIFACT_HOST_DIR:-$PWD/.artifacts/$TEST_PROJECT}"
export TEST_UID="$(id -u)" TEST_GID="$(id -g)"
export DOCKER_GID="$(stat -c '%g' /var/run/docker.sock)"
mkdir -p "$ARTIFACT_HOST_DIR"
compose=(docker compose -p "$TEST_PROJECT" -f compose.yaml -f compose.test.yaml --profile validation)
cleanup() {
    "${compose[@]}" logs --no-color > "$ARTIFACT_HOST_DIR/compose.log" 2>&1 || true
    mapfile -t ids < <(docker ps -aq --filter "label=can-mqtt.test-project=$TEST_PROJECT")
    if ((${#ids[@]})); then docker rm -f "${ids[@]}"; fi
    "${compose[@]}" down -v --remove-orphans
}
trap cleanup EXIT
"${compose[@]}" build gateway can-bus integration
docker buildx build --load --target build -f gateway/Dockerfile -t "$TEST_PROJECT-repro" . > "$ARTIFACT_HOST_DIR/repro-build.log" 2>&1
scripts/check-reproducibility.sh "$TEST_PROJECT-repro" > "$ARTIFACT_HOST_DIR/reproducibility.txt"
"${compose[@]}" pull broker
"${compose[@]}" up -d --wait can-bus
export CAN_BUS_CONTAINER="$("${compose[@]}" ps -q can-bus)"
export GATEWAY_TEST_IMAGE="$("${compose[@]}" images -q gateway)"
# compose images lists only created services; resolve its built image if absent.
if [[ -z "$GATEWAY_TEST_IMAGE" ]]; then GATEWAY_TEST_IMAGE="$(docker image inspect "$TEST_PROJECT-gateway" --format '{{.Id}}')"; export GATEWAY_TEST_IMAGE; fi
broker_ref="$("${compose[@]}" config --format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["services"]["broker"]["image"])')"
export BROKER_TEST_IMAGE="$(docker image inspect "$broker_ref" --format '{{.Id}}')"
"${compose[@]}" run --rm integration
if [[ ${RESOURCE_PROFILES:-1} == 1 ]]; then
    "${compose[@]}" run --rm integration python scripts/benchmark-resources.py
fi
