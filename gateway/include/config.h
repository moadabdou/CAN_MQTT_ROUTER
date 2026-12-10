#ifndef GATEWAY_CONFIG_H
#define GATEWAY_CONFIG_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef struct {
    const char *can_interface, *mqtt_host, *client_id, *metrics_bind;
    bool priority_overflow;
    unsigned metrics_port;
    unsigned mqtt_port, capacity, max_inflight, drain_ms, keepalive;
    unsigned critical_max, important_max, qos_critical, qos_important, qos_normal;
} Config;
bool config_load(Config *c, char *error, size_t size);
unsigned config_priority(const Config *c, uint32_t id);
int config_qos(const Config *c, uint32_t id);
#endif
