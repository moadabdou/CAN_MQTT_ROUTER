# ADR 002 — Linux CAN namespace and reproducible deployment

Status: accepted for P0/P1.

A dedicated can-bus container creates vcan0 with NET_ADMIN. Gateway, simulator
and smoke test join its network namespace; the broker remains on the Compose
network and is resolved by service name. Host kernel modules are checked by a
real SocketCAN send/receive preflight. Container images cannot supply a missing
host CAN kernel implementation.

Gateway runs as UID/GID 10001 with all capabilities dropped, a read-only root
filesystem and no-new-privileges. Broker runs as its mosquitto user. No permanent
privileged container or public broker port is required. The broker configuration
is for this isolated local lab and permits anonymous traffic; it is not a remote
multi-tenant broker configuration.

Health checks establish broker and CAN readiness. The smoke test additionally
waits for MQTT SUBACK and retained gateway online status before injecting traffic.
Recreating can-bus requires recreating namespace-sharing containers; retaining an
old gateway leaves it in the previous namespace. Stop the demo with `make down`.
Tests use unique Compose project names and always collect logs and tear down.

Ubuntu and broker base images are pinned by digest, top-level apt packages by
version, Python test dependencies by version, and actions by commit SHA. Compiler
stages are omitted from the runtime image. Ubuntu transitive dependencies receive
signed archive updates; rebuilds are reproducible in source/configuration but
are not promised byte-identical. The published image digest is the immutable
artifact to use for exact deployment and rollback. Update pins through a green PR.
