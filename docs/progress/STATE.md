# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- GitHub (now public): moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Phases 0–5 merged. Compose PR #6 passed all six Ubuntu gates and local smoke.
- Phase 6 PR #7 all checks passed on stacked base; rebased onto main and must
  repeat checks on new head. Current branch test/resilience-performance.
- Phase 7 docs/release-acceptance holds docs and publication workflow, stacked
  on old phase 6 cbfdb6b. Rebase it after phase 6 merge.

## Next

1. Merge phase 6 only after rerun passes.
2. Rebase/open phase 7 PR; add final validation matrix/evidence and review commands.
3. Clean-checkout native acceptance, six Ubuntu gates, merge docs/release PR.
4. Verify main CI and publish workflow/image/artifacts succeed, clean own resources,
   update final durable state through a green PR if needed. No P2 UI required.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
