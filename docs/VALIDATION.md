# Validation and traceability

All checks below are planned unless accompanied by a dated evidence entry.

| Spec | Coverage | Evidence expected |
| --- | --- | --- |
| EF-01/02, T01 | Classical CAN, SFF/EFF, DLC 0–8, ignore RTR/error | Unit decoding + real vcan exact topic/payload checks |
| EF-03, T02 | Bounded FIFO, order, wraparound, drop newest | Unit boundary/saturation and concurrent producer/consumer tests |
| EF-04/05, T03 | JSON, three configurable QoS classes | Unit serialization + broker delivery and received MQTT QoS |
| EF-06/07, T04/05 | Initial connection retry, reconnect, online/offline and Will | Start with broker absent; restart broker; SIGKILL gateway with broker alive |
| EF-08/09, T07 | Coherent counters, latency, async logs, bounded drain | Snapshot invariant under load; full/offline shutdown; logger pressure |
| EF-10, ENF-05/06, T08 | Runtime config, reproducible builds/Compose | Invalid config tests, fresh Ubuntu build and namespace/readiness checks |
| EF-11 | Automated integration and failure tests | JUnit results and logs retained by CI |
| ENF-01 | FIFO 1024 default, max 32 in flight and one local pending | Configuration tests and observed resource/accounting bounds under broker outage |
| ENF-02, T09 | No observed corruption, deadlock or race | Concurrent tests under ASan/UBSan and separate TSan build |
| ENF-03/04, T06 | 10,000 frames at 1,000/s; local mean latency <50ms per QoS | Identified host, injected/received/completed/drop counts, QoS-specific means |

Performance reports must distinguish pre-RX loss, gateway drops, MQTT duplicates
and publication completions. QoS 0 completion means local send, not broker ACK.
A subscriber alone cannot prove publisher QoS; subscribe at QoS 2 and verify
received QoS together with publisher-side completion accounting. Wait for SUBACK
before traffic injection. Give every wait a deadline and isolate test identities.
Do not treat GitHub VM measurements as hard real-time guarantees.
