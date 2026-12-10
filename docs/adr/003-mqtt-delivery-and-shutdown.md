# ADR 003 — Delivery guarantees, status and bounded shutdown

Status: accepted for P0/P1.

Classical CAN standard/extended identifiers are uppercase hex with 3/8 digits.
Data is uppercase hex; payload JSON includes id, extended, dlc and data only.
Data topics are `can/{id}/data` and are never retained. Default QoS is 2 for IDs
0x000–0x0FF, 1 for 0x100–0x3FF, and 0 for higher IDs. Ranges/classes are
configurable; the FIFO itself is ordered by reception, not by QoS.

Completion means local-send callback at QoS 0, PUBACK at QoS 1 and PUBCOMP at
QoS 2. Latency uses CLOCK_MONOTONIC from RX to that completion. Neither MQTT QoS
nor persistent broker sessions prevent CAN/kernel/FIFO drops or provide durable
application storage. QoS 1 may duplicate. Different QoS handshakes can yield a
subscriber delivery order different from application submission order.

A stable configured client ID and clean_session=false permit live reconnect
recovery. Use a unique ID per gateway instance; concurrent identical IDs disconnect
each other. Status is retained on can/gateway/status: online after connection,
Last Will offline after unexpected loss, and confirmed offline on orderly exit
when the drain deadline allows it. Normal data is not replayed from retained state.

Signals request shutdown. Main stops RX, joins its bounded-poll thread, closes the
FIFO and drains queue/local/in-flight work up to DRAIN_TIMEOUT_MS. It attempts
QoS 1 offline status within that same budget, stops the network thread, and
classifies remaining frames as abandoned. Final accounting has pending=0.
A SIGKILL cannot drain or write a final report. No disk durability is promised
across process crash, host power loss or broker restart without broker persistence.

Connection failures retry with exponential 1–30 second backoff. Backoff sleep is
interruptible in 20ms slices. Hostname resolution and OS scheduling may add delay;
validated shutdown timing uses local/Compose DNS and responsive system services.
