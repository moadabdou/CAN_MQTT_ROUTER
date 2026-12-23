"""Check the archived run summaries and reproduce the figures in Tables 2–4."""
import json
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent


def verify(row):
    assert row['invariant'] and row['pending'] == 0
    assert row['received'] == row['completed'] + row['dropped']
    assert sum(row['qos_completed']) == row['completed']
    assert row['dropped'] == row['fifo_dropped'] + row['abandoned']
    assert row['max_inflight'] <= 32


profiles = json.loads((ROOT / 'profiles.json').read_text())
assert {(p['cpu'], p['memory_mib']) for p in profiles} == {
    (cpu, ram) for cpu in (1, .5, .25) for ram in (32, 64, 128)}
assert len(profiles) == 9
print('CPU  MiB  max_queue  QoS 0/1/2 mean ms')
for row in profiles:
    verify(row)
    assert row['injected'] == row['received'] == row['completed'] == 10000
    print(row['cpu'], row['memory_mib'], row['queue_high_water'],
          *(f'{x:.3f}' for x in row['latency_mean_ms']))

runs = [json.loads(line) for name in ('sweep.jsonl', 'high.jsonl')
        for line in (ROOT / name).read_text().splitlines()]
assert len(runs) == 27
print('offered  completed/s  loss range (%)  max_queue  QoS 2 (ms)')
for rate in (1000, 5000, 10000, 20000, 40000, 80000, 100000, 140000, 200000):
    group = [r for r in runs if r['rate'] == rate]
    assert len(group) == 3
    for row in group:
        verify(row)
        assert row['received'] == 4 * rate and row['kernel_dropped'] == 0
        assert row['dropped'] == row['fifo_dropped']
    useful = median(r['completed'] / r['seconds'] for r in group)
    loss = [100 * r['dropped'] / r['received'] for r in group]
    peak = max(r['queue_high_water'] for r in group)
    latency = median(r['latency_mean_ms'][2] for r in group)
    print(rate, round(useful), f'{min(loss):.2f}–{max(loss):.2f}', peak, f'{latency:.3f}')

print('case  received  completed  FIFO  abandoned')
for case, row in json.loads((ROOT / 'faults.json').read_text()).items():
    verify(row)
    print(case, row['received'], row['completed'], row['fifo_dropped'], row['abandoned'])

print('200k/s: completed residence time divided by injection duration (frames)')
for row in runs:
    if row['rate'] == 200000:
        area_ms = sum(n * t for n, t in zip(row['qos_completed'], row['latency_mean_ms']))
        print(round(area_ms / 1000 / row['seconds'], 2))

boundary = [json.loads(line) for line in (ROOT / 'boundary.jsonl').read_text().splitlines()]
levels = [80000, 85000, 90000, 95000, 100000]
assert len(boundary) == 3 * len(levels)
for start in range(0, len(boundary), len(levels)):
    assert sorted(r['rate'] for r in boundary[start:start + len(levels)]) == levels
for row in boundary:
    verify(row)
    assert row['received'] == 4 * row['rate'] and row['kernel_dropped'] == 0
    assert row['dropped'] == row['fifo_dropped']
    assert 0 <= row['queue_high_water'] <= 1024

print('Figure 3b: offered  loss by round (%)  dropped frames by round')
for rate in levels:
    rows = [r for r in boundary if r['rate'] == rate]
    losses = [100 * r['dropped'] / r['received'] for r in rows]
    print(rate, *(f'{x:.4f}' for x in losses), [r['dropped'] for r in rows])

print('All trials at shared rates: rate  loss-free runs  total runs  loss range (%)')
for rate in (80000, 100000):
    rows = [r for r in runs + boundary if r['rate'] == rate]
    losses = [100 * r['dropped'] / r['received'] for r in rows]
    print(rate, losses.count(0), len(rows), f'{min(losses):.2f}–{max(losses):.2f}')
