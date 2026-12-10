# Development plan

## Scope and acceptance

Implement all P0 and P1 requirements in the supplied v2 PDF, followed by the
explicitly requested P2 extensions: Prometheus/Grafana, DBC, resource profiles and
priority overflow. P0/P1 acceptance is recorded separately from the later P2 work.
Performance targets have dated measurements in docs/validation; those observations
do not guarantee other hosts. Classical CAN only; FIFO order among survivors;
drop newest by default;
no application persistence or delivery guarantee after a process crash.

## Delivery sequence

Each phase uses its own branch and PR. A phase is complete only after its
relevant local checks and GitHub Ubuntu checks pass and evidence is recorded.

| Phase | Branch | Deliverables | Merge gate |
| --- | --- | --- | --- |
| 0 | chore/project-foundation | Plan, requirement map, environment record, CI, contributor policy | Documentation review, real CAN Ubuntu workflow |
| 1 | feat/core-buffer-config | CMake, CAN message contract, bounded FIFO, configuration, JSON/QoS rules | Boundary tests, wraparound, concurrency, invalid config, ASan/UBSan and TSan |
| 2 | feat/socketcan-receiver | Interruptible RX, standard/extended IDs, counters, real vcan preflight | Real CAN I/O, RTR/error filtering, malformed input, shutdown |
| 3 | feat/mqtt-delivery | libmosquitto, bounded in-flight tracking, initial retry/reconnect, retained status, shutdown drain | All QoS, callback races, broker unavailable/start/stop, Will, bounded shutdown |
| 4 | feat/observability-simulator | Coherent counters, bounded asynchronous logger, configurable simulator and replay | Accounting invariant, logger saturation, deterministic simulation |
| 5 | feat/compose-integration | Multi-stage images, shared CAN namespace, health checks, Make commands | Clean Ubuntu VM Compose tests, no permanent privileged containers |
| 6 | test/resilience-performance | Full integration/fault/load suite, reports and benchmark tooling | T01–T09, 10k frames at 1k/s, latency/loss evidence, shutdown under load |
| 7 | docs/release-acceptance | Operator guide, ADRs, demonstration, final requirement/evidence review | Clean checkout reproduction, required CI green, no unresolved P0/P1 gaps |
| 8 | feat/prometheus-grafana | HTTP metrics, provisioned dashboards | Metrics integration, actual Chromium screenshots/outage/recovery, seven gates |
| 9 | feat/dbc-priority-tools | DBC simulator/consumer, optional priority admission, pinned CAN tools | Unit/integration, real cangen/canplayer, sanitizers |
| 10 | test/compose-resources | Deployed faults, nine resource profiles, frozen builds, native Ubuntu KVM | Full production-container suite, resource evidence, guest sanitizer suite, eight gates |
| 11 | docs/v2-complete | Reconcile final scope, evidence and operations | Eight green main gates, verified published revision, isolated cleanup |

## Architecture rules

- RX never waits for network or FIFO space; only short mutex contention is allowed.
- A bounded FIFO, at most one local pending frame and at most 32 accepted
  publications bound memory, including QoS 0.
- Serialize publication registration and callback lookup to prevent a callback
  arriving before its MID is recorded. Keep callbacks short.
- Pause dequeue while disconnected or at the in-flight limit. Let libmosquitto
  retry accepted messages; do not replay them blindly.
- Use CLOCK_MONOTONIC for latency and deadlines. Keep data messages non-retained;
  publish online/offline retained on can/gateway/status.
- Maintain received = completed + dropped + pending under a coherent snapshot.
  Distinguish invalid/ignored frames and kernel losses from accepted RX frames.
- A signal handler only requests termination. Stop RX, drain within a bounded
  deadline, account for abandoned frames and attempt confirmed offline status.
- Keep filesystem/network operations outside the FIFO lock. Logger uses a
  separate bounded queue and counts rejected log records.

## Git and review policy

Use conventional, focused commits with a body stating the problem, behavior,
validation command/result and requirement IDs. Update DEVELOPMENT_LOG.md in
each implementation commit. PRs state scope, requirements, validation evidence,
limitations and rollback. Merge via GitHub PR only after required checks pass.
Record the PR URL and merge SHA in the next phase log; GitHub retains the merge
record itself. Never describe pending checks as passed. Do not force-push main.
A new repository needs a minimal bootstrap main commit before its first PR;
record this setup exception explicitly, without placing implementation on main.

Use ignored .scratch/, .artifacts/, build*/ and .venv/ for experiments, outputs,
reports and tools. Clean up temporary interfaces, containers and processes.
Do not commit credentials, generated reports, binaries or personal host data.

## CI and release policy

Target ubuntu-24.04. Separate release, ASan+UBSan, TSan and formatting/static
analysis jobs. Run real SocketCAN/MQTT and Compose integration on Ubuntu.
Preflight failure is a failed job, never a silent skip. Upload test results and
logs even on failure and always tear down test services. Pin action revisions
and container versions/digests; minimize workflow permissions. Gate main with
required checks where repository capabilities permit. Release images only from
validated main revisions, with immutable revision tags and build provenance;
never deploy to external infrastructure without an actual deployment target.

Inspect rendered dashboards visually if any dashboard is added. Core CLI and
protocol behavior requires functional verification and readable operator output;
no dashboard is required by the specification.
