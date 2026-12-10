"""Decode generic gateway MQTT payloads with a versioned DBC at the consumer."""
import argparse
import json
from pathlib import Path
import queue
import sys
import threading
import time
import uuid

import cantools
import paho.mqtt.client as mqtt


def decode_payload(database, topic, payload):
    row = json.loads(payload)
    identifier = int(row['id'], 16)
    data = bytes.fromhex(row['data'])
    extended = row['extended']
    dlc = row['dlc']
    if (not isinstance(extended, bool) or not isinstance(dlc, int) or isinstance(dlc, bool)
            or not 0 <= dlc <= 8 or len(data) != dlc
            or not 0 <= identifier <= (0x1FFFFFFF if extended else 0x7FF)):
        raise ValueError('invalid classical CAN payload')
    expected = f'{identifier:08X}' if extended else f'{identifier:03X}'
    if topic != f'can/{expected}/data':
        raise ValueError('topic/id mismatch')
    try:
        message = database.get_message_by_frame_id(identifier)
    except KeyError:
        return None
    if extended != message.is_extended_frame or dlc != message.length:
        raise ValueError('DBC frame format/length mismatch')
    signals = database.decode_message(identifier, data, decode_choices=False)
    return dict(id=expected, name=message.name, extended=extended, signals=signals,
                units={s.name:s.unit or '' for s in message.signals}, raw_data=row['data'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=1883)
    parser.add_argument('--dbc', type=Path, default=Path(__file__).parent/'dbc/vehicle.dbc')
    parser.add_argument('--count', type=int, default=3)
    parser.add_argument('--timeout', type=float, default=10)
    args = parser.parse_args(argv)
    if args.count < 1 or not 1 <= args.port <= 65535 or not 0 < args.timeout <= 3600:
        parser.error('count/port/timeout outside valid bounds')
    database = cantools.database.load_file(args.dbc)
    ready = threading.Event()
    inbox = queue.Queue(maxsize=1024)
    counters = dict(decoded=0, unknown=0, invalid=0, dropped=0)
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='dbc-'+uuid.uuid4().hex)
    def connected(c, userdata, flags, reason, properties):
        if reason == 0: c.subscribe('can/+/data', qos=2)
    def subscribed(c, userdata, mid, reasons, properties):
        if all(r.value < 128 for r in reasons): ready.set()
    def received(c, userdata, message):
        try: inbox.put_nowait((message.topic,message.payload,message.qos))
        except queue.Full: counters['dropped'] += 1
    client.on_connect=connected; client.on_subscribe=subscribed; client.on_message=received
    client.connect(args.host,args.port,10)
    client.loop_start()
    deadline=time.monotonic()+args.timeout
    try:
        if not ready.wait(args.timeout): raise TimeoutError('MQTT SUBACK timeout')
        print(json.dumps({'event':'subscribed'}),file=sys.stderr,flush=True)
        while counters['decoded'] < args.count and time.monotonic() < deadline:
            try: topic,payload,qos=inbox.get(timeout=.1)
            except queue.Empty: continue
            try: decoded=decode_payload(database,topic,payload)
            except (ValueError,TypeError,KeyError,cantools.database.errors.Error):
                counters['invalid'] += 1; continue
            if decoded is None: counters['unknown'] += 1; continue
            decoded['qos']=qos
            print(json.dumps(decoded),flush=True)
            counters['decoded'] += 1
    finally:
        client.disconnect(); client.loop_stop()
        print(json.dumps(counters),file=sys.stderr)
    return 0 if counters['decoded'] == args.count else 1


if __name__ == '__main__':
    raise SystemExit(main())
