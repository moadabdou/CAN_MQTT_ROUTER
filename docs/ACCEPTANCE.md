# P0/P1 acceptance and handoff — 2026-12-10

Status: all required implementation phases complete. The original v2 PDF is the
baseline; the unavailable original teacher's brief cannot be independently
validated. P2 dashboards/Prometheus, DBC and resource profiles are optional and
not included. No physical CAN hardware claim is made from virtual CAN results.

## Reviewed development phases

| PR | Result | Merge revision |
| --- | --- | --- |
| [#1](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/1) | Plan, traceability and real Ubuntu preflight | 9ded824 |
| [#2](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/2) | CMake, FIFO, configuration and JSON/QoS contracts | 427bff3 |
| [#3](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/3) | Real classical CAN receiver and I/O tests | 890e606 |
| [#4](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/4) | Complete native MQTT gateway, accounting, logger and failures | 85850cc |
| [#5](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/5) | Simulator/replay and logger pressure | 30516ea |
| [#6](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/6) | Isolated non-root Docker Compose and deployed smoke | 9e7d40b |
| [#7](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/7) | In-flight bounds, fault shutdown and measured performance | 382cbb9 |
| [#8](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/8) | Operations/ADRs, full acceptance and validated publication | a70f7d6 |
| [#9](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/9) | Actual diagnostic artifact retention audit and fix | 3e8f4ec |

Every implementation phase merged after its relevant local and Ubuntu checks.
The only direct main initialization was the documented empty bootstrap commit.
Historical failed runs were retained and fixed in feature branches: shallow Git
history, glibc-incompatible Annex K lint, initial broker retry in libmosquitto 2.0,
and hidden diagnostic upload exclusion. Main protections stayed enabled.

## Verified behavior

Fresh separate checkout: build passed, all 3 CTest cases and 21 Python tests
passed. Release tests remain active with NDEBUG. The whole Python suite also
passes in Ubuntu Release, ASan/UBSan and TSan jobs. Real C CAN I/O and deployed
Compose smoke run independently, never silently skipped on preflight failure.

Coverage includes exact standard/extended/empty/max payloads, QoS delivery and
configuration, FIFO wraparound/100k concurrency, initial broker absence, overflow,
restart, stable-ID Last Will, all shutdown modes, logger blocked output, simulator
load/replay, invalid startup and nominal 10k-frame throughput. Frozen-broker tests
prove 32 in flight + 8 configured FIFO entries + 160 counted drops from 200 frames,
followed by ordered oldest-first recovery. Unacknowledged QoS 2 frames are counted
as abandoned at the drain deadline.

[Corrected Ubuntu evidence](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/runs/48451792090)
was actually downloaded and parsed: 21 tests, no failures/errors, 10 broker logs
(the offline-shutdown case never starts one), 11 gateway logs and raw benchmark
JSON. That Ubuntu load run reports 10,000 RX/completed, zero drops and mean
latencies QoS 0/1/2 of 0.157290 / 18.459667 / 20.487927 ms. Local host measurements
are recorded separately in [the benchmark report](validation/2026-12-10-native.md).

## Verified publication

[Successful publication run](https://github.com/moadabdou/CAN_MQTT_ROUTER/actions/runs/48451845407)
checked out the exact green-main source revision
`a70f7d69117966f36d1d657a2db88418a4cf5a6b`, built and pushed the runtime with
SBOM/provenance, then pulled and ran it by immutable digest:

```text
ghcr.io/moadabdou/can_mqtt_router@sha256:543470b838cacf1921c81a5dd3215f78e4b5d75bb5bd1986852c8e759e204790
```

Downloaded source archive, image/revision manifest and OCI manifest all pass their
SHA256SUMS verification. The OCI index contains its runtime and build attestation
manifest. Use that digest for this exact artifact; later main revisions publish
new SHA tags/digests. Source revision tags describe source, not bit-identical
rebuilds of Ubuntu's transitive packages. Publication deploys no external service.

## Handoff

Use [operations](OPERATIONS.md) to run/configure/troubleshoot and
[contributing](CONTRIBUTING.md) for tests and future PRs. `make up`, `make demo`,
`make down` operate the default demo. `make test`, `make resilience` and
`make benchmark` reproduce validation. Test stacks use isolated names and cleanup.
The working tree contains no tracked scratch outputs; reports/tools/checkouts are
kept in ignored directories. No test interfaces/processes/containers remain.

No dashboard is bundled, so visual acceptance consists of inspecting actual CLI
help, structured summaries and delivered broker payloads. MQTT QoS 0 means local
send; no disk persistence or hardware timing guarantee is added by these tests.
