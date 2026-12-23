# CAN → MQTT Router

[Français](README.md) · **English**

![A speed sample travels from vcan0 through the gateway FIFO and Mosquitto to a subscriber that decodes 50 km/h.](docs/assets/route.gif)

A Linux gateway that turns **classical CAN frames into MQTT messages**. It keeps reading while the broker is offline, holds a bounded backlog and counts every frame it has to discard.

[Run the demo](#replay-five-frames) · [Architecture](#inside-the-gateway) · [Measurements](#where-the-queue-fills) · [Paper (FR, 10 pages)](docs/paper/router.pdf) · [CI](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/workflows/ci.yml)

## Replay five frames

Use Linux with SocketCAN, the `vcan` kernel module, Git, Make, Python 3, iproute2, kmod and Docker Engine with Compose. No CAN adapter is needed. The [setup guide](docs/OPERATIONS.md) covers native builds and missing modules.

**Terminal 1** — Start the isolated stack and subscribe before sending traffic. The preflight uses sudo to create and remove a temporary interface.

```sh
git clone https://github.com/moadabdou/CAN_MQTT_ROUTER.git
cd CAN_MQTT_ROUTER
make check
make up
docker compose exec broker \
  mosquitto_sub -h localhost \
  -t 'can/#' -q 2 -v
```

Wait for `can/gateway/status online`. The subscriber runs inside the broker container. The demo keeps port 1883 off the host and uses anonymous access on its private network.

**Terminal 2** — From the same checkout, replay the [five-frame trace](simulator/traces/demo.jsonl).

```sh
docker compose --profile demo \
  run --rm simulator replay \
  --trace simulator/traces/demo.jsonl
```

You should see these messages among the five data records.

```text
can/100/data {"id":"100","extended":false,"dlc":2,"data":"1388"}
can/001ABCDE/data {"id":"001ABCDE","extended":true,"dlc":8,"data":"00010203040506FF"}
```

**Why 50 km/h?** The first frame carries `13 88`. The [vehicle DBC](simulator/dbc/vehicle.dbc) reads those bytes as the big-endian integer 5,000 and applies a scale of 0.01. The [consumer](simulator/consumer.py) knows the units. The C gateway preserves the bytes, so a different vehicle can use its own decoder.

For a minute of live traffic, run `make demo`. Press Ctrl+C in the subscriber terminal and run `make down` to remove the demo stack and its volumes.

## Inside the gateway

![SocketCAN RX feeds a ring buffer. The main loop publishes to Mosquitto. Network callbacks update shared counters, which feed an asynchronous logger and the Prometheus exporter.](docs/assets/architecture.svg)

1. **Receive.** [SocketCAN](gateway/src/can_receiver.c) timestamps valid frames with a monotonic clock. Standard and extended IDs use three and eight uppercase hex digits. Classical CAN carries 0–8 bytes. RTR, error and invalid frames have separate counters.
2. **Buffer.** The [ring buffer](gateway/src/buffer.c) holds 1,024 frames by default. The receiver can enqueue while MQTT is busy. A full queue rejects new arrivals unless priority admission is enabled.
3. **Publish.** The [main loop](gateway/src/main.c) releases the queue lock before calling libmosquitto. It tracks up to 32 outstanding publications, including status. The network thread processes callbacks and retries failed connections with 1–30 s backoff.
4. **Observe.** The [logger](gateway/src/logger.c) writes JSON snapshots once per second. The [HTTP exporter](gateway/src/metrics_http.c) serves Prometheus. Both read the same counters.

### What counts as delivered?

The gateway publishes non-retained data on `can/{id}/data`. Numeric ID ranges select these defaults. The completion event ends the gateway latency measurement.

| CAN ID | Class | QoS | Completion event |
| --- | --- | ---: | --- |
| `000–0FF` | Critical | 2 | Client receives PUBCOMP |
| `100–3FF` | Important | 1 | Client receives PUBACK |
| Above `3FF` | Normal | 0 | Local send finishes |

A broker acknowledgement cannot tell you when a subscriber acted on a message. QoS 1 may duplicate messages. Different handshakes can change the order seen by a subscriber.

Only `can/gateway/status` is retained. A newly connected client sees the last status. The broker publishes the gateway’s `offline` Last Will on unexpected disconnect. On graceful exit the gateway tries to drain pending work and confirm `offline` within a shared five-second budget. The queue lives in RAM.

## What survives an outage?

In the [paused-broker test](tests/integration/test_gateway.py), 200 frames arrive while the broker cannot acknowledge them. We deliberately shrink the FIFO to eight slots.

| While paused | After recovery |
| --- | --- |
| 32 in flight + 8 queued + 160 rejected | 40 completed + 160 rejected |
| 0 completed | 0 pending |

The subscriber receives the first 40 sequence numbers after the broker resumes. Increasing QoS cannot restore the other 160. The [accounting invariant](docs/adr/001-concurrency-and-accounting.md) makes the loss visible even before recovery.

```text
received = completed + dropped
         + queue + local_pending
         + inflight
```

A frame lost in the kernel never enters this equation. Compare the injected count with `received` and inspect `kernel_dropped`. A rising `log_dropped` counter means the logging path discarded records.

### Give alarms a place in a full queue

![Priority example. Critical payload 04 evicts normal payload 01. Survivors 02 and 03 stay in order. Normal arrival 05 is rejected.](docs/assets/priority.gif)

Run `OVERFLOW_POLICY=priority make up` to enable [priority admission](tests/integration/test_priority.py). A higher-class arrival evicts the oldest frame in the lowest eligible class and joins the tail. Equal or lower classes cannot displace a queued frame. The numbers in the animation are payload sequence values.

This changes **which** frames survive. Sending order stays FIFO among survivors. The scan and shift cost grows with queue size on a full queue. Use `priority_evicted` to separate evictions from other FIFO losses.

## Where the queue fills

The subscriber test recovered **10,000 distinct sequences at 1,000 frames/s**. Across [nine CPU and memory profiles](docs/validation/2026-12-10-v2.md), the gateway completed all 90,000 publications. The busiest queue held 14 frames.

A separate sweep pushed the gateway toward saturation **without an application subscriber**. Here are the four highest rates from 27 short runs.

![At 80,000 frames/s there were no drops. At 100,000 the queue filled. Median completions levelled off near 97,000/s at higher rates.](docs/assets/load.svg)

In the initial sweep, all three 80,000-frame/s trials completed without loss. At 100,000 frames/s the FIFO reached 1,024 slots and rejected 0.79–2.05% of arrivals. At 200,000 it rejected more than half. The graph includes completions during drain, so it can overstate sustained throughput.

**Did the result hold up?** We ran [15 additional trials](docs/paper/boundary.jsonl) between 80,000 and 100,000 frames/s. Across both campaigns, five of six trials at 80,000 frames/s were loss-free. The sixth lost 2.48%. All six trials at 100,000 frames/s lost frames, ranging from 0.79% to 11.29%. [Figure 3 in the paper](docs/paper/router.pdf) shows the individual follow-up trials.

These measurements describe Linux virtual CAN on an x86-64 host. Physical arbitration, electrical faults and hard deadlines remain untested. [Inspect the data, reproduce the tables or rerun the sweep](docs/paper/README.md).

## Watch the gateway recover

```sh
make monitor-up
make simulator-run \
  SIMULATOR_COUNT=30000 \
  SIMULATOR_RATE=1000
```

Open [Grafana](http://localhost:13000) for **Overview** and **Resilience**, or [Prometheus](http://localhost:19090) to inspect the underlying metrics. Both ports bind to localhost.

[![Grafana after broker recovery. The gateway is online, queue depth has fallen and loss from the outage remains visible.](docs/assets/grafana-overview-recovered.png)](docs/assets/grafana-overview-recovered.png)

[View the outage dashboard](docs/assets/grafana-resilience-outage.png) · [Read the monitoring test](scripts/test-monitoring.sh)

**Why does an online gateway show 52.2% loss?** This capture comes from an isolated broker outage test. The queue drained after reconnection. The dashboard still includes frames discarded during the outage.

Run `make simulator-stop` to stop traffic early and `make monitor-down` to remove the stack. The default `make simulator-run` lasts ten minutes. `make simulator-kill` sends SIGKILL to the simulator only.

## Verify or extend it

| Goal | Start here |
| --- | --- |
| Change buffer size, QoS or client ID | [Configuration and troubleshooting](docs/OPERATIONS.md#runtime-configuration) |
| Test native code, Compose and monitoring | [Development setup](docs/CONTRIBUTING.md) · `make test` |
| Check broker failures and nominal load | `make resilience` · `make benchmark` · [Native baseline](docs/validation/2026-12-10-native.md) |
| Test the production image under limits | `make container-test` · `make resource-profiles` |
| Trace requirements to tests | [Specification](docs/CAN_MQTT_Exigences_et_Conception_v2.pdf) · [Validation map](docs/VALIDATION.md) · [Acceptance](docs/ACCEPTANCE.md) |
| Explore design decisions | [Concurrency](docs/adr/001-concurrency-and-accounting.md) · [Isolation](docs/adr/002-container-network-and-dependencies.md) · [Delivery](docs/adr/003-mqtt-delivery-and-shutdown.md) |
| Follow development | [Plan](docs/DEVELOPMENT_PLAN.md) · [Log](docs/DEVELOPMENT_LOG.md) · [Handoff](docs/progress/STATE.md) |

---

<img src="docs/assets/institutions.png" width="260" alt="Université Abdelmalek Essaâdi and ENSA Al Hoceïma">

**Équipe 06 · ENSA Al Hoceïma · Université Abdelmalek Essaâdi**

**Ayoub EL HILALI** · **Ibrahim El Bouabdellaoui** · **Moad El Abdellaoui**

Systèmes embarqués et temps réel, GI-GL S5, 2026–2027. Supervised by **Prof. Nabil Kannouf**.

[Scientific paper in French](docs/paper/router.pdf) · [LaTeX source](docs/paper/router.tex) · [Experiments](docs/paper/)
