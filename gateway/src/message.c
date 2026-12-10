#include "message.h"
#include <stdio.h>
#include <time.h>
uint64_t monotonic_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000000ULL + (uint64_t)ts.tv_nsec;
}
bool message_encode(const CANMessage *m, char *topic, size_t topic_size, char *json,
                    size_t json_size) {
    if (!m || !topic || !json || m->dlc > 8 || m->id > (m->is_extended ? 0x1FFFFFFFU : 0x7FFU))
        return false;
    char id[9], data[17];
    snprintf(id, sizeof id, m->is_extended ? "%08X" : "%03X", m->id);
    for (unsigned i = 0; i < m->dlc; ++i)
        snprintf(data + i * 2, 3, "%02X", m->data[i]);
    data[m->dlc * 2] = '\0';
    int t = snprintf(topic, topic_size, "can/%s/data", id);
    int j = snprintf(json, json_size, "{\"id\":\"%s\",\"extended\":%s,\"dlc\":%u,\"data\":\"%s\"}",
                     id, m->is_extended ? "true" : "false", m->dlc, data);
    return t >= 0 && (size_t)t < topic_size && j >= 0 && (size_t)j < json_size;
}
