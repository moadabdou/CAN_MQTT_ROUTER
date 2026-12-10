# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- GitHub (now public): moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Phases 0–7 implemented; final PR #8 merged at a70f7d6 after six green checks.
- Main CI 48451656208 is running and should trigger first GHCR publication.
- Artifact audit found v4 excluded hidden .artifacts logs despite green tests.
  Current fix/ci-artifact-retention explicitly includes hidden files for scoped
  test/release uploads. Must PR/merge green, then download actual evidence.

## Next

1. Verify corrected artifacts contain all 21-test JUnit, broker logs and benchmarks.
2. Verify corrected main publication succeeds, pull/run by digest in workflow,
   download release manifest/source/checksums and inspect OCI attestation entries.
3. Record completed state and exact digest/run in a final documentation PR; all
   functional tests already pass. Keep tree clean and only remove own resources.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
