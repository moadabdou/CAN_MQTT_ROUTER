# Full v2 acceptance and handoff — 2026-12-10

P0/P1 and the requested P2 implementation are complete. The original v2 PDF is
the baseline; the unavailable teacher's brief cannot be independently validated.
Grafana/Prometheus, DBC, priority overflow and resource profiles are included.
Verified environments are CachyOS, native Ubuntu KVM and Ubuntu CI. Physical CAN
and a Windows-hosted VM were unavailable and were excluded by the user.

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
| [#10](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/10) | P0/P1 handoff | e57d5d1 |
| [#11](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/11) | Verified Node 24 action runtimes | 1a89943 |
| [#12](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/12) | Prometheus/Grafana and actual browser/pixel verification | 53245f0 |
| [#13](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/13) | DBC, priority admission, pinned cangen/canplayer | fe9e6d2 |
| [#14](https://github.com/moadabdou/CAN_MQTT_ROUTER/pull/14) | Production faults, nine CPU/RAM profiles, frozen inputs and native Ubuntu KVM | 5db3e5a |

Every implementation phase merged after its relevant local and Ubuntu checks.
The only direct main initialization was the documented empty bootstrap commit.
Historical failed runs were retained and fixed in feature branches: shallow Git
history, glibc-incompatible Annex K lint, initial broker retry in libmosquitto 2.0,
and hidden diagnostic upload exclusion. Main protections stayed enabled.

## Original P0/P1 behavior and evidence

The original P0/P1 acceptance used a fresh separate checkout: build passed, all
3 CTest cases and 21 Python tests passed. Release tests remain active with NDEBUG. The whole Python suite also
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

## Full v2 verification

The cumulative native suite now contains 4 CTest cases and 29 Python tests, plus
explicit real C CAN I/O. All three actual Ubuntu KVM variants (Release,
ASan/UBSan, TSan) pass at the recorded runtime revision. The full 29-test suite
also passes against the non-root production gateway and actual broker containers.
All nine local CPU/RAM profiles receive and complete 10,000 frames at 1,000/s with
zero gateway/pre-RX loss. Default FIFO/drop-newest and optional priority admission
are both tested; DBC encode/decode remains outside the generic gateway.

Two clean builds produce identical executable bytes using frozen package inputs.
Grafana has populated Overview/Resilience dashboards with healthy/offline/recovery
browser assertions and manually inspected screenshots. The [v2 evidence report](validation/2026-12-10-v2.md)
records revisions, measurements, actual guest reports, artifact names and limits.

Eight protected gates are required: foundation, C quality, native release/address/
thread, Compose, Grafana visuals, and container resilience/resources. No gate is
bypassed. The credentialed publication workflow runs only for successful main
push CI and publishes the exact tested source revision.

## Historical P0/P1 publication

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
new SHA tags/digests. The v2 dependency freeze and executable comparison are
recorded separately; whole-image byte identity is not asserted. Publication
deploys no external service. Current exact revision/digest/checksums are retained
by the publication workflow linked from the repository Actions page.

## Handoff

Use [operations](OPERATIONS.md) to run/configure/troubleshoot and
[contributing](CONTRIBUTING.md) for tests and future PRs. `make up`, `make demo`,
`make down` operate the default demo. `make test`, `make resilience` and
`make benchmark` reproduce validation. Test stacks use isolated names and cleanup.
The working tree contains no tracked scratch outputs; reports/tools/checkouts are
kept in ignored directories. No test interfaces/processes/containers remain.

Use `make monitor-up` for dashboards, `make monitor-test` for actual browser
verification, `make container-test` for deployed faults and `make resource-profiles`
for all nine quotas. Logs/screenshots/raw reports stay in ignored artifact paths
and CI artifacts. MQTT QoS 0 means local send; no disk persistence or hardware
timing guarantee is added by these tests.
