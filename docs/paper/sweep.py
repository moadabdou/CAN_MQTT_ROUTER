"""Run from the repository root after building the three Compose targets.
Usage: python3 docs/paper/sweep.py > sweep.jsonl
"""
import json
import os
import random
import subprocess
import sys
import time

INJECT = """
import socket, struct, sys, time
rate = int(sys.argv[1])
with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as bus:
    bus.bind(('vcan0',))
    start = time.monotonic()
    for i in range(4 * rate):
        bus.send(struct.pack('=IB3x8s', (16, 256, 1792)[i%3], 4, i.to_bytes(4, 'big')))
        delay = start + (i+1)/rate - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    print(time.monotonic() - start)
"""


def compose(*args):
    return subprocess.check_output(
        ['docker', 'compose', '-p', f'paper{os.getpid()}', '--profile', 'demo', *args],
        text=True)


def measure(rate):
    compose('up', '-d', '--wait', '--no-build', '--force-recreate', '--no-deps', 'gateway')
    for _ in range(60):
        logs = compose('logs', '--no-log-prefix', 'gateway')
        if '"online":true' in logs:
            break
        time.sleep(.2)
    else:
        raise TimeoutError('gateway offline')
    seconds = float(compose('run', '--rm', '--no-deps', '-T', '--entrypoint',
                            'python', 'simulator', '-c', INJECT, str(rate)))
    time.sleep(1)
    compose('stop', 'gateway')
    logs = compose('logs', '--no-log-prefix', 'gateway')
    summary, = [json.loads(line) for line in logs.splitlines() if '"type":"summary"' in line]
    if not summary['invariant'] or summary['pending']:
        raise ValueError(summary)
    print(json.dumps(dict(rate=rate, seconds=seconds, **summary)), flush=True)


if __name__ == '__main__':
    rates = [100000, 140000, 200000] * 3 if '--high' in sys.argv else [1000, 5000, 10000, 20000, 40000, 80000] * 3
    random.Random(6).shuffle(rates)
    try:
        compose('up', '-d', '--wait', '--no-build', 'can-bus', 'broker')
        for rate in rates:
            print(rate, file=sys.stderr)
            measure(rate)
    finally:
        compose('down', '-v')
