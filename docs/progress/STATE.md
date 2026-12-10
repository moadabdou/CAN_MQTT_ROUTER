# Resume state

Read this file, DEVELOPMENT_PLAN.md, DEVELOPMENT_LOG.md and git status before
continuing. Update this file in every phase. Do not trust chat summaries alone.

## Completed

- Phase 0: PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de.
- Private GitHub: moadabdou/CAN_MQTT_ROUTER; use `runuser -u moadabdou -- gh …`
  and the same user for Git. Main is protected; merge via green PR only.
- Local host real vcan preflight and GitHub Ubuntu preflight passed.

## Current

- Core PR #2 merged (427bff3); receiver PR #3 merged after all Ubuntu checks.
- Phase 3 feat/mqtt-delivery is stacked on receiver branch (base 5423b36).
- Executable, async logger and eight real CAN/MQTT tests implemented. Local
  Release integration and mixed-QoS load pass; sanitizer runs currently pending.
- Must commit phase 3, rebase onto origin/main after #3 squash, then open PR.
- CI now installs libmosquitto and runs the full integration suite in all variants.

## Next

1. Finish phase 3 sanitizer/Ubuntu gates and merge.
2. Simulator/replay and logger pressure tests (phase 4).
3. Multi-stage Docker/Compose deployment and its real smoke test (phase 5).
4. Additional in-flight fault/backpressure tests and recorded benchmarks (phase 6).
5. Operator/architecture/release docs, immutable release artifacts and clean checkout
   acceptance. Keep main protected; never claim pending work complete.

## Conventions

- Artifacts: ignored .artifacts/, .scratch/, build*/, .venv/.
- Git identity comes from the normal account. No credentials in project files.
- Every commit includes DEVELOPMENT_LOG evidence; every PR names requirements,
  actual validation and remaining limitations. Main requires green checks.
- Temporary CAN interfaces and broker processes must be cleaned up.
