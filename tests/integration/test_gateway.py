import json
import signal
import threading
import time

import pytest

from conftest import wait_for


def boot(s, **settings):
    s.start_broker()
    s.subscribe()
    s.start_gateway(**settings)
    wait_for(lambda: s.status("online"), description="gateway online")


def test_exact_frames_and_qos(system):
    s = system
    boot(s)
    cases = [(0, b"", False, 2), (0x100, bytes(range(8)), False, 1),
             (0x7FF, b"\x00\xff", False, 0), (0x1FFFFFFF, b"\x55", True, 0)]
    for can_id, data, extended, qos in cases:
        s.send(can_id, data, extended)
    wait_for(lambda: len(s.data()) >= len(cases))
    by_topic = {m[0]: m for m in s.data()}
    for can_id, data, extended, qos in cases:
        identifier = f"{can_id:08X}" if extended else f"{can_id:03X}"
        actual = by_topic[f"can/{identifier}/data"]
        assert json.loads(actual[1]) == dict(id=identifier, extended=extended,
                                            dlc=len(data), data=data.hex().upper())
        assert actual[2] == qos and not actual[3]
    s.send(0x123, rtr=True)
    s.send(0x04, error=True)
    wait_for(lambda: any(m["ignored_rtr"] == 1 and m["ignored_error"] == 1 for m in s.metrics()))
    result, _ = s.stop_gateway()
    assert result["received"] == result["completed"] == 4
    assert result["dropped"] == 0
    wait_for(lambda: s.status("offline"))
    # A fresh subscriber must receive retained offline, but no retained data.
    before = time.monotonic()
    s.subscribe()
    wait_for(lambda: any(m[3] for m in s.status("offline", after=before)))
    assert not [m for m in s.data() if m[3]]


def test_configurable_qos(system):
    s = system
    boot(s, QOS_NORMAL=2, MAX_INFLIGHT=1)
    s.send(0x700, b"\x01")
    wait_for(lambda: len(s.data()) == 1)
    assert s.data()[0][2] == 2
    result, _ = s.stop_gateway()
    assert result["max_inflight"] == 1 and result["qos_completed"] == [0, 0, 1]


@pytest.mark.resilience
def test_initial_broker_absent_and_fifo_overflow(system):
    s = system
    s.start_gateway(BUFFER_CAPACITY=8, DRAIN_TIMEOUT_MS=1500)
    wait_for(lambda: s.metrics())
    for i in range(40):
        s.send(0x123, bytes([i]))
    wait_for(lambda: any(m["received"] == 40 for m in s.metrics()))
    latest = s.metrics()[-1]
    assert latest["queue"] == 8 and latest["fifo_dropped"] == 32
    assert latest["inflight"] == latest["local_pending"] == 0
    s.start_broker()
    s.subscribe()
    wait_for(lambda: s.status("online"), timeout=12)
    wait_for(lambda: len(s.data()) == 8)
    assert [json.loads(m[1])["data"] for m in s.data()] == [f"{i:02X}" for i in range(8)]
    result, _ = s.stop_gateway()
    assert result["completed"] == 8 and result["dropped"] == 32
    assert result["loss_percent"] == 80


@pytest.mark.resilience
def test_broker_restart(system):
    s = system
    boot(s)
    s.send(0x101, b"\x01")
    wait_for(lambda: len(s.data()) == 1)
    s.stop_broker()
    wait_for(lambda: any(not m["online"] and m["connections"] for m in s.metrics()))
    for i in range(20):
        s.send(0x101, bytes([i + 2]))
    before = time.monotonic()
    s.start_broker()
    # New subscriber is ready before the gateway's next reconnect attempt.
    s.subscribe()
    wait_for(lambda: s.status("online", after=before), timeout=15)
    wait_for(lambda: any(m["completed"] >= 21 for m in s.metrics()), timeout=10)
    result, _ = s.stop_gateway()
    assert result["connections"] >= 2 and result["dropped"] == 0


@pytest.mark.resilience
def test_will_and_restart(system):
    s = system
    boot(s)
    before = time.monotonic()
    s.gateway.kill()
    s.gateway.wait(timeout=3)
    wait_for(lambda: s.status("offline", after=before), timeout=10)
    before = time.monotonic()
    s.start_gateway()
    wait_for(lambda: s.status("online", after=before))
    s.stop_gateway()


@pytest.mark.resilience
def test_offline_shutdown_is_bounded(system):
    s = system
    s.start_gateway(DRAIN_TIMEOUT_MS=300, BUFFER_CAPACITY=8)
    wait_for(lambda: s.metrics())
    for i in range(8):
        s.send(0x010, bytes([i]))
    wait_for(lambda: any(m["received"] == 8 for m in s.metrics()))
    result, elapsed = s.stop_gateway(timeout=3)
    assert elapsed < 2 and result["abandoned"] == 8


@pytest.mark.resilience
def test_shutdown_under_load(system):
    s = system
    boot(s, DRAIN_TIMEOUT_MS=1000)
    stop = threading.Event()
    def traffic():
        while not stop.is_set():
            s.send(0x100, b"\x01\x02")
            time.sleep(.0005)
    sender = threading.Thread(target=traffic)
    sender.start()
    try:
        wait_for(lambda: len(s.data()) >= 100)
        result, elapsed = s.stop_gateway(timeout=4)
    finally:
        stop.set()
        sender.join(timeout=2)
    assert elapsed < 3 and result["received"] >= 100


@pytest.mark.performance
def test_ten_thousand_frames_at_one_khz(system):
    s = system
    boot(s)
    start = time.monotonic()
    for i in range(10000):
        s.send((0x010, 0x100, 0x700)[i % 3], i.to_bytes(4, "big"))
        delay = start + (i + 1) / 1000 - time.monotonic()
        if delay > 0:
            time.sleep(delay)
    wait_for(lambda: len(s.data()) >= 10000, timeout=10)
    result, _ = s.stop_gateway()
    assert result["received"] == result["completed"] == 10000
    assert result["dropped"] == result["kernel_dropped"] == 0
    payloads = {json.loads(m[1])["data"] for m in s.data()}
    assert len(payloads) == 10000
    assert all(n > 0 for n in result["qos_completed"])
    assert all(n < 50 for n in result["latency_mean_ms"])
    (s.directory / "benchmark.json").write_text(json.dumps(result, indent=2) + "\n")


@pytest.mark.resilience
def test_inflight_backpressure_and_recovery(system):
    s = system
    boot(s, BUFFER_CAPACITY=8)
    wait_for(lambda: any(m["online"] for m in s.metrics()))
    s.broker.send_signal(signal.SIGSTOP)
    time.sleep(.02)
    for i in range(200):
        s.send(0x123, i.to_bytes(2, "big"))
        time.sleep(.002)
    wait_for(lambda: any(m["received"] == 200 for m in s.metrics()))
    paused = s.metrics()[-1]
    assert paused["inflight"] == 32 and paused["queue"] == 8
    assert paused["local_pending"] <= 1 and paused["invariant"]
    assert paused["completed"] == 0 and paused["fifo_dropped"] == 160
    s.broker.send_signal(signal.SIGCONT)
    wait_for(lambda: len(s.data()) == 40)
    assert [json.loads(m[1])["data"] for m in s.data()] == [f"{i:04X}" for i in range(40)]
    result, _ = s.stop_gateway()
    assert result["completed"] == 40 and result["dropped"] == 160
    assert result["max_inflight"] == 32 and result["kernel_dropped"] == 0


@pytest.mark.resilience
def test_shutdown_with_unacknowledged_publications(system):
    s = system
    boot(s, DRAIN_TIMEOUT_MS=300)
    wait_for(lambda: any(m["online"] for m in s.metrics()))
    s.broker.send_signal(signal.SIGSTOP)
    time.sleep(.02)
    for i in range(20):
        s.send(0x010, bytes([i]))
        time.sleep(.002)
    wait_for(lambda: any(m["inflight"] == 20 for m in s.metrics()))
    result, elapsed = s.stop_gateway(timeout=3)
    assert elapsed < 2 and result["abandoned"] == 20 and result["completed"] == 0
    s.broker.send_signal(signal.SIGCONT)
