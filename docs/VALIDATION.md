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

## Implemented acceptance coverage

| Test | Executable coverage | Verified environments |
| --- | --- | --- |
| T01 | test_core, test_can, test_exact_frames_and_qos | CachyOS and Ubuntu VM; all native variants |
| T02 | test_core 100k concurrency/wraparound; initial-outage overflow and frozen-broker tests | CachyOS and Ubuntu VM |
| T03 | test_exact_frames_and_qos, test_configurable_qos; QoS2 subscriber reports transmitted level | CachyOS and Ubuntu VM |
| T04 | initial broker absence, broker restart, frozen broker/recovery | CachyOS and Ubuntu VM |
| T05 | test_will_and_restart with stable gateway ID and broker alive | CachyOS and Ubuntu VM |
| T06 | 10k uniquely numbered frames at 1kHz; RX/completed/subscriber set and means per QoS | CachyOS and Ubuntu VM |
| T07 | offline, under-load and unacknowledged-publication shutdown | CachyOS and Ubuntu VM |
| T08 | real preflight, C CAN I/O and deployed Compose smoke | CachyOS host and clean GitHub Ubuntu VM |
| T09 | separate ASan+UBSan/TSan; FIFO and logger stress; integration suite | CachyOS and Ubuntu VM |
| T10 | P2 resource profiles | Optional, not implemented |

The pipeline runs 3 CTest cases plus explicit real CAN I/O, and Python unit/
integration tests. See [local measurements](validation/2026-12-10-native.md)
and workflow artifacts for per-run results. CLI tests also verify invalid settings,
missing interfaces and help/argument behavior before any deployment.

Evidence links:

- [Native MQTT release/sanitizer acceptance](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/runs/48449163975)
- [Simulator/replay and blocked-output logging](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/runs/48449886897)
- [Deployed Ubuntu Compose and native suite](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/runs/48450286832)
- [Expanded in-flight fault suite on stacked base](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/runs/48450619926)

Later main runs include the cumulative suite. CI passes demonstrate observed
behavior under those environments, not a proof against all races or every network
failure. Full source and deployment configuration are reviewed via PRs.
