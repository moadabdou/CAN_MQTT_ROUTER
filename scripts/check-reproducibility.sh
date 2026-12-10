#!/usr/bin/env bash
set -euo pipefail
image="$1"
docker run --rm --entrypoint sh "$image" -c '
set -eu
for variant in 1 2; do
 cmake -S /src -B "/tmp/repro$variant" -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF >/dev/null
 cmake --build "/tmp/repro$variant" --parallel 2 >/dev/null
done
cmp /tmp/repro1/gateway/can-mqtt-gateway /tmp/repro2/gateway/can-mqtt-gateway
sha256sum /tmp/repro1/gateway/can-mqtt-gateway /tmp/repro2/gateway/can-mqtt-gateway
dpkg-query -W
'
