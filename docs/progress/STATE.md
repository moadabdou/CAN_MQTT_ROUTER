# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- GitHub (now public): moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Phases 0–6 merged via PRs #1–#7, with required Ubuntu checks passing per phase.
- Phase 7 docs/release-acceptance rebased onto reviewed main. Operator/contributor
  guides, ADRs, final test map, actionlint and main-CI-gated GHCR publication added.
- Clean separate checkout passed fresh Release build, 3 CTest and 21 Python tests.
- Need open final PR, verify all six Ubuntu gates, merge, then verify main CI and
  Publish validated revision workflow/image/source/checksums/provenance artifacts.

## Next

1. Complete phase 7 PR and publication verification. Keep main protected.
2. Record actual publication digest/run and completed status in a final docs PR
   (publication of documentation-only revisions is automatic too).
3. Remove own temporary test resources; retain ignored reports and no tracked
   scratch/build files. End only when all P0/P1 acceptance is achieved.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
