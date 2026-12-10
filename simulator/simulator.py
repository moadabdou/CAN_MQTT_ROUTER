#!/usr/bin/env python3
"""Generate classical CAN traffic. No MQTT or DBC assumptions in the gateway."""
import argparse
import json
import math
import os
from pathlib import Path
import can
import cantools
import struct
import time


def frame(identifier, data, extended=False):
    if not isinstance(identifier, int) or isinstance(identifier, bool):
        raise ValueError("id must be an integer")
    if not 0 <= identifier <= (0x1FFFFFFF if extended else 0x7FF) or len(data) > 8:
        raise ValueError("invalid classical CAN id/data length")
    return struct.pack("=IB3x8s", identifier | (0x80000000 if extended else 0), len(data), data)


def parse_trace(path):
    result = []
    previous = 0.0
    for line_no, line in enumerate(Path(path).read_text().splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            at = float(row["at_ms"])
            extended = row.get("extended", False)
            if not isinstance(extended, bool) or not math.isfinite(at) or at < previous:
                raise ValueError("timestamps must be finite, nonnegative and ordered")
            packet = frame(int(row["id"], 16), bytes.fromhex(row["data"]), extended)
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f"trace line {line_no}: {exc}") from exc
        result.append((at / 1000, packet))
        previous = at
    if not result:
        raise ValueError("empty trace")
    return result


def paced_send(bus, events):
    start = time.monotonic()
    count = 0
    for at, packet in events:
        remaining = start + at - time.monotonic()
        if remaining > 0:
            time.sleep(remaining)
        identifier, length, data = struct.unpack("=IB3x8s", packet)
        bus.send(can.Message(arbitration_id=identifier & 0x1FFFFFFF,
                             is_extended_id=bool(identifier & 0x80000000),
                             data=data[:length]), timeout=1)
        count += 1
    return count


def normal_events(duration, database=None):
    # Raw demonstration values: speed centi-km/h, temperature centi-degrees C,
    # battery millivolts. These are simulator conventions, not gateway decoding.
    due = [0.0, 0.0, 0.0]
    periods = [.02, .1, 1.0]
    ids = [0x100, 0x200, 0x300]
    while min(due) < duration:
        i = min(range(3), key=due.__getitem__)
        at = due[i]
        value = [int(5000 + 1000 * math.sin(at)), int(2500 + 100 * math.sin(at)), 12500][i]
        data = value.to_bytes(2, "big")
        if database is not None:
            name, signal_name, scale = [("VehicleSpeed", "Speed", .01),
                                       ("Temperature", "Temperature", .01),
                                       ("Battery", "Voltage", .001)][i]
            data = database.encode_message(name, {signal_name: value * scale})
        yield at, frame(ids[i], data)
        due[i] += periods[i]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["normal", "load", "replay", "emergency"])
    parser.add_argument("--interface", default=os.environ.get("CAN_INTERFACE", "vcan0"))
    parser.add_argument("--duration", type=float, default=10)
    parser.add_argument("--rate", type=float, default=1000)
    parser.add_argument("--count", type=int, default=10000)
    parser.add_argument("--trace", type=Path)
    parser.add_argument("--dbc", type=Path, help="DBC encoding for normal/emergency modes")
    args = parser.parse_args(argv)
    if not math.isfinite(args.duration) or args.duration <= 0:
        parser.error("duration must be finite and positive")
    if not math.isfinite(args.rate) or args.rate <= 0 or not 0 <= args.count <= 0xFFFFFFFF:
        parser.error("rate must be finite/positive and count must fit uint32")
    try:
        if args.dbc and args.mode not in ("normal", "emergency"):
            parser.error("--dbc applies to normal or emergency mode")
        database = cantools.database.load_file(args.dbc) if args.dbc else None
        if args.mode == "replay":
            if not args.trace:
                parser.error("replay requires --trace")
            events = parse_trace(args.trace)
        elif args.mode == "load":
            events = ((i / args.rate, frame((0x010, 0x100, 0x700)[i % 3], i.to_bytes(4, "big")))
                      for i in range(args.count))
        elif args.mode == "emergency":
            events = [(0, frame(0x010, database.encode_message("Emergency", {"Alarm": 1}) if database else b"\x01"))]
        else:
            events = normal_events(args.duration, database)
        with can.Bus(interface="socketcan", channel=args.interface) as bus:
            count = paced_send(bus, events)
    except (OSError, ValueError, can.CanError, cantools.database.errors.Error) as exc:
        parser.exit(1, f"simulator: {exc}\n")
    print(json.dumps({"sent": count, "mode": args.mode}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
