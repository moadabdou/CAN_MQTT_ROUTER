#include "config.h"
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
static const char *env(const char *key, const char *fallback) {
    const char *s = getenv(key);
    return s ? s : fallback;
}
static bool number(const char *key, unsigned fallback, unsigned min, unsigned max, unsigned *out,
                   char *error, size_t size) {
    const char *s = getenv(key);
    if (!s) {
        *out = fallback;
        return true;
    }
    char *end;
    errno = 0;
    unsigned long n = strtoul(s, &end, 0);
    if (errno || *s < '0' || *s > '9' || *end || n < min || n > max) {
        snprintf(error, size, "Invalid %s: expected %u..%u", key, min, max);
        return false;
    }
    *out = (unsigned)n;
    return true;
}
bool config_load(Config *c, char *error, size_t size) {
    const char *policy = env("OVERFLOW_POLICY", "drop-newest");
    if (strcmp(policy, "drop-newest") && strcmp(policy, "priority")) {
        snprintf(error, size, "Invalid OVERFLOW_POLICY: drop-newest or priority");
        return false;
    }
    c->priority_overflow = !strcmp(policy, "priority");
    c->metrics_bind = env("METRICS_BIND", "127.0.0.1");
    c->can_interface = env("CAN_INTERFACE", "vcan0");
    c->mqtt_host = env("MQTT_HOST", "127.0.0.1");
    c->client_id = env("MQTT_CLIENT_ID", "can-mqtt-gateway");
    if (!*c->can_interface || strlen(c->can_interface) > 15 || !*c->mqtt_host || !*c->client_id ||
        strlen(c->client_id) > 128) {
        snprintf(error, size, "Invalid interface, host or client identity");
        return false;
    }
#define NUM(key, field, def, min, max)                                                             \
    if (!number(key, def, min, max, &c->field, error, size))                                       \
    return false
    NUM("METRICS_PORT", metrics_port, 0, 0, 65535);
    NUM("MQTT_PORT", mqtt_port, 1883, 1, 65535);
    NUM("BUFFER_CAPACITY", capacity, 1024, 1, 1048576);
    NUM("MAX_INFLIGHT", max_inflight, 32, 1, 32);
    NUM("DRAIN_TIMEOUT_MS", drain_ms, 5000, 0, 60000);
    NUM("MQTT_KEEPALIVE", keepalive, 10, 5, 3600);
    NUM("QOS_CRITICAL_MAX", critical_max, 0xFF, 0, 0x1FFFFFFF);
    NUM("QOS_IMPORTANT_MAX", important_max, 0x3FF, 0, 0x1FFFFFFF);
    NUM("QOS_CRITICAL", qos_critical, 2, 0, 2);
    NUM("QOS_IMPORTANT", qos_important, 1, 0, 2);
    NUM("QOS_NORMAL", qos_normal, 0, 0, 2);
#undef NUM
    if (c->critical_max > c->important_max) {
        snprintf(error, size, "QoS range limits must be ordered");
        return false;
    }
    return true;
}
int config_qos(const Config *c, uint32_t id) {
    return (int)(id <= c->critical_max    ? c->qos_critical
                 : id <= c->important_max ? c->qos_important
                                          : c->qos_normal);
}

unsigned config_priority(const Config *c, uint32_t id) {
    return id <= c->critical_max ? 2U : id <= c->important_max ? 1U : 0U;
}
