# Development and verification

Start with docs/progress/STATE.md and git status. Use feature branches and focused
commits explaining problem, behavior, requirement IDs, validation and limitations.
Update DEVELOPMENT_LOG.md in each implementation commit. PRs include actual
validation results and rollback. Never merge failed/skipped required checks or
push directly to protected main. Record merge SHA/URL in the following phase log.

Keep experiments in .scratch/, reports in .artifacts/, builds in build*/ and tools
in .venv/. All are ignored. Isolate test CAN interfaces, broker ports/client IDs,
and Compose project names; always tear them down. Do not stop unrelated services
or prune unrelated Docker resources. Tests use real kernel CAN and real Mosquitto.

```sh
make native-test
make resilience
make benchmark
make compose-test
make container-test
make resource-profiles
make monitor-test
cmake -S . -B build-asan -DSANITIZER=address -DCMAKE_BUILD_TYPE=Debug
cmake --build build-asan --parallel 2
ctest --test-dir build-asan --output-on-failure
sudo env GATEWAY_BINARY="$PWD/build-asan/gateway/can-mqtt-gateway" scripts/with-vcan.sh .venv/bin/pytest -q tests
# Repeat in a separate build-tsan directory with -DSANITIZER=thread.
```

Formatting uses clang-format 18; static checks use clang-tidy 18 with analyzer
checks. The Annex K migration checker is excluded because glibc lacks its
recommended snprintf_s/memset_s APIs; all other analyzer findings remain fatal.
Release tests use CHECK macros that stay active with NDEBUG. Never replace a real
CAN preflight failure with a skip. Workflow artifacts preserve JUnit, logs and raw
benchmark reports on failure as well as success.

CI requires eight gates: Ubuntu foundation, release/address/thread tests, C quality,
Ubuntu Compose, Grafana visual verification, and Container resilience and resources. Each native variant runs the whole Python suite, including failure and
load scenarios. Proposed performance numbers are measured, not universal hardware
guarantees. See docs/VALIDATION.md for the requirement map and validation reports.

The publish workflow triggers only after successful main push CI, checks out that
exact SHA, then publishes a GHCR runtime image tagged sha-<commit> with SBOM and
build provenance. It uploads a source archive, checksums and image digest manifest.
Use the image digest for exact rollback; tags describe source revisions. PR code
cannot invoke the credentialed publish job. No remote production service is
deployed by this repository.
