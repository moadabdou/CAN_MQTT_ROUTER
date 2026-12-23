# CAN → MQTT Router

On the CAN bus, two bytes encode the vehicle’s speed, `13 88`. An MQTT subscriber can read those bytes on `can/100/data` and decode them as **50 km/h**. This C11 gateway for Linux connects the two systems and buffers traffic when the broker falls behind.

The repository includes the gateway, a vehicle simulator, a Python decoder and two Grafana dashboards. The demo runs on a virtual bus without CAN hardware.

[Installation](#installation) · [Monitoring](#monitoring) · [Messages](#mqtt-messages) · [Outages](#broker-outages) · [Diagnostics](#diagnostics) · [Performance](#performance) · [Paper in French](docs/paper/router.pdf) · [Français](README.md)

## Architecture

<picture>
  <source media="(max-width: 620px)" srcset="docs/assets/architecture-mobile.svg">
  <img src="docs/assets/architecture.svg" width="100%" alt="SocketCAN feeds a FIFO. The main loop publishes to Mosquitto. The network thread handles acknowledgements. Logging and monitoring share the same counters.">
</picture>

1. **Receive.** The [SocketCAN receiver](gateway/src/can_receiver.c) reads classical CAN frames. It separates data from remote requests (RTR), errors and invalid frames. CAN FD is outside the scope of this implementation.
2. **Buffer.** The receiver writes to a [ring buffer](gateway/src/buffer.c) with **1,024 slots** by default. The main thread takes a frame and releases the lock before calling MQTT, so reception can continue during a send.
3. **Publish.** The [main loop](gateway/src/main.c) hands messages to libmosquitto with a limit of **32 outstanding publications**, including status. A network thread handles acknowledgements and reconnects.

The [logger](gateway/src/logger.c) and [metrics server](gateway/src/metrics_http.c) run separately. A blocked terminal or slow HTTP client leaves the receiver free to read the bus.

## Installation

The demo requires Linux with SocketCAN, `vcan`, Git, Make, Python 3, iproute2, kmod and Docker Engine with Compose.

```sh
git clone https://github.com/moadabdou/CAN_MQTT_ROUTER.git
cd CAN_MQTT_ROUTER
make check
make up
```

`make check` uses sudo to test a temporary interface and remove it. `make up` starts the virtual bus, Mosquitto and the gateway. The demo broker allows anonymous connections on the private network. Compose does not publish port 1883 on the host.

### Replay five frames

**Terminal 1.** Subscribe inside the broker container.

```sh
docker compose exec broker \
  mosquitto_sub -h localhost \
  -t 'can/#' -q 2 -v
```

Wait for `can/gateway/status online`.

**Terminal 2.** From the same directory, replay the [five-frame trace](simulator/traces/demo.jsonl).

```sh
docker compose --profile demo \
  run --rm simulator replay \
  --trace simulator/traces/demo.jsonl
```

The first and last data messages illustrate standard and extended IDs.

```text
can/100/data {"id":"100","extended":false,"dlc":2,"data":"1388"}
can/001ABCDE/data {"id":"001ABCDE","extended":true,"dlc":8,"data":"00010203040506FF"}
```

Run `make demo` for a minute of live traffic. Press Ctrl+C in the subscriber terminal. Continue with Grafana below or run `make down` to remove the demo and its volumes.

## Monitoring

Start the monitoring stack and send 30,000 frames over roughly 30 seconds.

```sh
make monitor-up
make simulator-run \
  SIMULATOR_COUNT=30000 \
  SIMULATOR_RATE=1000
```

In [Grafana](http://localhost:13000), open **Overview**. Start with throughput by QoS and then look at queue occupancy. When the broker keeps up with the bus, the queue stays close to zero. [Prometheus](http://localhost:19090) exposes the underlying time series. Both interfaces bind to localhost.

### Reading the recovery graphs

This capture comes from a separate run in which Mosquitto went offline. In **Queue occupancy** on the left, the queue rises to its limit and then drains as publication throughput picks up.

![Grafana Overview after reconnection. The gateway is online, the queue is empty and cumulative loss is 52.2%.](docs/assets/grafana-overview-recovered.png)

**Why does an ONLINE gateway show 52.2% loss?** Status describes the current connection. Loss covers the whole run. Of about 26,400 frames received, 12,600 completed publication. Reconnecting drains the queue, but frames rejected during the outage are already gone.

<details>
<summary>View the Resilience dashboard during the same outage</summary>

![Grafana Resilience during the outage. The queue peaks at about 1,024 frames with zero observed kernel drops.](docs/assets/grafana-resilience-outage.png)

The queue reaches its 1,024-frame capacity. **Observed kernel losses** stays at zero while **FIFO overflow and abandonment** rises. That places the observed loss inside the gateway. **CONSISTENT** means the counters account for every frame, including drops.

</details>

With no overrides, `make simulator-run` generates ten minutes of traffic. Use `make simulator-stop` to stop early. Run `make monitor-down` to remove the monitoring stack, demo and volumes.

## MQTT messages

The gateway publishes each data frame on `can/{id}/data`. Standard IDs use three hexadecimal digits and extended IDs use eight. The `dlc` field gives the payload length in bytes, from 0 to 8.

For frame `100`, the [consumer](simulator/consumer.py) reads `13 88` as the big-endian integer 5,000. Applying the 0.01 scale from the [vehicle DBC](simulator/dbc/vehicle.dbc) gives **50 km/h**. The gateway forwards the raw bytes so subscribers can choose their own decoders.

| ID | Bytes | Meaning in the demo |
| --- | --- | --- |
| `100` | `13 88` | Speed of 50 km/h |
| `200` | `09 C4` | Temperature of 25 °C |
| `300` | `30 D4` | Battery voltage of 12.5 V |
| `010` | `01` | Active alarm |
| `001ABCDE` | `00 01 02 03 04 05 06 FF` | Extended frame with no DBC signal |

### Priority and quality of service

The [configuration](gateway/src/config.c) maps ID ranges to traffic classes. Each class selects an MQTT quality of service (QoS) level, which determines when the gateway counts a publication as complete.

| Default class and ID | QoS | Latency measurement ends |
| --- | ---: | --- |
| Critical · `000–0FF` | 2 | PUBCOMP received |
| Important · `100–3FF` | 1 | PUBACK received |
| Normal · above `3FF` | 0 | Local send complete |

Timing starts when the gateway reads the frame. It excludes subscriber processing. QoS 1 allows duplicates. Only the last status on `can/gateway/status` is retained for new subscribers.

## Broker outages

### Broker offline

To make each frame easy to track, this run reduces the queue from 1,024 slots to eight. In this recording, five frames pass through before Mosquitto stops. The simulator sends twelve more during the outage. The queue rejects four. After reconnection, the completion count rises from 5 to 13.

![Terminal recording of the outage. The queue fills to eight frames and drains after reconnection. The drop count stays at four.](docs/assets/recovery.gif)

[Raw terminal recording](docs/assets/recovery.cast) · [Demo script](scripts/demo-recovery.py)

Run from the repository root. The script creates and removes its own Compose project.

```sh
docker compose --profile demo build
python3 scripts/demo-recovery.py
```

### Broker connected but unresponsive

A [second test](tests/integration/test_gateway.py) pauses Mosquitto without closing the connection. The gateway keeps sending QoS 1 messages until all publication slots are occupied. Of 200 frames, **32 await acknowledgement, 8 remain queued and 160 are rejected**. When the broker resumes, the test checks that the subscriber receives the first 40 in order.

### Choosing which frames to keep

A full queue rejects new arrivals by default. With `OVERFLOW_POLICY=priority make up`, an alarm can evict the oldest frame in the lowest priority class. Surviving frames keep their order.

![Critical frame 04 evicts 01 and joins the queue behind 02 and 03. The next normal frame, 05, is rejected.](docs/assets/priority.gif)

The numbers are payload sequence values. The [priority test](tests/integration/test_priority.py) checks that the subscriber receives 02, 03 and 04.

The queue lives in RAM. On graceful shutdown the gateway has five seconds by default to finish pending work and confirm `offline`. On unexpected disconnect, the broker publishes the `offline` Last Will.

## Diagnostics

Run `docker compose logs -f gateway` to follow the JSON counters emitted once per second. The gateway checks this equality for data frames in each snapshot.

```text
received = completed + dropped
         + queue + local_pending
         + inflight
```

In the recording, just before reconnection, **17 = 5 + 4 + 8 + 0 + 0**. Once the queue empties, **17 = 13 + 4 + 0 + 0 + 0**. The `local_pending` field tracks the frame between dequeue and handoff to libmosquitto. In the JSON log, `inflight` excludes status messages.

- If `kernel_dropped` rises, the kernel reports loss before the gateway reads the frames. Compare the injected count with `received` as well.
- If `fifo_dropped` rises, the queue filled up. The `priority_evicted` counter tells you how many frames gave up their slots.
- If `log_dropped` rises, the logger lost records. Its 64-slot queue is independent of the CAN buffer.

<details>
<summary>Adjust gateway limits with Docker Compose</summary>

- `BUFFER_CAPACITY=1024` — In-memory queue slots
- `MAX_INFLIGHT=32` — Outstanding publications, from 1 to 32
- `OVERFLOW_POLICY=drop-newest` — Reject new arrivals or evict with `priority`
- `DRAIN_TIMEOUT_MS=5000` — Shutdown deadline in milliseconds

At 1,000 frames/s, an empty 1,024-slot queue buys about one second if publication stops completely. To try a smaller queue with priority admission, run the following command.

```sh
BUFFER_CAPACITY=64 \
  OVERFLOW_POLICY=priority make up
```

</details>

## Performance

The first two tests check delivery and operation under resource limits. The last two show how much loss varies under heavy load.

| Virtual CAN test | Result |
| --- | --- |
| 1,000 frames/s with a subscriber | 10,000 distinct sequences received |
| 9 CPU and memory profiles at 1,000 frames/s | 90,000 publications completed with zero drops |
| 80,000 frames/s without a subscriber | 5 of 6 runs loss-free, 2.48% loss in one run |
| 100,000 frames/s without a subscriber | 0.79–11.29% loss across 6 runs |

The [42 four-second trials without a subscriber](docs/paper/) ran on a shared x86-64 host. Sustained throughput on physical CAN remains unverified.

The [nine profiles](docs/validation/2026-12-10-v2.md) pair 0.25, 0.5 or 1 CPU with 32, 64 or 128 MiB of memory. Mean QoS 2 latency ranges from 0.201 to 0.260 ms across profiles. These averages give no upper bound for an individual frame.

## Tests

After [setup](docs/CONTRIBUTING.md), run `make test` for the full suite or select a scenario.

- `make resilience` — outages and reconnection
- `make benchmark` — 10,000 frames at 1,000 frames/s
- `make resource-profiles` — nine CPU and memory combinations
- `make monitor-test` — Prometheus collection and Grafana checks in Chromium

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
