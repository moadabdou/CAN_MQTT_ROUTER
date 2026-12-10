import json
import struct

import pytest

from simulator.simulator import frame, normal_events, parse_trace


def test_frame_boundaries():
    assert struct.unpack("=IB3x8s", frame(0x7FF, b""))[:2] == (0x7FF, 0)
    assert struct.unpack("=IB3x8s", frame(0x1FFFFFFF, bytes(range(8)), True))[:2] == (0x9FFFFFFF, 8)
    for identifier, data, extended in [(0x800, b"", False), (-1, b"", False),
                                        (0x20000000, b"", True), (1, bytes(9), False)]:
        with pytest.raises(ValueError):
            frame(identifier, data, extended)


@pytest.mark.parametrize("row", [dict(at_ms=-1, id="100", data=""),
    dict(at_ms=float("nan"), id="100", data=""), dict(at_ms=0, id="800", data=""),
    dict(at_ms=0, id="100", data="XX"), dict(at_ms=0, id="100", data="", extended="yes")])
def test_bad_trace(tmp_path, row):
    path = tmp_path / "trace.jsonl"
    path.write_text(json.dumps(row))
    with pytest.raises(ValueError, match="trace line 1"):
        parse_trace(path)


def test_trace_and_normal_rates():
    events = parse_trace("simulator/traces/demo.jsonl")
    assert len(events) == 5 and events[-1][0] == .08
    events = list(normal_events(.99))
    counts = {}
    for _, packet in events:
        identifier, _, _ = struct.unpack("=IB3x8s", packet)
        counts[identifier] = counts.get(identifier, 0) + 1
    assert counts == {0x100: 50, 0x200: 10, 0x300: 1}
