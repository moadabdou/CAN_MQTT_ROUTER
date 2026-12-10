# Operation and troubleshooting

## Supported environments

Linux with SocketCAN, CAN_RAW and vcan. Native CachyOS, a native Ubuntu 24.04.5
KVM guest and GitHub-hosted Ubuntu 24.04 are tested. Docker Engine shares the Linux kernel; Docker Desktop is not a
guaranteed target. Virtual CAN does not model electrical faults or physical bus
arbitration. Classical CAN only (standard/extended IDs, 0–8 payload bytes).

## Native setup

Ubuntu: install `build-essential cmake pkg-config libmosquitto-dev mosquitto
mosquitto-clients python3-venv iproute2 kmod clang-format-18 clang-tidy-18` with apt.
CachyOS: install `base-devel cmake ninja mosquitto python clang docker
docker-compose docker-buildx` with pacman using the normal system update policy.

```sh
python3 -m venv .venv
.venv/bin/pip install -r tests/requirements.txt
make check
make build
```

`make check` uses a temporary interface and deletes it. To run a persistent demo,
create your own bus (choose another name if vcan0 already exists):

```sh
sudo modprobe vcan
sudo ip link add dev vcan0 type vcan
sudo ip link set dev vcan0 up
mosquitto -c infrastructure/mosquitto/mosquitto.conf
# Separate terminals:
CAN_INTERFACE=vcan0 MQTT_HOST=127.0.0.1 build/gateway/can-mqtt-gateway
mosquitto_sub -h 127.0.0.1 -t 'can/#' -q 2 -v
CAN_INTERFACE=vcan0 .venv/bin/python -m simulator.simulator normal --duration 10
CAN_INTERFACE=vcan0 .venv/bin/python -m simulator.simulator emergency
CAN_INTERFACE=vcan0 .venv/bin/python -m simulator.simulator replay --trace simulator/traces/demo.jsonl
```

Stop gateway with SIGINT/SIGTERM; inspect its final summary. Stop your broker and
remove only the vcan interface you created when finished. Physical CAN setup
requires the correct controller/bitrate and hardware configuration; it is outside
the virtual test environment's evidence.

## Compose demo

```sh
make check
make up
make demo
# Observe metrics:
docker compose logs -f gateway
# Observe MQTT without publishing a host port:
docker compose exec broker mosquitto_sub -h localhost -t 'can/#' -q 2 -v
make down
```

The default demo uses an isolated anonymous broker with no published host port.
`make demo` is finite (60 seconds); it can be repeated. Use `docker compose
--profile demo run --rm simulator load --count 10000 --rate 1000` for traffic,
or `... simulator replay --trace simulator/traces/demo.jsonl` for the trace.
Use `docker compose down` followed by `make up` after can-bus recreation so all
services join the new namespace. Keep distinct MQTT_CLIENT_ID values for
multiple gateway instances. `make compose-test` uses an independent project and
cleans it up even on failure; it does not stop the default demo stack.

## Runtime configuration

All settings are environment variables; numeric values accept decimal or 0x hex.
Invalid or out-of-range settings fail startup with exit code 2. Leading zeros
follow C base-0 parsing (octal); use ordinary decimal or explicit 0x notation.

| Variable | Default | Accepted values |
| --- | --- | --- |
| CAN_INTERFACE | vcan0 | Existing Linux interface, name ≤15 bytes |
| MQTT_HOST | 127.0.0.1 | Broker hostname/IP |
| MQTT_PORT | 1883 | 1–65535 |
| MQTT_CLIENT_ID | can-mqtt-gateway | Nonempty, ≤128 bytes, unique per running gateway |
| MQTT_KEEPALIVE | 10 | 5–3600 seconds |
| BUFFER_CAPACITY | 1024 | 1–1048576 frames |
| MAX_INFLIGHT | 32 | 1–32, including status publications |
| DRAIN_TIMEOUT_MS | 5000 | 0–60000 milliseconds |
| QOS_CRITICAL_MAX | 0xFF | CAN ID, ≤ QOS_IMPORTANT_MAX |
| QOS_IMPORTANT_MAX | 0x3FF | CAN ID, ≤0x1FFFFFFF |
| QOS_CRITICAL | 2 | 0, 1 or 2 |
| QOS_IMPORTANT | 1 | 0, 1 or 2 |
| QOS_NORMAL | 0 | 0, 1 or 2 |
| OVERFLOW_POLICY | drop-newest | drop-newest or priority |
| METRICS_PORT | 0 (disabled) | 0–65535; nonzero enables /metrics |
| METRICS_BIND | 127.0.0.1 | IPv4 bind address |

Compose exposes the queue/QoS/client settings through environment substitution.
To override other settings, add an explicit Compose override for gateway.environment.
No credentials or .env files are committed. The current gateway targets an isolated
lab broker; remote TLS/auth deployment would require additional configuration.

## Metrics and failures

Gateway stdout is JSON Lines: `metrics` once per second and `summary` on graceful
exit. received/completed/dropped/pending preserve the accounting invariant.
`fifo_dropped` counts rejected/evicted queue frames, `priority_evicted` isolates
priority evictions, `abandoned` is shutdown loss, `kernel_dropped` is
observed CAN socket overflow. RTR, error and invalid frames are counted separately.
`qos_completed` and `latency_mean_ms` arrays are ordered QoS 0/1/2. QoS 0 measures
local send, not broker acknowledgment. `max_inflight` includes status messages;
`inflight` and `pending` count data frames. `log_dropped` counts logger queue or
output rejection. See the benchmark evidence for actual measurements.

| Symptom | Check / recovery |
| --- | --- |
| preflight modprobe failure | Install modules matching the running kernel, reboot into that kernel, or use a compatible Linux VM |
| SocketCAN open fails | Check configured interface exists and is UP; create vcan or configure actual CAN controller |
| No online status | Check broker address/port, DNS and Docker broker health; inspect gateway and broker logs |
| Repeated disconnects | Ensure each gateway has its own MQTT_CLIENT_ID |
| Rising FIFO drops | Broker unavailable or output slower than input; QoS cannot recover upstream drops |
| Nonzero kernel drops | Reduce injected load or inspect host RX scheduling/socket buffers; compare producer count to received |
| Namespace missing after recreate | Recreate all namespace-sharing services together |
| No final summary | SIGKILL cannot log; blocked logger output can discard reports; use normal SIGTERM and keep stdout drainable |
| TSan startup mapping failure | Use the CI VM setting vm.mmap_rnd_bits=28 in a disposable test environment; don't suppress race findings |

The requested P2 extensions are included. Grafana/Prometheus are opt-in services;
structured JSON metrics remain available without them. DBC decoding stays in the
simulator/consumer. See the monitoring and resource sections below.

## Published revisions and rollback

After successful main CI, the publication workflow creates
`ghcr.io/moadabdou/can_mqtt_router:sha-<full-commit>` and a source/checksum/image
manifest artifact. Download that workflow artifact and run `sha256sum -c SHA256SUMS`
in its directory. Use the recorded `image.txt` digest for exact image identity.
Authenticate to GHCR with an account/token allowed to read the package if required.

To update an existing running demo, create an ignored `.scratch/release.yaml`:

```yaml
services:
  gateway:
    image: ghcr.io/moadabdou/can_mqtt_router@sha256:<digest-from-image.txt>
```

Then run `docker compose -f compose.yaml -f .scratch/release.yaml up -d --no-build
--force-recreate gateway`. Keep the existing broker/can-bus; this replaces only
the gateway image. Roll back by putting the previous verified digest in the same
file and repeating the command. Stop/drain behavior and status semantics remain
the same. Source archives and test reports are workflow artifacts; retain a copy
if your required audit period exceeds GitHub's configured artifact retention.

## Prometheus and Grafana

Install browser test tools with `.venv/bin/pip install -r tests/requirements-visual.txt`
and `PLAYWRIGHT_BROWSERS_PATH="$PWD/.scratch/browsers" .venv/bin/playwright install chromium`
(on Ubuntu CI, `--with-deps` installs browser OS dependencies too).

`make monitor-up` provisions Prometheus at http://localhost:19090 and Grafana at
http://localhost:13000. Grafana's Overview and Resilience dashboards are provisioned
with a Prometheus data source and local anonymous Viewer access. Ports bind only
to 127.0.0.1. Start traffic with `make demo` or run the simulator's mixed-QoS load
mode to populate all latency classes. `make monitor-down` tears down the demo.

For managed background traffic, run `make simulator-run`. It starts one regular
simulator service at 1,000 frames/s for 600,000 frames (10 minutes), split across
all three QoS classes. Repeating the command while it is running does not add a
second generator. Use `make simulator-stop` for normal termination or
`make simulator-kill` for immediate SIGKILL; both target only this service.
Change the workload with `make simulator-run SIMULATOR_COUNT=30000 SIMULATOR_RATE=500`.
Inspect it using `docker compose --profile demo ps -a simulator`. These controls
manage the regular service; older one-off `docker compose run` containers have
their own lifecycle. The original `make demo` remains a foreground 60-second run.

The native HTTP exporter is opt-in: METRICS_PORT=9100 and METRICS_BIND=127.0.0.1.
Compose enables it on its private namespace at 0.0.0.0:9100 so Prometheus can scrape
can-bus:9100. No exporter host port is published. JSON metrics now include direct
loss_percent and per-interval RX/completion rates. HTTP exports counters, gauges,
mean rate since startup and cumulative per-QoS histograms from 1ms to 30s/+Inf.
Dashboards use Prometheus rates and histogram queries; QoS0 remains local-send.

`make monitor-test` creates an isolated stack and generates real CAN traffic,
asserts scrape health/metrics, exercises Grafana with Chromium, stops/restarts the
broker, and saves healthy/offline/recovered screenshots plus a resilience view.
Reports, browser errors and service logs are retained under ignored .artifacts/;
CI uploads them as grafana-visual-evidence. Test services and volumes are removed.

## DBC and standard CAN tools

Install hash-locked dependencies with `.venv/bin/pip install --require-hashes -r
tests/requirements.txt`. Native CachyOS can use `scripts/install-can-tools.sh` to
build checksum-pinned can-utils under ignored .scratch/tools; tests automatically
include that location. Ubuntu CI and the test-tools image use the same source pin.

```sh
CAN_INTERFACE=vcan0 .venv/bin/python -m simulator.simulator normal --duration 10 --dbc simulator/dbc/vehicle.dbc
.venv/bin/python -m simulator.consumer --host 127.0.0.1 --count 10
.scratch/tools/cangen vcan0 -g 1 -n 10000 -I 321 -L 8 -D i
.scratch/tools/canplayer -I simulator/traces/demo.log -t vcan0=can0
```

The DBC defines speed (km/h), signed temperature (degC), battery voltage (V) and
an emergency alarm. Decoding belongs to the consumer, so the gateway continues
publishing raw generic JSON. python-can now supplies the simulator's SocketCAN
transport. Existing raw JSONL replay remains supported alongside canplayer logs.

Set OVERFLOW_POLICY=priority to admit a critical/important frame by evicting the
oldest queued frame from a strictly lower class (lowest class first). Surviving
frames keep FIFO order; equal/lower arrivals are rejected when full. Classes use
CAN ID ranges independently of QOS_CRITICAL/IMPORTANT/NORMAL values. Default
OVERFLOW_POLICY=drop-newest preserves the original policy. priority_evicted and
can_mqtt_priority_evicted_total distinguish eviction from rejected arrivals.

## Deployed faults and resource profiles

`make container-test` runs the full common acceptance suite against actual runtime
image containers, including broker restart/kill/pause, Will, shutdown, metrics,
priority admission, DBC and CAN tools. `make resource-profiles` additionally runs
all nine CPU 1/.5/.25 x RAM 128/64/32MiB combinations with 10k frames at 1kHz.
Only the gateway is constrained; broker and test runner are not. CPU quota is not
an embedded clock-frequency simulation. JSON/Markdown reports retain observed
memory/throttling, loss and per-QoS latencies under ignored .artifacts/.

The transient integration runner mounts the local Docker socket and checks its
project labels before controlling containers. This is test tooling only; no
production service mounts it. Unique test projects and EXIT cleanup remove all
created services, namespaces and labelled ephemeral containers.

The runner uses the invoking user's UID/GID for writable reports, with the Docker
socket's group added explicitly. Set ARTIFACT_HOST_DIR to an absolute writable
directory to retain reports elsewhere (for example when older root-owned reports
already exist). Broker image lookup uses the exact digest in Compose.

Docker dependencies resolve from signed Ubuntu snapshot 20261209T000000Z, with
TLS bootstrapped from an integrity-pinned public CA package. Exact package payloads
may be fetched from the ordinary archive only when they match the snapshot's
SHA256; no dependency-version fallback occurs. Installed package manifests are
stored in the image. Python locks include full hashes. A build check compiles the
gateway twice in different clean build directories and compares executable bytes.
Image attestations/build timestamps may differ; use published image digests for
exact artifact identity. Update snapshot/pins through a green PR.

For native Ubuntu VM validation, provide an Ubuntu SSH guest with build tools,
libmosquitto, Python venv, curl and kernel CAN/vcan modules. Use
`scripts/validate-ubuntu-guest.sh PORT IDENTITY_FILE KNOWN_HOSTS_FILE` to archive the
current source revision, run real preflight, build and run the full suite in
Release/ASan+UBSan/TSan, and retrieve evidence. VM_SOURCE_REVISION can select a
specific reviewed commit. TSan's vm.mmap_rnd_bits=28 adjustment is confined to the
disposable guest. No physical CAN or Windows-hosted VM is claimed.
