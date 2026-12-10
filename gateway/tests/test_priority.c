#include "buffer.h"
#include "config.h"
#include <stdio.h>
#include <stdlib.h>
#define CHECK(x)                                                                                   \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            fprintf(stderr, "failed: %s\n", #x);                                                   \
            exit(1);                                                                               \
        }                                                                                          \
    } while (0)
int main(void) {
    Buffer b;
    CHECK(buffer_init(&b, 3));
    b.priority_overflow = true;
    for (unsigned cycle = 0; cycle < 100; ++cycle) {
        CANMessage m = {.id = 1, .priority = 0}, out;
        pthread_mutex_lock(&b.mutex);
        CHECK(buffer_offer_locked(&b, &m) == BUFFER_ENQUEUED);
        m.id = 2;
        m.priority = 1;
        CHECK(buffer_offer_locked(&b, &m) == BUFFER_ENQUEUED);
        m.id = 3;
        m.priority = 0;
        CHECK(buffer_offer_locked(&b, &m) == BUFFER_ENQUEUED);
        m.id = 4;
        m.priority = 2;
        CHECK(buffer_offer_locked(&b, &m) == BUFFER_REPLACED);
        m.id = 5;
        m.priority = 0;
        CHECK(buffer_offer_locked(&b, &m) == BUFFER_REJECTED);
        m.id = 6;
        m.priority = 1;
        CHECK(buffer_offer_locked(&b, &m) == BUFFER_REPLACED);
        CHECK(buffer_pop_locked(&b, &out) && out.id == 2);
        CHECK(buffer_pop_locked(&b, &out) && out.id == 4);
        CHECK(buffer_pop_locked(&b, &out) && out.id == 6);
        pthread_mutex_unlock(&b.mutex);
    }
    CHECK(b.high_water == 3);
    buffer_close(&b);
    CANMessage m = {.priority = 2};
    CHECK(!buffer_try_push(&b, &m));
    buffer_destroy(&b);
    Config cfg;
    char error[160];
    setenv("OVERFLOW_POLICY", "bad", 1);
    CHECK(!config_load(&cfg, error, sizeof error));
    setenv("OVERFLOW_POLICY", "priority", 1);
    setenv("QOS_CRITICAL", "0", 1);
    CHECK(config_load(&cfg, error, sizeof error) && cfg.priority_overflow);
    CHECK(config_priority(&cfg, 0x010) == 2 && config_qos(&cfg, 0x010) == 0);
    CHECK(config_priority(&cfg, 0x100) == 1 && config_priority(&cfg, 0x700) == 0);
    puts("PASS: priority admission, oldest lowest-class eviction, wraparound, FIFO survivors and "
         "config");
    return 0;
}
