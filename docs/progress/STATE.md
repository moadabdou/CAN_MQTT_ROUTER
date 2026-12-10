# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- Private GitHub: moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Phase 1 branch feat/core-buffer-config: message/JSON, bounded synchronized FIFO,
  runtime config/QoS, CMake and unit/concurrency tests implemented.
- Release, ASan/UBSan and TSan local checks pass. Ubuntu/quality checks pending.
- CI expands incrementally; do not mistake foundation checks for full acceptance.

## Next

1. Complete phase 1 checks, PR and merge; record SHA here.
2. Implement SocketCAN receiver with explicit decode tests (phase 2).
3. MQTT publishing, retry, status, coherent accounting and bounded shutdown.
4. Async logger, simulator/replay, Docker Compose, fault/load suite and release docs.
5. Run full local and Ubuntu acceptance; record measured targets and limitations.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
