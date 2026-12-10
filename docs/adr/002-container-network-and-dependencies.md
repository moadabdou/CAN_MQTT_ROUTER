# ADR 002 — Linux CAN namespace and reproducible deployment

Status: accepted; dependency freezing and deployed acceptance extended for full v2.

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

Ubuntu, broker and monitoring images are pinned by digest, APT uses signed dated
snapshot metadata, Python dependencies have full hash locks, and actions use
commit SHAs. CA bootstrap and can-utils archives have SHA256 integrity pins.
Alternate package mirrors are accepted only for exact payload hashes from the
signed snapshot; versions do not float. Installed package manifests are retained.
Compiler stages are omitted from the runtime image. Two clean build directories
must produce identical gateway executable bytes on the tested platform; full OCI
image byte identity is not claimed. Use the published image digest for exact
artifact deployment/rollback. Update snapshot and pins through a green PR.

The deployed acceptance runner alone mounts Docker control. It uses host UID/GID
for writable reports and adds the socket's group, with capabilities dropped.
Containers created through the Docker API carry an isolated project label;
namespace identity and labels are checked before control/removal. Production
broker/gateway services never mount Docker control. Gateway resource profiles
apply actual CPU and RAM/swap limits; the broker and test runner stay unconstrained.
