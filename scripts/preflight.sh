#!/usr/bin/env bash
# Creates and deletes only its own temporary CAN interface. Requires NET_ADMIN.
set -euo pipefail
command -v python3 >/dev/null
command -v ip >/dev/null
if [[ ${EUID} -ne 0 ]]; then
    echo 'Run preflight as root (sudo scripts/preflight.sh).' >&2
    exit 1
fi
modprobe can
modprobe can_raw
modprobe vcan
interface="cmq${BASHPID}"
# Interface names have a 15-character limit.
interface="${interface:0:15}"
created=0
cleanup() {
    if [[ ${created} -eq 1 ]]; then ip link delete dev "$interface"; fi
}
trap cleanup EXIT
ip link add dev "$interface" type vcan
created=1
ip link set dev "$interface" up
python3 - "$interface" <<'PY'
import socket
import struct
import sys

with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as rx, \
     socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as tx:
    rx.bind((sys.argv[1],))
    tx.bind((sys.argv[1],))
    rx.settimeout(2)
    for can_id, data in ((0x123, b'\x00\x50'), (0x801ABCDE, bytes(range(8))), (0, b'')):
        frame = struct.pack('=IB3x8s', can_id, len(data), data)
        tx.send(frame)
        actual = rx.recv(16)
        if actual != frame:
            raise SystemExit(f'CAN mismatch: {actual.hex()} != {frame.hex()}')
print('PASS: real CAN_RAW standard/extended/empty frame transmission')
PY
