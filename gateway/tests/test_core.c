#include "buffer.h"
#include "config.h"
#include <sched.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
/* Checks stay active in Release builds. */
#define CHECK(x)                                                                                   \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x);                                \
            exit(1);                                                                               \
        }                                                                                          \
    } while (0)
static void *producer(void *arg) {
    Buffer *b = arg;
    for (uint32_t i = 0; i < 100000; ++i) {
        CANMessage m = {.id = i, .dlc = 8, .received_ns = i};
        memset(m.data, (int)(i % 256), 8);
        while (!buffer_try_push(b, &m))
            sched_yield();
    }
    buffer_close(b);
    return NULL;
}
static void *consumer(void *arg) {
    Buffer *b = arg;
    CANMessage m;
    uint32_t expected = 0;
    while (buffer_pop(b, &m)) {
        CHECK(m.id == expected && m.received_ns == expected && m.dlc == 8);
        for (int i = 0; i < 8; ++i)
            CHECK(m.data[i] == expected % 256);
        ++expected;
    }
    CHECK(expected == 100000);
    return NULL;
}
int main(void) {
    Buffer b;
    CHECK(!buffer_init(&b, 0));
    CHECK(!buffer_init(&b, SIZE_MAX));
    CHECK(buffer_init(&b, 3));
    CANMessage m = {0}, out;
    for (int cycle = 0; cycle < 100; ++cycle) {
        for (uint32_t i = 0; i < 3; ++i) {
            m.id = i;
            CHECK(buffer_try_push(&b, &m));
        }
        CHECK(!buffer_try_push(&b, &m));
        for (uint32_t i = 0; i < 3; ++i) {
            CHECK(buffer_pop(&b, &out));
            CHECK(out.id == i);
        }
    }
    CHECK(b.high_water == 3);
    buffer_close(&b);
    CHECK(!buffer_pop(&b, &out));
    CHECK(!buffer_try_push(&b, &m));
    buffer_destroy(&b);
    CHECK(buffer_init(&b, 7));
    pthread_t p, c;
    CHECK(!pthread_create(&c, NULL, consumer, &b));
    CHECK(!pthread_create(&p, NULL, producer, &b));
    CHECK(!pthread_join(p, NULL));
    CHECK(!pthread_join(c, NULL));
    buffer_destroy(&b);
    char topic[32], json[160];
    m = (CANMessage){.id = 0x123, .dlc = 2, .data = {0, 0x50}};
    CHECK(message_encode(&m, topic, sizeof topic, json, sizeof json));
    CHECK(!strcmp(topic, "can/123/data"));
    CHECK(!strcmp(json, "{\"id\":\"123\",\"extended\":false,\"dlc\":2,\"data\":\"0050\"}"));
    m = (CANMessage){
        .id = 0x1FFFFFFF, .is_extended = true, .dlc = 8, .data = {0, 1, 2, 3, 4, 5, 6, 255}};
    CHECK(message_encode(&m, topic, sizeof topic, json, sizeof json));
    CHECK(!strcmp(topic, "can/1FFFFFFF/data"));
    CHECK(strstr(json, "00010203040506FF"));
    m.dlc = 0;
    CHECK(message_encode(&m, topic, sizeof topic, json, sizeof json));
    CHECK(strstr(json, "\"data\":\"\""));
    CHECK(!message_encode(&m, topic, 1, json, sizeof json));
    CHECK(!message_encode(&m, topic, sizeof topic, json, 1));
    m.dlc = 9;
    CHECK(!message_encode(&m, topic, sizeof topic, json, sizeof json));
    m.dlc = 0;
    m.is_extended = false;
    CHECK(!message_encode(&m, topic, sizeof topic, json, sizeof json));
    Config cfg;
    char err[128];
    CHECK(config_load(&cfg, err, sizeof err));
    CHECK(cfg.capacity == 1024 && cfg.max_inflight == 32);
    CHECK(config_qos(&cfg, 0xFF) == 2 && config_qos(&cfg, 0x100) == 1);
    CHECK(config_qos(&cfg, 0x3FF) == 1 && config_qos(&cfg, 0x400) == 0);
    const char *bad[] = {"", "-1", "+1", "0", "33", "2x", " 2", "9999999999999999999999999"};
    for (size_t i = 0; i < sizeof bad / sizeof *bad; ++i) {
        setenv("MAX_INFLIGHT", bad[i], 1);
        CHECK(!config_load(&cfg, err, sizeof err));
    }
    unsetenv("MAX_INFLIGHT");
    setenv("QOS_NORMAL", "2", 1);
    CHECK(config_load(&cfg, err, sizeof err));
    CHECK(config_qos(&cfg, 0x400) == 2);
    unsetenv("QOS_NORMAL");
    setenv("QOS_CRITICAL_MAX", "0x400", 1);
    CHECK(!config_load(&cfg, err, sizeof err));
    unsetenv("QOS_CRITICAL_MAX");
    CHECK(monotonic_ns() > 0);
    puts("PASS: buffer boundaries, concurrent integrity, JSON, config and QoS");
    return 0;
}
