# Development log

## 2026-12-10 — Phase 0 foundation

- Read all 11 pages of the supplied v2 specification; no original teacher's
  requirements are available. P0/P1 define the implementation baseline.
- Workspace initially contained only the PDF; no Git metadata or implementation.
- Host: CachyOS, Linux 7.3.6-1-cachyos, x86_64. CMake, GCC, Clang,
  Ninja, Python, Docker Engine/Compose and GitHub CLI are installed.
- Docker daemon was inactive. libmosquitto and pytest were not installed.
- GitHub authentication is available under the normal machine account, with
  repository and workflow permissions; root's gh configuration has no login.
  Existing user commit identity is available. Never copy tokens into the project.
- PASS: loaded vcan, created a temporary interface, sent and received an exact
  classical CAN frame using two real CAN_RAW sockets with a two-second timeout,
  closed sockets and removed the interface.
- Created development plan, validation map and ignored artifact directories.
- Installed Mosquitto/libmosquitto 2.1.2 and pytest 9.2.0; started Docker Engine
  (29.10.1). Existing stopped services were not otherwise modified.
- Added repeatable scripts/preflight.sh with cleanup and bounded real SocketCAN
  checks for standard, extended and zero-length payloads. PASS locally; bash -n
  and git diff --check also pass.
- Selected private moadabdou/CAN_MQTT_ROUTER using the authenticated account and
  existing Git identity. Bootstrap main contains one empty commit only; all
  project content is submitted via the foundation PR.
- Foundation CI targets ubuntu-24.04 with a pinned checkout action and actual
  SocketCAN preflight. Future phases add their build/test jobs incrementally;
  this foundation job is not evidence that gateway tests exist or pass.
- Pending: GitHub foundation run and PR merge, then CMake/core implementation
  and all gateway acceptance gates.

- Review found Git treated the PDF as text; added .gitattributes to preserve it
  as binary. Re-ran staged whitespace checks successfully after this correction.

- First Ubuntu run passed the actual CAN preflight but exposed shallow checkout
  history in the patch check. Set checkout fetch-depth to 2 so HEAD^ exists.
  Kept the failed run as evidence; no merge was attempted with a failed check.

- Final attribute review places the PDF binary rule after the default text rule,
  ensuring source document bytes are preserved across platforms.

## 2026-12-10 — Phase 1 core

- Foundation PR #1 merged at 9ded824e647b84dac0e51c6eb51b3088edd885de after
  corrected Ubuntu preflight and whitespace checks passed.
- Added durable docs/progress/STATE.md for resuming without chat context.
- Added C11/CMake, strict warnings, separate sanitizers, classical CAN model,
  exact JSON/topic encoding, bounded FIFO and runtime configuration/QoS rules.
- Buffer tests cover wraparound, saturation, close and 100,000 concurrent messages
  with order/data integrity; Release checks remain enabled independently of assert.
- PASS locally: Release and ASan/UBSan unit/concurrency tests. TSan and Ubuntu
  checks pending. CI now includes separate release/address/thread and C quality.

- PASS: local TSan concurrent suite. Tightened numeric parsing to reject leading
  whitespace and added regression coverage. Pinned formatter 18.1.8 locally to
  match Ubuntu; all formatting now uses the same major version. Main now requires
  all C tests and C quality checks as well as the real CAN preflight.

- Ubuntu release/address/thread/preflight all pass. clang-tidy 18 enables an
  Annex K migration checker under clang-analyzer-*; glibc does not implement
  snprintf_s/memset_s. Excluded only that portability checker, retaining all other
  analyzer checks and errors. All writes remain bounded and truncation-tested.
## 2026-12-10 — Phase 2 CAN receiver (stacked on phase 1)

- Added nonblocking SocketCAN with 50 ms polling, error-frame subscription,
  SO_RXQ_OVFL kernel loss accounting, strict classical frame decoding and flags.
- PASS locally: decode tests and C receiver exchanging standard/extended/RTR
  frames on an isolated vcan interface, including bounded empty-read timeout.
- Added scripts/with-vcan.sh to isolate and clean up real CAN tests.
- Phase 1 Ubuntu release/address/thread/preflight pass; quality found an Annex K
  portability warning for bounded snprintf/memset. Fix that precise checker in
  the core branch before merging; do not bypass the quality job.

- Core PR #2 merged at 427bff3 with all five required Ubuntu checks passing.
  Rebased CAN phase on reviewed main, preserving both log sections. Added the
  real C SocketCAN test to every C build job, including ASan/UBSan and TSan.

## 2026-12-10 — Phase 3 MQTT integration

- Receiver PR #3 passed all Ubuntu checks, including real CAN I/O under both
  sanitizers, and merged. A transient GitHub merge permission error cleared on
  retry with explicit repository and unchanged expected head; protections stayed on.
- Added gateway RX/TX/network threads, synchronized MID registration, global cap
  including status publications, bounded queue/local pending, persistent client
  identity, initial retry/reconnect, retained online/Will/offline, coherent metrics
  and deadline-limited drain/abandon accounting.
- Moved the bounded async logger forward from phase 4 so all snapshots and logs
  already avoid blocking gateway/network threads; blocked output is counted.
- PASS locally: eight actual CAN/broker integration tests, including mixed-QoS
  10k-frame load. No data/drop loss; latency targets pass for all three QoS.
- Corrected the test's cross-QoS subscriber-order assumption: MQTT handshakes can
  complete in different order; exact payload/QoS checks now identify each topic.
  Single-stream FIFO order is still asserted during initial-outage recovery.
- Sanitizer integration and Ubuntu expanded checks pending. Added artifact upload
  for JUnit, broker/gateway logs and benchmark JSON on every CI outcome.
- Repository now reports public visibility (changed outside this implementation);
  retained the existing setting and did not change it back.

- PASS: all eight integration/load tests under both ASan/UBSan and TSan;
  latency means remained below 23 ms per QoS in these local runs, with all
  10,000 frames completed and no gateway/kernel drops. Receiver merge SHA is
  890e606e0a2a47be5287fa7461f38b5109a64b73. Rebased phase 3 onto this base.

- Ubuntu libmosquitto 2.0 initial-refusal recovery failed while host 2.1 passed.
  Replaced library-owned network threading with an explicit single network thread
  calling mosquitto_loop and reconnect_async. Backoff is 1–30 seconds and waits
  are interruptible in 20ms slices, preserving bounded offline shutdown. Kept
  threaded_set so publication callbacks cannot run synchronously under MID lock.
## 2026-12-10 — Phase 4 simulator and logger pressure

- Added normal 50/10/1 Hz traffic, mixed-QoS sequence load, emergency frames and
  validated timestamped JSONL replay; versioned a five-frame demonstration trace.
- PASS locally: seven simulator unit checks and C logger pressure test (100k log
  records with output pipe full, exact rejection count and bounded shutdown).
- Phase 3 Ubuntu uncovered initial-connect retry behavior differing between
  libmosquitto 2.0 and 2.1. All other seven integration scenarios pass on Ubuntu.
  Fix explicit retry in phase 3 before merging; preserve the failed evidence.

- MQTT PR #4 merged at 85850ccd00643348be97de01dca606422a43e4b0 after all
  corrected Ubuntu integration/sanitizer/load checks passed. Phase 4 locally passes
  3 CTest and 16 Python tests. Fixed Python test-module name collision found by
  full-suite collection; kept distinct unit/integration test filenames.

## 2026-12-10 — Phase 5 container deployment (in progress)

- Simulator/logger PR #5 merged at 30516ea1625362dbbe96a03bb72ce78a6c0d39b9
  after all Ubuntu gates passed, including 16 Python and 3 C tests per build.
- Added digest-pinned Ubuntu/Mosquitto images and exact top-level apt/Python
  package pins. Multi-stage build separates compiler from non-root runtime.
- Compose shares the can-bus namespace between gateway, simulator and tests;
  only can-bus gets NET_ADMIN, no permanent privileged containers or host ports.
  Broker and CAN readiness gate startup; smoke test waits for SUBACK and retained
  online before injecting an exact frame through the deployed gateway container.
- Added isolated Compose test lifecycle with logs and teardown, Make commands and
  required-to-be-validated Ubuntu Compose CI. Local image build is in progress.
- Top-level dependency pins are fixed; Ubuntu transitive security dependencies
  still resolve from signed archives. Image rebuilds are not claimed bit-identical.

## 2026-12-10 — Phase 6 in-flight fault validation

- Added a paused-broker scenario with 200 paced CAN frames: verified exactly 32
  in flight, 8 queued, 160 FIFO drops, coherent accounting, then ordered recovery
  of the oldest 40 frames after the broker resumes.
- Added shutdown with 20 unacknowledged QoS 2 publications: all 20 are classified
  as abandoned within the 300 ms drain budget plus thread cleanup tolerance.
- PASS: both new real CAN/Mosquitto tests locally. Teardown resumes paused brokers
  before terminating, so a failed assertion cannot leave a stopped process behind.
- Compose PR #6 build/checks remain pending; phase 6 is stacked on that branch.

- Added docs/validation/2026-12-10-native.md with actual identified-host load
  counts and per-QoS latency, separate local-send and broker-ACK semantics, and
  a link to passing Ubuntu integration evidence. Nominal targets are met locally.
- Ubuntu Compose smoke passes on PR #6; local legacy image build is still pending.
  Starting expanded phase 6 Ubuntu checks as a stacked PR while that completes.

- Compose PR #6 merged after all six Ubuntu checks and the local deployed
  container smoke passed. Local test stack, network and namespace were removed.
  Expanded fault PR #7 also passed all six checks on its stacked base; rebasing
  onto reviewed main and repeating required checks before merging.
## 2026-12-10 — Phase 7 release and operations (in progress)

- Added operator/developer documentation, runtime settings, troubleshooting and
  ADRs for concurrency/accounting, container isolation and delivery/shutdown.
- Added credentialed publish workflow gated on successful main push CI at the
  exact tested SHA, with GHCR revision image, SBOM/provenance, source archive,
  checksums and immutable image-digest manifest. Publication is not yet verified.
- Final acceptance and merges of container/fault phases remain pending.

- Reviewed CLI output and added subprocess coverage for help, bad arguments,
  invalid config before opening CAN, and missing interfaces. Expanded the final
  T01–T09 traceability map with actual test names, environments and CI evidence.

- PASS: actionlint 1.7.7 validates both workflows locally; download verified
  against upstream checksum. Added the exact SHA256-pinned tool to C quality CI
  to validate the new privileged publication workflow before merge.

- Fault PR #7 merged after rebase and all six Ubuntu gates passed again.
  PASS clean separate checkout: fresh Release build, 3 CTest cases and all 21
  Python tests (including full fault/load/CLI/simulator coverage). Ignored logs
  remain in .scratch/acceptance/.artifacts; tracked clean checkout is unchanged.
- Phase 7 final source/workflow checks pending; image publication must be verified
  after successful main CI. No dashboard exists in P0/P1; inspected actual CLI
  output and deployed MQTT payloads instead.

- Strengthened actual publication verification: pull/run the pushed runtime by
  immutable digest with --help and archive its registry manifest alongside source
  checksums. This verifies registry delivery rather than only a successful build.

## 2026-12-10 — Final artifact audit

- Final acceptance PR #8 merged at a70f7d69117966f36d1d657a2db88418a4cf5a6b
  after all six Ubuntu checks passed. Main CI/publication verification began.
- Downloaded the actual release-test artifact and found only CTest files: upload-
  artifact v4 excluded the hidden .artifacts directory. Test execution passed but
  its promised integration logs/JUnit were absent. Enabled include-hidden-files
  explicitly for the narrowly scoped test and release artifact paths.
- This audit correction needs green PR and an actual artifact download check;
  do not mark artifact retention/publication complete until verified.

## 2026-12-10 — Completed handoff

- Artifact fix PR #9 merged at 3e8f4ec75135f12ee3360fa2c456384684685ff3 after
  all six gates passed. Downloaded corrected CI artifact 48451792090 and verified
  21 passing Python tests, 10 broker logs, 11 gateway logs and 10k benchmark JSON.
- Actual publication 48451845407 succeeded for green main a70f7d6. Workflow pulled
  and executed the image by digest. Downloaded source/registry manifests verify
  all checksums; OCI index contains runtime plus build-attestation manifest.
- Verified image: ghcr.io/moadabdou/can_mqtt_router@sha256:
  543470b838cacf1921c81a5dd3215f78e4b5d75bb5bd1986852c8e759e204790.
- All P0/P1 phases are complete. Added final acceptance/PR map and rollback guide;
  resume state now records completion instead of relying on chat history.
- Fresh-checkout 3 CTest + 21 Python acceptance passed; all six Ubuntu gates remain
  mandatory for this documentation PR. Later doc-only revisions republish normally.
- Removed our CAN interfaces, test brokers, Compose containers/networks and test
  image tags. Ignored reports and scratch checkout retained; tracked tree clean.

## 2026-12-10 — CI runtime maintenance

- Completed handoff PR #10 merged at e57d5d18bc302eb8d7b781dd2e86928d39b6ff35;
  its main CI passed. Final inspection reported deprecated Node 20 action runtime
  being forcibly upgraded by GitHub. Refreshed all five GitHub/Docker action pins
  to actual current stable releases and verified each action declares node24.
- Pins discovered from upstream release and commit metadata: checkout 7.0.1,
  upload-artifact 7.0.2, setup-buildx 4.4.1, login 4.8.0, build-push 7.4.0.
  Source runtime and tests are unchanged; actionlint passes. Require all six
  Ubuntu gates and actual publication with the refreshed actions before closing.
- Additional registry inspection parsed SLSA provenance and SPDX SBOM (96 packages)
  and pulled/ran the accepted image locally, independently of the publish runner.

## 2026-12-10 — Full v2/P2 completion authorized

- User requests remaining optional features and earlier validation gaps, explicitly
  correcting visual verification to Grafana dashboards. User confirms no physical
  CAN hardware/Windows VM exists: validate CachyOS and native Ubuntu KVM VM.
- Added durable REMAINING.md with monitoring, DBC/priority/tools, container/resource
  and VM phases. Earlier P0/P1 acceptance remains historical evidence.
- Added bounded HTTP /metrics thread, coherent counters/gauges, per-QoS latency
  histograms through 30 seconds, loss ratio and throughput. Native JSON now also
  reports loss percent and interval RX/TX rates. HTTP never writes under FIFO lock;
  slow clients have deadlines and do not block CAN RX or termination.
- PASS before final additive metric refinements: 23 Python + 3 CTest in native
  Release, ASan/UBSan and TSan; includes exact metrics/histograms, bad HTTP paths,
  slow-client delivery and shutdown. clang-tidy passes for new C code.
- Provisioning Prometheus/Grafana and real browser verification are in progress;
  do not merge monitoring until actual dashboard checks/screenshots and CI pass.

- Provisioned digest-pinned Prometheus 3.16.0 and Grafana 13.4.0, two versioned
  dashboards, read-only data-source provisioning and loopback-only UI ports.
- Added browser automation checking actual rendered canvases, populated panels,
  healthy/offline/recovered status, scrape/query health, queue saturation and
  accounting through a real broker outage. Screenshots/logs are retained as CI
  artifacts; an additional Grafana visual gate is being added to protected main.
- Browser installed and launched successfully on CachyOS. Initial full monitoring
  image/visual test build is in progress; no screenshot result is claimed yet.

- Local visual run passed healthy/outage/recovery checks with four real screenshots,
  no browser errors, target UP, confirmed reconnection and accounting intact.
  Manually inspected Overview/Resilience/recovery pixels. Visual review caught a
  high-loss stat incorrectly staying green because palette mode overrode thresholds;
  fixed the stat to threshold color mode and added a provisioning assertion.
- First seven-gate Ubuntu run passed, including actual Grafana Chromium checks.
  Re-running after the observed visual fix before merging the monitoring phase.
## 2026-12-10 — DBC, priority admission and named CAN tools

- Monitoring PR #12 merged at 53245f0e014caa55a9cf1edaf2971436bb6bdb9b after
  all seven Ubuntu gates passed. Actual browser artifacts include four PNGs;
  local visual inspection verifies ONLINE/OFFLINE/recovery, populated graphs,
  coherent outage accounting and corrected red high-loss threshold coloring.
- Added versioned vehicle DBC, python-can SocketCAN simulation, cantools encoding
  and a bounded-queue MQTT DBC consumer with signed temperature/unit handling.
  Gateway stays protocol-generic. Actual simulator → gateway → consumer test passes.
- Added opt-in priority overflow: admit a higher class by evicting the oldest
  lowest-class queued frame, preserve FIFO among survivors and append new frame.
  Priority class is independent of configured MQTT QoS. Drop/eviction accounting
  remains coherent; default remains drop-newest. Unit wraparound/config and real
  broker-absent critical-admission tests pass.
- Added pinned can-utils source/checksum installer and container build, actual
  cangen load and canplayer replay of a versioned standard .log trace. Host has
  no packaged can-utils, so builds are isolated under ignored .scratch/tools.
- PASS locally: 29 Python tests and 4 CTest cases. Generated hash-locked common
  and browser dependencies; verified installation with --require-hashes. Ubuntu
  and separate sanitizer gates must pass before merging this phase.

## 2026-12-10 — Production-container, resource and native VM validation

- DBC/priority/tools PR #13 merged at fe9e6d2a40cf290972c46f3846a79676efa59edc
  after all seven Ubuntu gates, including Grafana visuals, passed.
- Added a label-scoped Docker API backend so the common 29-test acceptance suite
  runs against actual non-root production gateway and Mosquitto containers in the
  CAN namespace. The transient test runner alone mounts Docker control; production
  services do not. Namespace/project ownership is checked before control/cleanup.
- PASS locally: full 29-test deployed suite and all nine 1/.5/.25 CPU x 128/64/32MiB
  profiles. Each profile completed 10,000 frames at 1kHz with zero gateway drops.
  Docker-applied quotas, memory usage, throttling, accounting and latencies recorded.
- Added signed dated Ubuntu snapshot metadata, integrity-pinned CA bootstrap,
  hash-verified Python locks and SOURCE_DATE_EPOCH. Snapshot payload 5xx errors
  prompted an exact-SHA256 mirror download helper: metadata/version/hash remain
  frozen; alternate package bytes must match the signed snapshot hash.
- Booted real Ubuntu 24.04.5 KVM guest from verified official cloud image SHA256
  04e8f2461a16a44e78a370284471f29616cdd9baf1893df25807b71f985b6c94.
  Installed matching 6.8.0-147-generic extra modules because vcan was initially
  absent. Native preflight and Release 29 Python/4 C tests pass.
- ASan guest run preserved zero loss but exposed 56.34ms QoS2 mean with queue
  growth (50ms target failed). Enable supported MOSQ_OPT_TCP_NODELAY to remove
  small-message TCP batching latency; keep the existing performance assertion.
  New-source sanitizer/native VM, frozen build and full CI checks remain pending.

- PASS actual Ubuntu KVM guest after TCP_NODELAY: all three Release/address/thread
  variants pass 29 Python tests, 4 CTest cases and real C CAN I/O. Strict 50ms
  target is unchanged; previous 56ms sanitizer failure retained for traceability.
- Frozen payload fallback was verified against exact SHA256 for packages whose
  snapshot download returned 5xx. A subsequent index failure was isolated to the
  unused multiverse component; restricted/multiverse removed from sources because
  all project inputs are in main/universe. Full container/CI rerun required.

## 2026-12-10 — Resume container CI portability fixes

- Resumed PR #14: seven Ubuntu gates passed, but container acceptance failed before
  execution because Docker's digest pull did not create the unpinned broker tag.
  Resolve the broker's exact Compose image reference and inspect its local ID.
- The same run exposed report permission failures: cap-dropped root cannot write
  CI-user-owned bind mounts. Run the transient test tool as the host UID/GID,
  adding only the Docker socket group; keep production container users unchanged.
  Place pytest cache beside writable reports and allow ARTIFACT_HOST_DIR override.
- PASS locally: repaired runner executes all 29 production-container tests; two
  clean gateway builds compare byte-for-byte (SHA256 c1fec96c83515a966572b2e0b03e28a8858d8ff676427a21d6f2570a8432dd00).
  Nine resource profiles are being repeated; updated Ubuntu CI remains pending.
  Requirements: EF-11, ENF-05/06, T08/T10. Existing VM reports remain preserved.

## 2026-12-10 — Full v2 acceptance reconciliation

- PR #14 merged at 5db3e5a9e9afb7099f5924018b7145b58ab95eb3 after all eight
  Ubuntu gates passed at 0fc0077 (run 48462579207). Downloaded and parsed actual
  native/deployed JUnit: 29 tests, no failures/errors/skips. All nine Ubuntu
  resource profiles receive/complete 10,000 frames with zero gateway/pre-RX loss;
  clean executable hashes match. Grafana artifact has four screenshots, PASS
  scrape/accounting/reconnection report and no browser errors.
- Resumed local deployed run also passes 29 tests and all nine profiles. Measured
  memory samples and CPU throttling are recorded separately from guarantees.
  Existing actual Ubuntu KVM XML confirms 4 CTest +29 Python passes in each
  Release/ASan+UBSan/TSan variant; guest reports and earlier failure remain intact.
- Inspected healthy/outage and new offline/recovered Grafana pixels. One saved
  CI chart appeared to exceed the inflight bound; a fresh isolated replay captured
  actual Grafana query responses and Prometheus history: inflight maximum 3, all
  checks pass and replay pixels show the correct range. No gateway-bound violation
  was reproduced. Strengthened the browser check from only the final sample to
  the maximum across the full five-minute scraped history, recording it with the
  configured limit in the report. This covers observed samples, not every event.
- Reconciled README, operations, acceptance/requirement map, ADRs, development plan
  and resume state with delivered P2 behavior and dated evidence. Physical CAN
  and Windows validation remain explicitly excluded. No new runtime behavior.
- PASS: Markdown relative links, whitespace, shell syntax and source syntax;
  full browser replay with historical-bound assertion. Final PR/main eight-gate
  validation and exact-revision publication are required before chat handoff.

## 2026-12-10 — Managed simulator Make commands

- Added simulator-run, simulator-stop and simulator-kill. Background traffic uses
  a regular Compose service so it appears in service listings and repeated starts
  do not create duplicate one-off containers. Default workload: 600,000 mixed-QoS
  frames at 1,000/s; SIMULATOR_COUNT/RATE can override it from Make.
- A dedicated Compose override keeps the foreground normal demo unchanged and
  includes monitoring definitions to avoid orphan warnings. Enable Docker init
  for signal forwarding: normal stop initially waited for PID 1's kill timeout;
  with init enabled SIGTERM stops Python promptly. Kill remains immediate SIGKILL.
- PASS locally against the running stack: actual traffic/accounting, immediate
  kill (137), restart with custom 60k/500 settings, identical container ID on
  repeated start, and prompt normal stop (143) with init. Gateway/broker/monitoring
  remain running. Compose resolution, Make dry runs and whitespace checks pass.
- Updated README and operations. Requirements: EF-10/11 (operator controls).
  Required Ubuntu PR checks remain pending before merge.

## 2026-12-23 — Project 06 report and executable README

The course collection, available after the v2 handoff, identifies mini-project
06 on p. 11 and the ten-page report outline in Annex B. Added the
[French paper](paper/router.pdf), [source and evidence](paper/README.md)
and a guided replay, illustrated architecture, admission example and saturation
chart. The three work areas follow the project specification. The live Google
Slides cover credits Ayoub EL HILALI, Ibrahim El Bouabdellaoui and Moad El
Abdellaoui. The earlier local exports use numbered speaker roles.

Replayed all five trace messages in a separate Compose project. Ran 27
subscriber-free virtual CAN stress trials using the validated runtime binary.
All three 80k/s trials were lossless. The three 100k/s trials filled the FIFO.
The paper separates these from the December 10 subscriber and resource tests.
Checked final counters and table calculations with the analysis script, built
the ten-page PDF twice, inspected rendered pages, and reviewed local GitHub-style
README layouts at 390 and 960 px. No gateway behavior changed. Revert the
documentation commit to restore the preceding guide.

The paper cover and README use the university and ENSAH logos embedded in
the live presentation. Rechecked the ten-page PDF and both README layouts.

### Monochrome two-column edition

Set the paper in Latin Modern with two-column text, full-width figures and
tables, and matching French and English abstracts. The original presentation
logo masks print in black. Verified ten A4 pages, no TeX box warnings and no
colour in the rendered pages. The GitHub guide retains its colour graphics.

Restored the original school colours and distinguished figure paths with
colour. All typeset text, labels and mathematics remain black on white.

### French project guide

The root README now opens in French and links to README.en.md. Both versions
use the JSON log field names in the accounting equation. Translated both
animations, the task diagram and the throughput chart. Kept the original
Grafana captures and executable examples. Checked local targets, anchors,
GIF frames and 390 px and 960 px layouts in both languages.

### Follow-up on the saturation estimate

Repeated the 80k/s and 100k/s settings and sampled the intermediate rates in
three shuffled rounds using the same gateway binary. All 15 final accounting
checks passed. One of the three new 80k/s runs dropped 7,939 frames. Archived
all runs, including the zero-loss 90k/s observation. The two campaigns must be
distinguished when interpreting the original rate plot.

### Scientific revision

Revised both abstracts, Figure 3, discussion and the French and English
READMEs to distinguish the initial 27 trials from the 15 follow-up runs.
Added related work on information age and end-to-end MQTT latency, a
queue recovery estimate and links to all twelve references. Rebuilt with
pdfLaTeX twice, inspected all ten pages, verified black text and internal
links, and ran the analysis script on all archived observations.

### README readability and live outage demo

Replaced the decorative banner with an architecture-first guide in French
and English. Added narrow-screen diagrams and a compact test index. Kept
the priority example expandable and replaced the original sweep chart with
a table covering both campaigns.

Recorded scripts/demo-recovery.py with asciinema on a private Compose bus
and broker. The GIF loops from the final frame for static readers. The raw
cast retains the original timing. A second run reproduced all output and
cleaned up its project. Both runs received 17 frames, completed 13 and
rejected four with an eight-slot FIFO. Checked links, command syntax and
local GitHub-style renderings at 360, 390, 768 and 960 px.

## 2026-12-23 — Bilingual README walkthrough

Expanded the French and English guides around the five-frame replay, real
Grafana captures, broker outage recording and paused-broker integration test.
Restored the priority animation inline and added a worked accounting example.
Checked local links, heading anchors, shell syntax, GIF frames and replay data.
Reviewed local GitHub-style renderings at 360, 390, 768 and 960 px. Replaced
the settings table with a list to avoid horizontal scrolling on phones.

## 2026-12-23 — Paper readability and figures

Reworked the ten-page article around a worked frame balance, publication
pseudocode, a combined latency table and plot, and the broker suspension
sequence. Figure 4 uses ordered states without a measured time axis.
Reviewed all rendered pages and corrected the timeline, column breaks and
figure spacing. The final two-pass build has ten A4 pages and no layout
warnings. Recomputed the archived statistics with analyze.py and checked
the plot values against all nine profiles and fifteen follow-up runs.
