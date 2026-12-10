#ifndef GATEWAY_MESSAGE_H
#define GATEWAY_MESSAGE_H
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
typedef struct {
    uint32_t id;
    uint8_t dlc, data[8];
    bool is_extended;
    uint8_t priority;
    uint64_t received_ns;
} CANMessage;
/* Returns false for invalid input or insufficient output capacity. */
bool message_encode(const CANMessage *m, char *topic, size_t topic_size, char *json,
                    size_t json_size);
uint64_t monotonic_ns(void);
#endif
