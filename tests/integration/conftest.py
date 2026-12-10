"""Real SocketCAN/Mosquitto fixture. No fake CAN backend or silent skips."""
import json
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import threading
import time
import uuid

import paho.mqtt.client as mqtt
import pytest

ROOT = Path(__file__).resolve().parents[2]


def wait_for(predicate, timeout=8, description="condition"):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.01)
    raise AssertionError(f"Timed out waiting for {description}")


class System:
    def __init__(self, directory):
        self.directory = directory
        self.interface = os.environ["CAN_INTERFACE"]
        self.binary = Path(os.environ.get("GATEWAY_BINARY", ROOT / "build/gateway/can-mqtt-gateway"))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.metrics_port = sock.getsockname()[1]
        self.config = directory / "mosquitto.conf"
        self.config.write_text(f"listener {self.port} 127.0.0.1\nallow_anonymous true\npersistence false\n")
        self.client_id = "gateway-" + uuid.uuid4().hex
        self.broker = None
        self.gateway = None
        self.clients = []
        self.files = []
        self.messages = []
        self.lock = threading.Lock()
        self.gateway_log = directory / "gateway.jsonl"
        self.can = socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW)
        self.can.bind((self.interface,))

    def output(self, name):
        f = (self.directory / name).open("ab", buffering=0)
        self.files.append(f)
        return f

    def start_broker(self):
        self.broker = subprocess.Popen(["mosquitto", "-c", str(self.config)],
                                       stdout=self.output("broker.log"), stderr=subprocess.STDOUT)
        def ready():
            assert self.broker.poll() is None, "Broker exited; inspect broker.log"
            try:
                with socket.create_connection(("127.0.0.1", self.port), timeout=.1):
                    return True
            except OSError:
                return False
        wait_for(ready, description="broker TCP listener")

    def stop_broker(self):
        self.broker.send_signal(signal.SIGCONT)
        self.broker.terminate()
        self.broker.wait(timeout=5)
        self.broker = None

    def subscribe(self):
        subscribed = threading.Event()
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="test-" + uuid.uuid4().hex)
        def connected(c, userdata, flags, reason, properties):
            if reason == 0:
                c.subscribe("can/#", qos=2)
        def suback(c, userdata, mid, reasons, properties):
            if all(r.value < 128 for r in reasons):
                subscribed.set()
        def received(c, userdata, message):
            with self.lock:
                self.messages.append((message.topic, message.payload.decode(), message.qos,
                                      message.retain, time.monotonic()))
        client.on_connect = connected
        client.on_subscribe = suback
        client.on_message = received
        client.connect("127.0.0.1", self.port, 5)
        client.loop_start()
        self.clients.append(client)
        assert subscribed.wait(5), "No SUBACK"
        return client

    def start_gateway(self, **settings):
        env = os.environ.copy()
        env.update(MQTT_HOST="127.0.0.1", MQTT_PORT=str(self.port),
                   MQTT_CLIENT_ID=self.client_id, MQTT_KEEPALIVE="5",
                   METRICS_PORT=str(self.metrics_port), METRICS_BIND="127.0.0.1")
        env.update({k: str(v) for k, v in settings.items()})
        self.gateway = subprocess.Popen([str(self.binary)], env=env,
                                        stdout=self.output("gateway.jsonl"),
                                        stderr=self.output("gateway.stderr"))

    def send(self, can_id, data=b"", extended=False, rtr=False, error=False):
        flags = (0x80000000 if extended else 0) | (0x40000000 if rtr else 0) | (0x20000000 if error else 0)
        self.can.send(struct.pack("=IB3x8s", can_id | flags, len(data), data))

    def data(self):
        with self.lock:
            return [m for m in self.messages if m[0].endswith("/data")]

    def status(self, value, after=0):
        with self.lock:
            return [m for m in self.messages if m[0] == "can/gateway/status"
                    and m[1] == value and m[4] >= after]

    def metrics(self, final=False):
        if not self.gateway_log.exists():
            return []
        records = []
        for line in self.gateway_log.read_text().splitlines():
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue  # a writer may be completing its last line
            if record.get("type") == ("summary" if final else "metrics"):
                records.append(record)
        return records

    def stop_gateway(self, timeout=8):
        start = time.monotonic()
        self.gateway.send_signal(signal.SIGTERM)
        assert self.gateway.wait(timeout=timeout) == 0, (self.directory / "gateway.stderr").read_text()
        result = self.metrics(final=True)[-1]
        assert result["invariant"] and result["pending"] == 0
        assert result["received"] == result["completed"] + result["dropped"]
        assert all(m["invariant"] for m in self.metrics())
        assert result["max_inflight"] <= 32
        return result, time.monotonic() - start

    def close(self):
        if self.gateway and self.gateway.poll() is None:
            self.gateway.terminate()
            try:
                self.gateway.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.gateway.kill()
                self.gateway.wait(timeout=3)
        for client in self.clients:
            client.disconnect()
            client.loop_stop()
        if self.broker:
            self.stop_broker()
        self.can.close()
        for f in self.files:
            f.close()


@pytest.fixture
def system(request):
    # Keep diagnostic logs in the ignored artifact directory, even on failure.
    directory = ROOT / ".artifacts" / (request.node.name + "-" + uuid.uuid4().hex[:8])
    directory.mkdir(parents=True)
    if os.environ.get("TEST_BACKEND") == "compose":
        from container_backend import DockerSystem
        instance = DockerSystem(directory)
    else:
        instance = System(directory)
    try:
        yield instance
    finally:
        instance.close()
