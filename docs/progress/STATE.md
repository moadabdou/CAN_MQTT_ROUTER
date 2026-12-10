# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- GitHub (now public): moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Phases 0–4 merged. Simulator PR #5 merge:
  30516ea1625362dbbe96a03bb72ce78a6c0d39b9 (all Ubuntu checks green).
- Phase 5 feat/compose-integration stacked on simulator branch. Dockerfiles,
  Compose, smoke test, Make commands and Ubuntu Compose CI added; local image
  build running (logs .artifacts/compose-build.log). Compose PR #6 is open.
- Phase 5 is rebased onto reviewed main; require all six gates before merge.
- Current branch test/resilience-performance stacks on phase 5. Two new tests
  (paused-broker backpressure/recovery and in-flight abandonment) pass locally.
- Legacy local Compose build remains running; inspect .artifacts/compose-build.log.
  Buildx has now been installed for subsequent builds.
- Root-created directories need chown to moadabdou before normal-account rebase.

## Next

1. Complete phase 5 real Compose tests on host and Ubuntu; merge green PR.
2. Phase 6 paused-broker/in-flight backpressure tests and benchmark evidence.
3. Phase 7 operator/architecture/release docs, artifact pipeline and clean-checkout
   acceptance. Continue until all P0/P1 gates complete; P2 dashboards optional.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
