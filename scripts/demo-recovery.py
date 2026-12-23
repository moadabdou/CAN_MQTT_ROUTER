"""Show the effect of stopping Mosquitto on a private eight-slot CAN gateway."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT = 'replay' + uuid.uuid4().hex[:12]
COMPOSE = ['docker', 'compose', '-p', PROJECT, '-f', 'compose.yaml',
           '-f', 'docs/paper/images.yaml', '--profile', 'demo']
ENV = dict(os.environ, BUFFER_CAPACITY='8', OVERFLOW_POLICY='drop-newest')


def compose(*args):
    result = subprocess.run(COMPOSE + list(args), cwd=ROOT, env=ENV,
                            capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise RuntimeError(result.stderr or result.stdout)
    return result.stdout.strip()


def status(online, received):
    deadline = time.monotonic() + 25
    while time.monotonic() < deadline:
        for line in reversed(compose('logs', '--no-log-prefix', 'gateway').splitlines()):
            if not line.startswith('{'):
                continue
            m = json.loads(line)
            if m.get('type') != 'metrics':
                continue
            if (m['online'] == online and m['received'] == received
                    and (not online or not m['pending'])):
                if not m['invariant'] or m['kernel_dropped']:
                    raise RuntimeError(m)
                return m
            break
        time.sleep(.25)
    raise TimeoutError(f'Expected online={online}, received={received}')


def show(text, color=37):
    print(f'\033[{color}m{text}\033[0m' if sys.stdout.isatty() else text, flush=True)


def report(m):
    fields = ('received', 'completed', 'queue', 'dropped')
    show('  '.join(f'{key}={m[key]}' for key in fields), 36 if m['online'] else 33)


def main():
    try:
        compose('up', '-d', '--no-build', '--wait', 'can-bus', 'broker', 'gateway')
        status(True, 0)
        show('vcan0  ->  Mosquitto     BUFFER_CAPACITY=8', 36)
        # Subscribe before replay. Wait for the retained status as a readiness check.
        reader = subprocess.Popen(COMPOSE + [
            'exec', '-T', 'broker', 'mosquitto_sub', '-h', 'localhost',
            '-t', 'can/gateway/status', '-t', 'can/100/data', '-q', '2',
            '-C', '2', '-W', '15', '-v'], cwd=ROOT, env=ENV, text=True,
            stdout=subprocess.PIPE)
        try:
            if reader.stdout.readline().strip() != 'can/gateway/status online':
                raise RuntimeError('No retained online status')
            show('\n> simulator replay --trace simulator/traces/demo.jsonl', 32)
            show(compose('run', '--rm', '--no-deps', 'simulator', 'replay',
                         '--trace', 'simulator/traces/demo.jsonl'))
            topic, payload = reader.stdout.readline().strip().split(' ', 1)
            if reader.wait(timeout=16) or topic != 'can/100/data' or json.loads(payload)['data'] != '1388':
                raise RuntimeError('Unexpected MQTT response')
            show(topic + '  ' + payload)
        finally:
            if reader.poll() is None:
                reader.terminate()
                reader.wait(timeout=5)
        report(status(True, 5))
        show('\n> docker compose stop broker', 32)
        compose('stop', 'broker')
        status(False, 5)
        show('> simulator load --count 12 --rate 10', 32)
        show(compose('run', '--rm', '--no-deps', 'simulator', 'load',
                     '--count', '12', '--rate', '10'))
        offline = status(False, 17)
        report(offline)
        show('\n> docker compose start broker', 32)
        compose('start', 'broker')
        online = status(True, 17)
        report(online)
        if (offline['queue'], online['completed'], online['dropped']) != (8, 13, 4):
            raise RuntimeError('Unexpected recovery counters')
    finally:
        compose('down', '-v')


if __name__ == '__main__':
    main()
