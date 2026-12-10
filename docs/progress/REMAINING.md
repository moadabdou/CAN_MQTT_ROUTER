# v2 remaining scope — active

User now requests all remaining scope, including visual Grafana dashboard verification.
User confirmed: validate CachyOS + native Ubuntu VM; no physical CAN hardware or
Windows-hosted VM is available. Do not claim those environments were tested.

1. COMPLETE — PR #12 merged, seven gates and actual screenshots verified.
   feat/prometheus-grafana: C HTTP exporter, histograms/rates/loss, provisioned
   Prometheus + Grafana, metric tests, browser assertions/screenshots, Ubuntu CI.
2. feat/dbc-priority-tools: python-can/cantools DBC encode/decode, cangen/canplayer,
   versioned standard traces, configurable priority overflow preserving FIFO order.
3. test/compose-resources: full deployed fault/load suite; CPU 1/.5/.25 and RAM
   128/64/32MiB measured matrix; native Ubuntu KVM VM verification; dependency lock.
4. docs/v2-complete: reconcile requirement map/docs, actual screenshots/evidence,
   green protected PRs, final main CI/publication and cleanup.

Keep updating DEVELOPMENT_LOG.md and STATE.md at phase commits/merges. Working
artifacts stay in ignored .artifacts/.scratch/.venv/build*/. All changes go through
PRs and required Ubuntu checks. Keep running until scope is complete.
