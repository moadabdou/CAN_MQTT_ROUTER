# CAN → MQTT Router

A Linux C gateway forwarding classical SocketCAN frames to MQTT through a bounded
FIFO. It supports configurable QoS, automatic reconnection, retained online/Last
Will status, coherent loss/latency counters and deadline-limited shutdown.
Prometheus/Grafana, DBC simulation/decoding and optional priority admission are
included; the gateway continues forwarding raw, protocol-generic CAN messages.

```text
SocketCAN → RX thread → bounded FIFO → TX/MID tracking → Mosquitto → subscribers
                         ↓ counters                 ↓ callbacks
                         bounded asynchronous JSON logger
```

Data example: topic `can/123/data`, payload
`{"id":"123","extended":false,"dlc":2,"data":"0050"}`.
Data is not retained; status uses `can/gateway/status`. MQTT QoS does not prevent
CAN/FIFO loss and no application disk persistence is promised.

```sh
make check        # real temporary SocketCAN preflight (sudo)
make up           # build and start Compose demo
make demo         # finite normal CAN simulation
make down         # stop demo
```

For native development, install CMake, a C11 compiler, libmosquitto and Python
venv support, then install `tests/requirements.txt` into `.venv` and use `make build`.
See [operations](docs/OPERATIONS.md) for complete setup and environment settings.

Verification: `make test`, `make resilience`, `make benchmark`. The suite uses real
vcan and Mosquitto, exercises broker/process failures and in-flight bounds, and
checks 10,000 frames at 1,000/s. Ubuntu CI separately runs Release, ASan/UBSan,
TSan, static checks, deployed-container faults/resources and Grafana browser checks. Artifacts retain logs,
JUnit and benchmark JSON. See [measured evidence](docs/validation/2026-12-10-native.md).

- [Completed acceptance and published artifact](docs/ACCEPTANCE.md)
- [Specification PDF](docs/CAN_MQTT_Exigences_et_Conception_v2.pdf)
- [Requirement/test map](docs/VALIDATION.md)
- [Architecture decisions](docs/adr/001-concurrency-and-accounting.md)
- [Development plan](docs/DEVELOPMENT_PLAN.md) and [log](docs/DEVELOPMENT_LOG.md)
- [Resume state](docs/progress/STATE.md) and [contributor guide](docs/CONTRIBUTING.md)

Additional commands:

```sh
make monitor-up       # Grafana localhost:13000; Prometheus localhost:19090
make monitor-test     # real browser, broker outage/recovery, screenshots
make container-test   # 29 tests against actual production containers
make resource-profiles # all nine CPU/RAM combinations, 10k frames each
make monitor-down
```

With the gateway running, use `make simulator-run` for background mixed-QoS
traffic (1,000 frames/s for 10 minutes), `make simulator-stop` to stop it, or
`make simulator-kill` to terminate it immediately. It is a regular Compose
service, visible with `docker compose --profile demo ps simulator`. Customize
traffic with `make simulator-run SIMULATOR_COUNT=30000 SIMULATOR_RATE=500`.

P0/P1 and the requested P2 extensions are implemented. Default overflow remains
FIFO/drop-newest; set OVERFLOW_POLICY=priority for class-based admission while
preserving FIFO among surviving frames. See [v2 validation evidence](docs/validation/2026-12-10-v2.md)
for resource measurements, Ubuntu VM/sanitizer results and dashboard artifacts.
Virtual CAN does not reproduce a physical bus. Physical CAN and Windows-hosted
VMs were unavailable; verified targets are CachyOS, native Ubuntu KVM and Ubuntu CI.
