# ADR 001 — Bounded concurrency and coherent accounting

Status: accepted for P0/P1.

RX, application TX, libmosquitto network I/O and asynchronous logging have separate
execution paths. The application drives libmosquitto's loop in a dedicated
thread with explicit retry: Ubuntu's 2.0 library exposed an initial-refusal
behavior difference from the host's 2.1 library-owned loop thread.

The FIFO mutex protects queue operations and all data/accounting state. RX takes
it briefly to accept or drop a decoded frame. TX moves one frame to local pending
under this mutex, then releases it before any MQTT call. Snapshots atomically
observe `received = completed + dropped + queue + local_pending + data_inflight`.
RTR/error/invalid frames and kernel queue loss are separate counters.

A separate publication mutex serializes asynchronous publish and MID registration
with callbacks. The lock order is publication mutex → FIFO mutex; RX never takes
the publication mutex. The client is marked threaded, preventing synchronous
QoS 0 completion from re-entering a locked publication operation.

At most 32 accepted publications exist, including online/offline control messages.
FIFO capacity defaults to 1024 and full queues reject newest frames. No priority
reordering occurs. One additional local pending data frame may exist. Accepted
messages belong to libmosquitto until completion or process shutdown; application
code does not blindly duplicate them during reconnection.

The logger has a separate 64-entry, 2048-byte-record queue. Its writer uses a
nonblocking output descriptor and counts queue/output rejection; a blocked pipe
cannot hold up RX or shutdown. Metrics are snapshots once per second, not one
log record per data frame. Formatting is bounded; filesystem writes happen outside
the FIFO mutex. Kernel/disk scheduling is not a hard real-time guarantee.

Tests cover 100k concurrent FIFO messages, sanitizer integration, frozen-broker
bounds, exact accounting, 100k blocked-output log records and bounded drain.
