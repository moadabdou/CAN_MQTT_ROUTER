#!/usr/bin/env bash
# Validate this checkout in an actual Ubuntu VM reachable through SSH.
set -euo pipefail
if [[ $# != 3 ]]; then echo 'Usage: validate-ubuntu-guest.sh SSH_PORT IDENTITY_FILE KNOWN_HOSTS_FILE' >&2; exit 2; fi
repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
port="$1"; identity="$2"; known_hosts="$3"
ssh_args=(-i "$identity" -p "$port" -o "UserKnownHostsFile=$known_hosts" -o BatchMode=yes -o ConnectTimeout=5)
output="$repo_dir/.artifacts/native-ubuntu-vm"
mkdir -p "$output"
revision="$(git -C "$repo_dir" rev-parse "${VM_SOURCE_REVISION:-HEAD}")"
git -C "$repo_dir" archive --format=tar.gz --output="$output/source.tar.gz" "$revision"
scp -i "$identity" -P "$port" -o "UserKnownHostsFile=$known_hosts" "$output/source.tar.gz" ubuntu@127.0.0.1:/tmp/can-mqtt-source.tar.gz
ssh "${ssh_args[@]}" ubuntu@127.0.0.1 "set -e; mkdir -p can-mqtt-$revision; tar -xzf /tmp/can-mqtt-source.tar.gz -C can-mqtt-$revision"
ssh "${ssh_args[@]}" ubuntu@127.0.0.1 "cd can-mqtt-$revision && bash -s" <<'GUEST' > "$output/validation.log" 2>&1
set -euo pipefail
uname -a
cat /etc/os-release
sudo scripts/preflight.sh
python3 -m venv .venv
.venv/bin/pip install --require-hashes -r tests/requirements.txt
scripts/install-can-tools.sh
for variant in release address thread; do
    san="$variant"
    if [[ $variant == release ]]; then san=''; fi
    if [[ $variant == thread ]]; then sudo sysctl -w vm.mmap_rnd_bits=28; fi
    cmake -S . -B "build-$variant" -DCMAKE_BUILD_TYPE=RelWithDebInfo -DSANITIZER="$san"
    cmake --build "build-$variant" --parallel 2
    ctest --test-dir "build-$variant" --output-on-failure --output-junit ctest.xml
    sudo scripts/with-vcan.sh "build-$variant/gateway/test_can_io"
    sudo env GATEWAY_BINARY="$PWD/build-$variant/gateway/can-mqtt-gateway" scripts/with-vcan.sh .venv/bin/pytest -q tests --junitxml=".artifacts/vm-$variant.xml"
done
GUEST
scp -rp -i "$identity" -P "$port" -o "UserKnownHostsFile=$known_hosts" "ubuntu@127.0.0.1:can-mqtt-$revision/.artifacts" "$output/guest-artifacts"
printf '%s\n' "$revision" > "$output/revision.txt"
printf 'PASS: Ubuntu guest %s; log %s\n' "$revision" "$output/validation.log"
