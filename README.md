# CAN → MQTT Router

A Linux C gateway forwarding classical SocketCAN frames to MQTT through a bounded
FIFO. It supports configurable QoS, automatic reconnection, retained online/Last
Will status, coherent loss/latency counters and deadline-limited shutdown.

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
TSan, static checks and a deployed-container smoke test. Artifacts retain logs,
JUnit and benchmark JSON. See [measured evidence](docs/validation/2026-12-10-native.md).

- [Completed acceptance and published artifact](docs/ACCEPTANCE.md)
- [Specification PDF](docs/CAN_MQTT_Exigences_et_Conception_v2.pdf)
- [Requirement/test map](docs/VALIDATION.md)
- [Architecture decisions](docs/adr/001-concurrency-and-accounting.md)
- [Development plan](docs/DEVELOPMENT_PLAN.md) and [log](docs/DEVELOPMENT_LOG.md)
- [Resume state](docs/progress/STATE.md) and [contributor guide](docs/CONTRIBUTING.md)

P0/P1 scope: classical CAN only, FIFO/drop-newest, bounded memory and reproducible
Linux deployment. Optional P2 Grafana/Prometheus, DBC and resource profiles are
outside this implementation. Virtual CAN does not reproduce a physical bus.
