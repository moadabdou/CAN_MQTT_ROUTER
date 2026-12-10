# Active final validation phase

Monitoring #12 and DBC/priority/tools #13 merged (main fe9e6d2). Worktree
.scratch/containers, branch test/compose-resources, PR #14 adds deployed faults,
nine CPU/RAM profiles, frozen dependencies and native Ubuntu VM evidence.
All three Ubuntu KVM variants passed 29 Python/4 C tests and real CAN I/O at
ab1e8a4 after TCP_NODELAY; logs remain in .artifacts/native-ubuntu-vm. VM is stopped.
Seven of eight PR gates passed at d74e0ab. Container gate failed before tests:
digest-only broker pull had no plain tag, and cap-dropped root could not write
CI-owned reports. Fixes use exact Compose broker ref and host UID/GID/socket group.
Local repaired run passes 29 deployed tests and binary reproducibility; resource
matrix rerun and updated CI pending. Finish #14 with eight green gates, reconcile
final docs/evidence in docs/v2-complete, verify main publication and clean test
resources. Do not claim physical CAN or Windows validation.

# Current extension progress

Monitoring PR #12 merged (53245f0), actual Grafana pixels inspected, seven CI
gates pass. Worktree .scratch/dbc on feat/dbc-priority-tools implements DBC,
python-can, priority overflow and pinned cangen/canplayer. Local 29 Python +4 C
tests pass. Commit/rebase this phase onto main, push PR and validate Ubuntu/sanitizers.
Next: deployed container fault/resource matrix, snapshot dependency freeze and
native Ubuntu KVM VM. Image download is in .scratch/ubuntu-vm/base.img; validate
SHA256SUMS before use. User excludes unavailable physical CAN and Windows VM.

# Active extension: full v2/P2 completion

Read REMAINING.md first. Earlier P0/P1 acceptance below is historical; P2 scope is
now explicitly requested. Current branch feat/prometheus-grafana. User excludes
physical hardware and Windows; native Ubuntu VM is required.

# Resume state — P0/P1 complete

The complete gateway is implemented and accepted. Read this file, README.md,
docs/ACCEPTANCE.md and git status before further changes. No implementation phase
remains open. Optional P2 features are outside the accepted scope.

## Delivered

- C11 SocketCAN receiver; bounded synchronized FIFO/drop-newest; runtime config;
  exact standard/extended JSON; configurable QoS 0/1/2.
- Explicit MQTT network retry across libmosquitto 2.0/2.1, synchronized MID
  tracking, global publication bound, retained status/Will and bounded drain.
- Coherent loss/latency metrics, bounded async logger and pressure tests.
- Normal/load/emergency simulator, validated replay and versioned demo trace.
- Multi-stage non-root runtime, shared CAN Compose namespace and real deployed
  smoke test; no permanent privileged mode or default public broker port.
- Protected PR workflow: six required Ubuntu checks, Release/ASan+UBSan/TSan,
  static/workflow checks, real CAN integration/fault/load tests and diagnostics.
- CI-gated exact-revision GHCR image, SBOM/provenance and source/checksum manifest.

## Acceptance evidence

- Fresh checkout: Release build, 3 CTest and all 21 Python tests pass.
- Same cumulative suite and deployed Compose pass on clean GitHub Ubuntu VMs.
- 10k frames at 1kHz: zero nominal drops; measured QoS means below 50ms.
- Actual corrected CI artifact downloaded: 21-test JUnit, 10 broker logs,
  11 gateway logs and benchmark JSON verified (run 48451792090).
- Published code revision a70f7d69117966f36d1d657a2db88418a4cf5a6b verified by
  workflow 48451845407: pull/run by digest, source/checksums and attestation entry.
- Diagnostic-retention correction merged in PR #9 at
  3e8f4ec75135f12ee3360fa2c456384684685ff3. It changes no runtime behavior.
- Later documentation revisions run the same six gates and publish their own
  SHA image automatically. See GitHub for the latest merge/publication SHA.

## Working conventions

- Repository: moadabdou/CAN_MQTT_ROUTER (public). Agent root uses
  `runuser -u moadabdou -- gh …` and that user for Git; never copy credentials.
- Actions use SHA-pinned current stable Node 24 runtimes (CI maintenance PR).
- Main stays protected. Feature branch → PR → all checks green → squash merge.
- Every implementation commit updates DEVELOPMENT_LOG.md; record requirement IDs,
  actual validation and remaining limitations. Keep future changes incremental.
- Temporary files: ignored .scratch/, .artifacts/, build*/ and .venv/.
- Test-created CAN interfaces, processes, containers/networks and image tags were
  removed. Diagnostic files remain ignored; unrelated host services were untouched.
- Root-created source directories may need chown before normal-user rebases.
