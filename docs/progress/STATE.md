# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- GitHub (now public): moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Phases 0–3 merged. MQTT PR #4 merge: 85850ccd00643348be97de01dca606422a43e4b0.
  All Ubuntu release/ASan+UBSan/TSan integration/load and quality checks pass.
- Phase 4 feat/observability-simulator: simulator/replay, trace, unit tests,
  actual simulator integration and blocked-output logger test implemented.
- Local CTest (3 tests) and Python suite (16 tests) pass. Phase 4 PR pending.
- Phase 3 explicit network-loop retry fixes Ubuntu 2.0 vs host 2.1 initial failure.

## Next

1. Phase 4 Ubuntu gates and merge.
2. Phase 5 Docker/Compose shared CAN namespace, readiness and smoke verification.
3. Phase 6 in-flight failures/backpressure and benchmark evidence.
4. Phase 7 complete operator/architecture/release documentation, artifacts and
   clean-checkout acceptance. Update log and state in every phase.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
