import json

from conftest import wait_for


def test_priority_overflow_admits_critical_preserving_survivors(system):
    s = system
    s.start_gateway(BUFFER_CAPACITY=3, OVERFLOW_POLICY="priority")
    wait_for(lambda: s.metrics())
    for identifier, value in [(0x700,1),(0x700,2),(0x100,3),(0x010,4),(0x700,5)]:
        s.send(identifier,bytes([value]))
    wait_for(lambda: any(m["received"] == 5 for m in s.metrics()))
    snapshot=s.metrics()[-1]
    assert snapshot["fifo_dropped"] == 2 and snapshot["priority_evicted"] == 1
    assert snapshot["queue"] == 3 and snapshot["invariant"]
    s.start_broker(); s.subscribe()
    wait_for(lambda: len(s.data()) == 3, timeout=15)
    assert {json.loads(m[1])["data"] for m in s.data()} == {"02","03","04"}
    result,_=s.stop_gateway()
    assert result["completed"] == 3 and result["dropped"] == 2
