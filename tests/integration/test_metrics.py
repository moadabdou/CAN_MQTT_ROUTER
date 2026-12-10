import socket
import time
import urllib.error
import urllib.request

import pytest

from conftest import wait_for
from test_gateway import boot


def scrape(s, path="/metrics", method="GET"):
    req = urllib.request.Request(f"http://127.0.0.1:{s.metrics_port}{path}", method=method)
    with urllib.request.urlopen(req, timeout=2) as response:
        assert response.headers["Content-Type"].startswith("text/plain; version=0.0.4")
        return response.read().decode()


def samples(text):
    return {line.rsplit(" ", 1)[0]: float(line.rsplit(" ", 1)[1])
            for line in text.splitlines() if line and not line.startswith("#")}


def test_prometheus_counters_histograms_and_accounting(system):
    s = system
    boot(s)
    for identifier in [0x010, 0x100, 0x700]:
        s.send(identifier, b"\x01")
    wait_for(lambda: samples(scrape(s))["can_mqtt_completed_total"] == 3)
    metrics = samples(scrape(s))
    assert metrics["can_mqtt_received_total"] == 3
    assert metrics["can_mqtt_dropped_total"] == 0
    assert metrics["can_mqtt_accounting_ok"] == 1
    assert metrics["can_mqtt_pending"] == 0
    assert metrics["can_mqtt_loss_ratio"] == 0
    assert metrics["can_mqtt_received_rate_per_second"] > 0
    assert metrics["can_mqtt_queue_capacity"] == 1024
    for qos in range(3):
        prefix = 'can_mqtt_publication_latency_seconds'
        assert metrics[f'{prefix}_count{{qos="{qos}"}}'] == 1
        assert metrics[f'{prefix}_sum{{qos="{qos}"}}'] > 0
        buckets = [metrics[f'{prefix}_bucket{{qos="{qos}",le="{b}"}}']
                   for b in ['0.001', '0.005', '0.01', '0.025', '0.05', '0.1', '0.25', '0.5', '1', '5', '10', '30', '+Inf']]
        assert buckets == sorted(buckets) and buckets[-1] == 1
    s.stop_gateway()


def test_metrics_bad_paths_and_slow_clients_do_not_block_gateway(system):
    s = system
    boot(s)
    for path, method, code in [("/", "GET", 404), ("/metrics", "POST", 405)]:
        with pytest.raises(urllib.error.HTTPError) as failure:
            scrape(s, path, method)
        assert failure.value.code == code
    slow = socket.create_connection(("127.0.0.1", s.metrics_port))
    try:
        slow.sendall(b"GET /met")
        for i in range(100):
            s.send(0x700, i.to_bytes(2, "big"))
        wait_for(lambda: len(s.data()) == 100)
        start = time.monotonic()
        result, _ = s.stop_gateway()
        assert time.monotonic() - start < 2
        assert result["completed"] == 100
    finally:
        slow.close()
