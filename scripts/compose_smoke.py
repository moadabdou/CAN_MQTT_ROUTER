"""Verify the deployed non-root gateway, not a second test executable."""
import json
import os
import socket
import struct
import threading
import time

import paho.mqtt.client as mqtt

ready = threading.Event()
online = threading.Event()
received = threading.Event()
messages = []
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)


def connected(c, userdata, flags, reason, properties):
    if reason == 0:
        c.subscribe([("can/123/data", 2), ("can/gateway/status", 2)])


def subscribed(c, userdata, mid, reasons, properties):
    if all(r.value < 128 for r in reasons):
        ready.set()


def message(c, userdata, msg):
    if msg.topic == "can/gateway/status" and msg.payload == b"online":
        online.set()
    if msg.topic == "can/123/data":
        messages.append((json.loads(msg.payload), msg.qos, msg.retain))
        received.set()


client.on_connect = connected
client.on_subscribe = subscribed
client.on_message = message
client.connect(os.environ.get("MQTT_HOST", "broker"), int(os.environ.get("MQTT_PORT", "1883")), 5)
client.loop_start()
try:
    assert ready.wait(10), "SUBACK timeout"
    assert online.wait(10), "gateway online timeout"
    with socket.socket(socket.AF_CAN, socket.SOCK_RAW, socket.CAN_RAW) as can:
        can.bind((os.environ.get("CAN_INTERFACE", "vcan0"),))
        can.send(struct.pack("=IB3x8s", 0x123, 2, b"\x00\x50"))
    assert received.wait(5), "no deployed CAN -> MQTT delivery"
    assert messages[0] == ({"id": "123", "extended": False, "dlc": 2, "data": "0050"}, 1, False)
    print(json.dumps({"result": "PASS", "deployed_can_to_mqtt": messages[0]}, sort_keys=True))
finally:
    client.disconnect()
    client.loop_stop()
