#!/usr/bin/env bash
set -euo pipefail
repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PATH="$repo_dir/.scratch/tools:$PATH"
modprobe vcan
interface="cmqt${BASHPID}"
interface="${interface:0:15}"
ip link add dev "$interface" type vcan
trap 'ip link delete dev "$interface"' EXIT
ip link set dev "$interface" up
export CAN_INTERFACE="$interface"
"$@"
