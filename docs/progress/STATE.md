# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- Private GitHub: moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Phase 1 PR #2 merged at 427bff3 (all five Ubuntu checks passed).
- Phase 2 feat/socketcan-receiver: decode, nonblocking RX, kernel drops and real
  C CAN I/O tests pass locally, including ASan/UBSan and TSan decode tests.
- Phase 2 Ubuntu PR/checks pending. No gateway executable yet.

## Next

1. Merge green phase 2 PR; record SHA.
2. MQTT publishing, retry, status, coherent accounting and bounded shutdown.
3. Async logger, simulator/replay, Compose, full fault/load suite and release docs.
4. Full local and Ubuntu acceptance; record measured targets and limitations.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
