# CAN → MQTT Router

A C11 gateway for Linux that publishes classical CAN frames to MQTT. A ring buffer absorbs short outages. The gateway counts dropped frames.

[Installation](#installation) · [Documentation](#documentation) · [Paper in French](docs/paper/router.pdf) · [Français](README.md)

## Architecture

<picture>
  <source media="(max-width: 620px)" srcset="docs/assets/architecture-mobile.svg">
  <img src="docs/assets/architecture.svg" width="100%" alt="SocketCAN feeds a FIFO. The main loop publishes to Mosquitto. The network thread handles acknowledgements. Logging and monitoring share the same counters.">
</picture>

CAN reception continues while MQTT publishes. The defaults are **1,024 queued frames** and **32 outstanding publications**, including status. A separate thread handles acknowledgements and reconnection.

## Installation

The demo requires Linux with SocketCAN, `vcan`, Git, Make, Python 3, iproute2, kmod and Docker Engine with Compose.

```sh
git clone https://github.com/moadabdou/CAN_MQTT_ROUTER.git
cd CAN_MQTT_ROUTER
make check
make up
```

`make check` uses sudo to test a temporary interface and remove it. `make up` starts the virtual bus, Mosquitto and the gateway. The demo broker allows anonymous connections on the private network. Compose does not publish port 1883 on the host.

## Usage

Subscribe inside the broker container.

```sh
docker compose exec broker \
  mosquitto_sub -h localhost \
  -t 'can/#' -q 2 -v
```

Wait for `can/gateway/status online`. Replay the [five-frame trace](simulator/traces/demo.jsonl) in another terminal.

```sh
docker compose --profile demo \
  run --rm simulator replay \
  --trace simulator/traces/demo.jsonl
```

One of the five messages should match this line.

```text
can/100/data {"id":"100","extended":false,"dlc":2,"data":"1388"}
```

For a minute of live traffic, run `make demo`. When finished, press Ctrl+C in the subscriber terminal and run `make down` to remove the demo containers and volumes.

## Message format

Each frame produces a message on `can/{id}/data`. Standard IDs use three hexadecimal digits and extended IDs use eight. The `dlc` field gives the payload length in bytes, from 0 to 8.

In the example, the [consumer](simulator/consumer.py) reads `13 88` as the big-endian integer 5,000. Applying the 0.01 scale from the [vehicle DBC](simulator/dbc/vehicle.dbc) gives **50 km/h**. The gateway forwards the raw bytes so subscribers can choose their own decoders.

| Default class and ID | QoS | Latency measurement ends |
| --- | ---: | --- |
| Critical · `000–0FF` | 2 | PUBCOMP received |
| Important · `100–3FF` | 1 | PUBACK received |
| Normal · above `3FF` | 0 | Local send complete |

Timing starts when the gateway reads the frame. It excludes subscriber processing. QoS 1 allows duplicates. Only the last status on `can/gateway/status` is retained for new subscribers.

## Broker outages

In this recording, five frames pass through before Mosquitto stops. The simulator sends twelve more during the outage. The queue holds eight frames for this test and rejects four. After reconnection, the completion count rises from 5 to 13.

![Terminal recording of the outage. The queue fills to eight frames and drains after reconnection. The drop count stays at four.](docs/assets/recovery.gif)

[Raw terminal recording](docs/assets/recovery.cast) · [Demo script](scripts/demo-recovery.py)

Run from the repository root. The script creates and removes its own Compose project.

```sh
docker compose --profile demo build
python3 scripts/demo-recovery.py
```

A full queue rejects new arrivals by default. With `OVERFLOW_POLICY=priority make up`, an alarm can evict the oldest frame in the lowest priority class. Surviving frames keep their order.

<details>
<summary>Priority admission in a three-slot queue</summary>

![Critical frame 04 evicts 01 and joins the queue behind 02 and 03. The next normal frame, 05, is rejected.](docs/assets/priority.gif)

The numbers are payload sequence values. The [priority test](tests/integration/test_priority.py) checks that the subscriber receives 02, 03 and 04.

</details>

The queue lives in RAM. On graceful shutdown the gateway has five seconds by default to finish pending work and confirm `offline`. On unexpected disconnect, the broker publishes the `offline` Last Will.

## Performance

| Virtual CAN test | Result |
| --- | --- |
| 1,000 frames/s with a subscriber | 10,000 distinct sequences received |
| 9 CPU and memory profiles at 1,000 frames/s | 90,000 publications completed with zero drops |
| 80,000 frames/s without a subscriber | 5 of 6 runs loss-free, 2.48% loss in one run |
| 100,000 frames/s without a subscriber | 0.79–11.29% loss across 6 runs |

The [42 four-second trials without a subscriber](docs/paper/) ran on a shared x86-64 host. Sustained throughput on physical CAN remains unverified.

## Monitoring

```sh
make monitor-up
make simulator-run
```

Open [Grafana](http://localhost:13000) for throughput, latency and queue depth, or [Prometheus](http://localhost:19090) for the underlying metrics. Both services bind to localhost.

[During the outage](docs/assets/grafana-resilience-outage.png) · [After reconnection](docs/assets/grafana-overview-recovered.png)

The simulator runs for ten minutes by default. Use `make simulator-stop` to stop traffic early and `make monitor-down` to remove the services and volumes.

## Tests

After [setup](docs/CONTRIBUTING.md), run `make test` for the full suite or select a scenario.

- `make resilience` — outages and reconnection
- `make benchmark` — 10,000 frames at 1,000 frames/s
- `make resource-profiles` — nine CPU and memory combinations

## Documentation

- [Configuration, native builds and troubleshooting](docs/OPERATIONS.md)
- [Concurrency and accounting](docs/adr/001-concurrency-and-accounting.md) · [Network isolation](docs/adr/002-container-network-and-dependencies.md) · [MQTT delivery](docs/adr/003-mqtt-delivery-and-shutdown.md)
- [Specification](docs/CAN_MQTT_Exigences_et_Conception_v2.pdf) · [Requirements and tests](docs/VALIDATION.md) · [Detailed results](docs/validation/2026-12-10-v2.md)
- [Scientific paper](docs/paper/router.pdf) · [LaTeX source](docs/paper/router.tex) · [Continuous integration](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/workflows/ci.yml)

## Team

<img src="docs/assets/institutions.png" width="210" alt="Université Abdelmalek Essaâdi and ENSA Al Hoceïma">

**Ayoub EL HILALI, Ibrahim El Bouabdellaoui and Moad El Abdellaoui**<br>
Embedded and Real-Time Systems, Project 06. Supervised by Prof. Nabil Kannouf.<br>
ENSA Al Hoceïma · Université Abdelmalek Essaâdi · GI-GL S5 · 2026–2027
