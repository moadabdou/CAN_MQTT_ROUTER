#include "buffer.h"
#include "can_receiver.h"
#include "config.h"
#include "logger.h"
#include "metrics_http.h"
#include <errno.h>
#include <inttypes.h>
#include <mosquitto.h>
#include <signal.h>
#include <stdarg.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

enum { LATENCY_BUCKETS = 12 };
typedef struct {
    bool used, status;
    int mid, qos;
    uint64_t received_ns;
} Flight;
typedef struct {
    Config cfg;
    Buffer buffer;
    Logger logger;
    MetricsHTTP metrics;
    uint64_t started_ns, last_snapshot_ns, last_received, last_completed;
    struct mosquitto *mqtt;
    pthread_mutex_t publication_mutex;
    pthread_t rx_thread, network_thread;
    atomic_bool stop_rx, rx_failed, stop_network;
    int can_fd;
    /* All state below is protected by buffer.mutex. No I/O under that lock. */
    bool online, status_due, local_pending, offline_confirmed;
    unsigned active, data_active, max_active;
    uint64_t received, completed, dropped, fifo_dropped, abandoned, priority_evicted;
    uint64_t ignored_rtr, ignored_error, invalid, kernel_dropped, connections;
    uint64_t qos_count[3], qos_latency_ns[3], latency_buckets[3][LATENCY_BUCKETS];
    Flight flights[32]; /* publication_mutex serializes publish and MID lookup */
} Gateway;
static const double latency_bounds[LATENCY_BUCKETS] = {.001, .005, .01, .025, .05, .1,
                                                       .25,  .5,   1,   5,    10,  30};
static volatile sig_atomic_t interrupted;
static void stop_signal(int signo) {
    (void)signo;
    interrupted = 1;
}
static void state_lock(Gateway *g) { pthread_mutex_lock(&g->buffer.mutex); }
static void state_unlock(Gateway *g) { pthread_mutex_unlock(&g->buffer.mutex); }
static uint64_t pending_locked(Gateway *g) {
    return g->buffer.count + (unsigned)g->local_pending + g->data_active;
}
static void wake_locked(Gateway *g) { pthread_cond_broadcast(&g->buffer.not_empty); }
static void on_connect(struct mosquitto *m, void *obj, int rc) {
    (void)m;
    Gateway *g = obj;
    state_lock(g);
    g->online = rc == 0;
    if (g->online) {
        ++g->connections;
        g->status_due = true;
    }
    wake_locked(g);
    state_unlock(g);
}
static void on_disconnect(struct mosquitto *m, void *obj, int rc) {
    (void)m;
    (void)rc;
    Gateway *g = obj;
    state_lock(g);
    g->online = false;
    wake_locked(g);
    state_unlock(g);
}
static void on_publish(struct mosquitto *m, void *obj, int mid) {
    (void)m;
    Gateway *g = obj;
    pthread_mutex_lock(&g->publication_mutex);
    for (unsigned i = 0; i < 32; ++i) {
        Flight *f = &g->flights[i];
        if (!f->used || f->mid != mid)
            continue;
        state_lock(g);
        if (f->status) {
            if (f->qos == -1)
                g->offline_confirmed = true;
        } else {
            ++g->completed;
            --g->data_active;
            ++g->qos_count[f->qos];
            uint64_t latency = monotonic_ns() - f->received_ns;
            g->qos_latency_ns[f->qos] += latency;
            for (unsigned bucket = 0; bucket < LATENCY_BUCKETS; ++bucket)
                if ((double)latency / 1e9 <= latency_bounds[bucket])
                    ++g->latency_buckets[f->qos][bucket];
        }
        --g->active;
        f->used = false;
        wake_locked(g);
        state_unlock(g);
        break;
    }
    pthread_mutex_unlock(&g->publication_mutex);
}
/* Publish outside FIFO lock. Callback registration is serialized separately. */
static bool submit(Gateway *g, const CANMessage *message, const char *status) {
    char topic[32], json[160];
    int qos = status ? 1 : config_qos(&g->cfg, message->id);
    if (!status && !message_encode(message, topic, sizeof topic, json, sizeof json))
        return false;
    pthread_mutex_lock(&g->publication_mutex);
    state_lock(g);
    bool ready = g->online && g->active < g->cfg.max_inflight;
    state_unlock(g);
    if (!ready) {
        pthread_mutex_unlock(&g->publication_mutex);
        return false;
    }
    Flight *slot = NULL;
    for (unsigned i = 0; i < 32; ++i)
        if (!g->flights[i].used) {
            slot = &g->flights[i];
            break;
        }
    if (!slot) {
        pthread_mutex_unlock(&g->publication_mutex);
        return false;
    }
    int mid;
    int rc = mosquitto_publish(g->mqtt, &mid, status ? "can/gateway/status" : topic,
                               (int)strlen(status ? status : json), status ? status : json, qos,
                               status != NULL);
    if (rc == MOSQ_ERR_SUCCESS) {
        *slot = (Flight){.used = true,
                         .status = status != NULL,
                         .mid = mid,
                         .qos = status && !strcmp(status, "offline") ? -1 : qos,
                         .received_ns = message ? message->received_ns : 0};
        state_lock(g);
        ++g->active;
        if (g->active > g->max_active)
            g->max_active = g->active;
        if (!status) {
            ++g->data_active;
            g->local_pending = false;
        }
        state_unlock(g);
    }
    pthread_mutex_unlock(&g->publication_mutex);
    return rc == MOSQ_ERR_SUCCESS;
}
/* Own the retry loop: libmosquitto 2.0 loop_start can exit on initial failure.
 * This thread alone drives network I/O; threaded_set keeps publish asynchronous.
 * Sleep in short slices so offline shutdown never waits for the backoff. */
static void *network_loop(void *arg) {
    Gateway *g = arg;
    unsigned backoff = 1;
    while (!atomic_load(&g->stop_network)) {
        int rc = mosquitto_loop(g->mqtt, 50, 1);
        if (rc == MOSQ_ERR_SUCCESS) {
            state_lock(g);
            if (g->online)
                backoff = 1;
            state_unlock(g);
            continue;
        }
        state_lock(g);
        g->online = false;
        wake_locked(g);
        state_unlock(g);
        uint64_t until = monotonic_ns() + (uint64_t)backoff * 1000000000ULL;
        while (!atomic_load(&g->stop_network) && monotonic_ns() < until) {
            struct timespec pause = {.tv_nsec = 20000000};
            nanosleep(&pause, NULL);
        }
        if (atomic_load(&g->stop_network))
            break;
        mosquitto_reconnect_async(g->mqtt);
        if (backoff < 30)
            backoff = backoff > 15 ? 30 : backoff * 2;
    }
    mosquitto_loop_write(g->mqtt, 1);
    return NULL;
}
static void stop_network(Gateway *g) {
    mosquitto_disconnect(g->mqtt);
    atomic_store(&g->stop_network, true);
    pthread_join(g->network_thread, NULL);
}
static void *receive_can(void *arg) {
    Gateway *g = arg;
    unsigned previous = 0;
    while (!atomic_load(&g->stop_rx)) {
        struct can_frame frame;
        unsigned kernel_drops;
        int result = can_read(g->can_fd, &frame, &previous, &kernel_drops);
        if (result < 0) {
            atomic_store(&g->rx_failed, true);
            break;
        }
        if (!result)
            continue;
        CANMessage m;
        CANResult decoded = can_decode(&frame, sizeof frame, &m);
        state_lock(g);
        g->kernel_dropped += kernel_drops;
        if (decoded == CAN_VALID) {
            m.priority = (uint8_t)config_priority(&g->cfg, m.id);
            ++g->received;
            BufferPushResult offered = buffer_offer_locked(&g->buffer, &m);
            if (offered != BUFFER_ENQUEUED) {
                ++g->dropped;
                ++g->fifo_dropped;
                if (offered == BUFFER_REPLACED)
                    ++g->priority_evicted;
            }
        } else if (decoded == CAN_IGNORED_RTR)
            ++g->ignored_rtr;
        else if (decoded == CAN_IGNORED_ERROR)
            ++g->ignored_error;
        else
            ++g->invalid;
        state_unlock(g);
    }
    return NULL;
}
static bool metric_append(char *out, size_t cap, size_t *used, const char *fmt, ...) {
    va_list args;
    va_start(args, fmt);
    int n = vsnprintf(out + *used, cap - *used, fmt, args);
    va_end(args);
    if (n < 0 || (size_t)n >= cap - *used)
        return false;
    *used += (size_t)n;
    return true;
}
static size_t render_metrics(void *context, char *out, size_t capacity) {
    Gateway *g = context;
    /* Formatting is bounded; I/O happens only after releasing this mutex. */
    size_t used = 0;
    bool ok = true;
    state_lock(g);
#define METRIC(name, type, help, value)                                                            \
    ok = ok && metric_append(out, capacity, &used,                                                 \
                             "# HELP can_mqtt_" name " " help "\n# TYPE can_mqtt_" name " " type   \
                             "\ncan_mqtt_" name " %.17g\n",                                        \
                             (double)(value))
    uint64_t pending = pending_locked(g);
    double uptime = (double)(monotonic_ns() - g->started_ns) / 1e9;
    METRIC("received_total", "counter", "Valid CAN frames received", g->received);
    METRIC("completed_total", "counter", "Completed data publications", g->completed);
    METRIC("dropped_total", "counter", "Dropped and abandoned data frames", g->dropped);
    METRIC("fifo_dropped_total", "counter", "Frames lost to queue overflow", g->fifo_dropped);
    METRIC("priority_evicted_total", "counter", "Lower-priority queued frames evicted",
           g->priority_evicted);
    METRIC("abandoned_total", "counter", "Frames abandoned at shutdown", g->abandoned);
    METRIC("pending", "gauge", "Queued local and inflight data frames", pending);
    METRIC("queue_depth", "gauge", "Current FIFO occupancy", g->buffer.count);
    METRIC("queue_capacity", "gauge", "Configured FIFO capacity", g->buffer.capacity);
    METRIC("queue_high_water", "gauge", "Maximum FIFO occupancy", g->buffer.high_water);
    METRIC("inflight", "gauge", "All inflight publications including status", g->active);
    METRIC("inflight_limit", "gauge", "Configured publication bound", g->cfg.max_inflight);
    METRIC("local_pending", "gauge", "Locally held data frame", g->local_pending);
    METRIC("online", "gauge", "MQTT connection online", g->online);
    METRIC("connections_total", "counter", "Successful MQTT connections", g->connections);
    METRIC("reconnections_total", "counter", "Successful MQTT reconnections",
           g->connections ? g->connections - 1 : 0);
    METRIC("ignored_rtr_total", "counter", "Ignored RTR frames", g->ignored_rtr);
    METRIC("ignored_error_total", "counter", "Ignored CAN error frames", g->ignored_error);
    METRIC("invalid_total", "counter", "Invalid CAN frames", g->invalid);
    METRIC("kernel_dropped_total", "counter", "Observed kernel RX queue drops", g->kernel_dropped);
    METRIC("log_dropped_total", "counter", "Rejected log records", atomic_load(&g->logger.dropped));
    METRIC("accounting_ok", "gauge", "Accounting invariant holds",
           g->received == g->completed + g->dropped + pending);
    METRIC("loss_ratio", "gauge", "Gateway loss fraction since startup",
           g->received ? (double)g->dropped / (double)g->received : 0);
    METRIC("received_rate_per_second", "gauge", "Mean valid RX rate since startup",
           uptime > 0 ? (double)g->received / uptime : 0);
    METRIC("uptime_seconds", "gauge", "Process monotonic uptime", uptime);
#undef METRIC
    ok = ok &&
         metric_append(
             out, capacity, &used,
             "# HELP can_mqtt_publication_latency_seconds RX to completion; QoS0 is local send\n"
             "# TYPE can_mqtt_publication_latency_seconds histogram\n");
    for (unsigned qos = 0; qos < 3; ++qos) {
        for (unsigned bucket = 0; bucket < LATENCY_BUCKETS; ++bucket)
            ok = ok &&
                 metric_append(
                     out, capacity, &used,
                     "can_mqtt_publication_latency_seconds_bucket{qos=\"%u\",le=\"%g\"} %" PRIu64
                     "\n",
                     qos, latency_bounds[bucket], g->latency_buckets[qos][bucket]);
        ok = ok &&
             metric_append(
                 out, capacity, &used,
                 "can_mqtt_publication_latency_seconds_bucket{qos=\"%u\",le=\"+Inf\"} %" PRIu64 "\n"
                 "can_mqtt_publication_latency_seconds_sum{qos=\"%u\"} %.9f\n"
                 "can_mqtt_publication_latency_seconds_count{qos=\"%u\"} %" PRIu64 "\n",
                 qos, g->qos_count[qos], qos, (double)g->qos_latency_ns[qos] / 1e9, qos,
                 g->qos_count[qos]);
    }
    state_unlock(g);
    return ok ? used : 0;
}
static void snapshot(Gateway *g, bool final) {
    char line[2048];
    state_lock(g);
    uint64_t pending = pending_locked(g);
    uint64_t now = monotonic_ns();
    double interval = (double)(now - g->last_snapshot_ns) / 1e9;
    double rx_rate = interval > 0 ? (double)(g->received - g->last_received) / interval : 0;
    double tx_rate = interval > 0 ? (double)(g->completed - g->last_completed) / interval : 0;
    g->last_snapshot_ns = now;
    g->last_received = g->received;
    g->last_completed = g->completed;
    snprintf(
        line, sizeof line,
        "{\"type\":\"%s\",\"received\":%" PRIu64 ",\"completed\":%" PRIu64 ",\"dropped\":%" PRIu64
        ",\"pending\":%" PRIu64 ",\"fifo_dropped\":%" PRIu64 ",\"priority_evicted\":%" PRIu64
        ",\"abandoned\":%" PRIu64 ",\"queue\":%zu,\"queue_high_water\":%zu"
        ",\"local_pending\":%u,\"inflight\":%u,\"max_inflight\":%u"
        ",\"ignored_rtr\":%" PRIu64 ",\"ignored_error\":%" PRIu64 ",\"invalid\":%" PRIu64
        ",\"kernel_dropped\":%" PRIu64 ",\"connections\":%" PRIu64 ",\"online\":%s,\"invariant\":%s"
        ",\"loss_percent\":%.6f,\"received_rate_per_second\":%.6f,\"completed_rate_per_second\":%."
        "6f"
        ",\"qos_completed\":[%" PRIu64 ",%" PRIu64 ",%" PRIu64 "]"
        ",\"latency_mean_ms\":[%.6f,%.6f,%.6f],\"log_dropped\":%" PRIuFAST64 "}",
        final ? "summary" : "metrics", g->received, g->completed, g->dropped, pending,
        g->fifo_dropped, g->priority_evicted, g->abandoned, g->buffer.count, g->buffer.high_water,
        (unsigned)g->local_pending, g->data_active, g->max_active, g->ignored_rtr, g->ignored_error,
        g->invalid, g->kernel_dropped, g->connections, g->online ? "true" : "false",
        g->received == g->completed + g->dropped + pending ? "true" : "false",
        g->received ? 100.0 * (double)g->dropped / (double)g->received : 0, rx_rate, tx_rate,
        g->qos_count[0], g->qos_count[1], g->qos_count[2],
        g->qos_count[0] ? (double)g->qos_latency_ns[0] / (double)g->qos_count[0] / 1e6 : 0,
        g->qos_count[1] ? (double)g->qos_latency_ns[1] / (double)g->qos_count[1] / 1e6 : 0,
        g->qos_count[2] ? (double)g->qos_latency_ns[2] / (double)g->qos_count[2] / 1e6 : 0,
        atomic_load(&g->logger.dropped));
    state_unlock(g);
    logger_put(&g->logger, line);
}
static void wait_for_work(Gateway *g) {
    struct timespec deadline;
    clock_gettime(CLOCK_REALTIME, &deadline);
    deadline.tv_nsec += 20000000;
    if (deadline.tv_nsec >= 1000000000) {
        ++deadline.tv_sec;
        deadline.tv_nsec -= 1000000000;
    }
    state_lock(g);
    pthread_cond_timedwait(&g->buffer.not_empty, &g->buffer.mutex, &deadline);
    state_unlock(g);
}
int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--help")) {
        puts("CAN -> MQTT gateway. Configure via environment; see README.md. SIGTERM/SIGINT drains "
             "within DRAIN_TIMEOUT_MS.");
        return 0;
    }
    if (argc != 1) {
        fprintf(stderr, "Unknown argument; use --help\n");
        return 2;
    }
    Gateway g = {0};
    char error[160];
    g.started_ns = monotonic_ns();
    g.last_snapshot_ns = g.started_ns;
    atomic_init(&g.stop_rx, false);
    atomic_init(&g.rx_failed, false);
    atomic_init(&g.stop_network, false);
    if (!config_load(&g.cfg, error, sizeof error)) {
        fprintf(stderr, "%s\n", error);
        return 2;
    }
    g.can_fd = can_open(g.cfg.can_interface);
    if (g.can_fd < 0) {
        perror("SocketCAN open");
        return 1;
    }
    if (!buffer_init(&g.buffer, g.cfg.capacity)) {
        close(g.can_fd);
        return 1;
    }
    g.buffer.priority_overflow = g.cfg.priority_overflow;
    if (pthread_mutex_init(&g.publication_mutex, NULL)) {
        buffer_destroy(&g.buffer);
        close(g.can_fd);
        return 1;
    }
    if (!logger_init(&g.logger, STDOUT_FILENO)) {
        pthread_mutex_destroy(&g.publication_mutex);
        buffer_destroy(&g.buffer);
        close(g.can_fd);
        return 1;
    }
    if (!metrics_start(&g.metrics, g.cfg.metrics_bind, g.cfg.metrics_port, render_metrics, &g)) {
        fprintf(stderr, "Metrics HTTP bind/start failed\n");
        goto fail_logger;
    }
    struct sigaction action = {0};
    action.sa_handler = stop_signal;
    sigemptyset(&action.sa_mask);
    sigaction(SIGINT, &action, NULL);
    sigaction(SIGTERM, &action, NULL);
    signal(SIGPIPE, SIG_IGN);
    if (mosquitto_lib_init() != MOSQ_ERR_SUCCESS)
        goto fail_logger;
    g.mqtt = mosquitto_new(g.cfg.client_id, false, &g);
    if (!g.mqtt)
        goto fail_library;
    mosquitto_connect_callback_set(g.mqtt, on_connect);
    mosquitto_disconnect_callback_set(g.mqtt, on_disconnect);
    mosquitto_publish_callback_set(g.mqtt, on_publish);
    if (mosquitto_will_set(g.mqtt, "can/gateway/status", 7, "offline", 1, true) ||
        mosquitto_threaded_set(g.mqtt, true) ||
        mosquitto_int_option(g.mqtt, MOSQ_OPT_TCP_NODELAY, 1) ||
        mosquitto_int_option(g.mqtt, MOSQ_OPT_SEND_MAXIMUM, g.cfg.max_inflight))
        goto fail_mqtt;
    int rc = mosquitto_connect_async(g.mqtt, g.cfg.mqtt_host, (int)g.cfg.mqtt_port,
                                     (int)g.cfg.keepalive);
    if (rc != MOSQ_ERR_SUCCESS && rc != MOSQ_ERR_ERRNO && rc != MOSQ_ERR_EAI)
        goto fail_mqtt;
    if (pthread_create(&g.network_thread, NULL, network_loop, &g))
        goto fail_mqtt;
    if (pthread_create(&g.rx_thread, NULL, receive_can, &g)) {
        stop_network(&g);
        goto fail_mqtt;
    }
    bool draining = false, offline_sent = false;
    uint64_t deadline = 0, next_snapshot = 0;
    CANMessage local = {0};
    for (;;) {
        uint64_t now = monotonic_ns();
        if (!draining && (interrupted || atomic_load(&g.rx_failed))) {
            atomic_store(&g.stop_rx, true);
            pthread_join(g.rx_thread, NULL);
            buffer_close(&g.buffer);
            draining = true;
            deadline = monotonic_ns() + (uint64_t)g.cfg.drain_ms * 1000000ULL;
        }
        if (now >= next_snapshot) {
            snapshot(&g, false);
            next_snapshot = now + 1000000000ULL;
        }
        state_lock(&g);
        bool online = g.online, status_due = g.status_due;
        uint64_t pending = pending_locked(&g);
        bool offline_confirmed = g.offline_confirmed;
        bool has_local = g.local_pending;
        bool can_pop = online && g.active < g.cfg.max_inflight && !has_local;
        if (can_pop && g.buffer.count && !(draining && !pending)) {
            buffer_pop_locked(&g.buffer, &local);
            g.local_pending = true;
            has_local = true;
        }
        state_unlock(&g);
        if (draining && (now >= deadline || (!pending && offline_confirmed)))
            break;
        if (draining && !pending) {
            if (online && !offline_sent)
                offline_sent = submit(&g, NULL, "offline");
        } else if (online && status_due) {
            state_lock(&g);
            g.status_due = false;
            state_unlock(&g);
            if (!submit(&g, NULL, "online")) {
                state_lock(&g);
                g.status_due = true;
                state_unlock(&g);
            }
        } else if (has_local && online) {
            if (submit(&g, &local, NULL))
                continue;
        }
        wait_for_work(&g);
    }
    /* Stop callbacks before classifying all remaining accepted frames as abandoned. */
    stop_network(&g);
    state_lock(&g);
    uint64_t remaining = pending_locked(&g);
    g.dropped += remaining;
    g.abandoned += remaining;
    g.buffer.count = 0;
    g.local_pending = false;
    g.data_active = 0;
    g.active = 0;
    g.online = false;
    state_unlock(&g);
    snapshot(&g, true);
    mosquitto_destroy(g.mqtt);
    mosquitto_lib_cleanup();
    metrics_stop(&g.metrics);
    logger_close(&g.logger);
    pthread_mutex_destroy(&g.publication_mutex);
    buffer_destroy(&g.buffer);
    close(g.can_fd);
    return atomic_load(&g.rx_failed) ? 1 : 0;
fail_mqtt:
    mosquitto_destroy(g.mqtt);
fail_library:
    mosquitto_lib_cleanup();
fail_logger:
    logger_put(&g.logger, "{\"type\":\"error\",\"message\":\"MQTT initialization failed\"}");
    metrics_stop(&g.metrics);
    logger_close(&g.logger);
    pthread_mutex_destroy(&g.publication_mutex);
    buffer_destroy(&g.buffer);
    close(g.can_fd);
    return 1;
}
