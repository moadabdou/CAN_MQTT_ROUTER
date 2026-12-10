# Full v2 handoff — 2026-12-10

P0/P1 and the requested P2 implementation are complete. Monitoring PR #12 merged
at 53245f0, DBC/priority/CAN tools #13 at fe9e6d2, and deployed faults/resources/
frozen dependencies/native Ubuntu VM #14 at 5db3e5a9e9afb7099f5924018b7145b58ab95eb3.
Read README.md, docs/ACCEPTANCE.md, docs/validation/2026-12-10-v2.md and git status
before making further changes. Historical development details remain in the log.

## Accepted implementation evidence

- Native suite: 4 CTest cases, explicit real C CAN I/O and 29 Python tests per
  Release/ASan+UBSan/TSan variant. Actual Ubuntu KVM reports at ab1e8a4 are preserved
  under .scratch/containers/.artifacts/native-ubuntu-vm; the VM is stopped.
- Repaired local production-container runner: 29 tests pass; all nine CPU 1/.5/.25
  × RAM 128/64/32 MiB profiles complete 10,000 frames at 1,000/s with zero losses.
- Ubuntu run 48462579207 at 0fc0077 passes all eight required gates. Actual artifacts
  were downloaded and parsed: native/deployed 29-test JUnit, all nine zero-loss
  profiles, identical clean binaries, four Grafana screenshots and PASS report.
- Healthy/outage/recovered Grafana pixels were inspected. Monitoring checks retain
  actual screenshots and verify scrape health, saturation, accounting and recovery.
- Frozen signed APT snapshot, exact payload hashes, Python hash locks and pinned
  CAN tools are delivered. Byte comparison covers the gateway executable on the
  tested platform; published image digests identify complete artifacts.
- Final documentation reconciles the current scope, operations, ADRs and evidence.
  Its PR and main revisions use the same eight-gate and exact-source publication
  workflows. Actions/release manifests identify each latest tested revision/digest.

## Environments and limits

Validated: native CachyOS, native Ubuntu 24.04.5 KVM and GitHub Ubuntu 24.04.
User excludes unavailable physical CAN and Windows-hosted VMs; never claim those
were tested. Virtual CAN does not model electrical behavior/arbitration. QoS 0
means local send; no process-crash persistence or universal timing guarantee.

## Working conventions

- Repository: moadabdou/CAN_MQTT_ROUTER. Use the existing normal-user Git/gh login;
  never copy credentials. Protected feature PR → eight green gates → squash merge.
- Every implementation commit updates DEVELOPMENT_LOG.md with requirements,
  actual validation and limitations. Do not bypass failed/skipped checks.
- Keep experiments/evidence in ignored .scratch/, .artifacts/, build*/ and .venv/.
  Resumed local/CI evidence is in .scratch/resumed-evidence. Preserve existing logs.
- Isolate and clean only test-created interfaces, processes, containers/networks
  and image tags. Leave unrelated host services alone.
- Production services do not mount Docker control. The transient integration tool
  does, using host UID/GID/socket group and project-label ownership checks.
