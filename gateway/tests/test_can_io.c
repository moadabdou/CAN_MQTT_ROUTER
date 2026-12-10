#include "can_receiver.h"
#include <linux/can/raw.h>
#include <net/if.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#define CHECK(x)                                                                                   \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            perror(#x);                                                                            \
            exit(1);                                                                               \
        }                                                                                          \
    } while (0)
int main(void) {
    const char *name = getenv("CAN_INTERFACE");
    CHECK(name != NULL);
    int rx = can_open(name), tx = can_open(name);
    CHECK(rx >= 0 && tx >= 0);
    unsigned previous = 0, dropped;
    struct can_frame sent = {.can_id = 0x123, .can_dlc = 2, .data = {0, 0x50}}, got;
    CHECK(write(tx, &sent, sizeof sent) == sizeof sent);
    CHECK(can_read(rx, &got, &previous, &dropped) == 1);
    CHECK(!memcmp(&sent, &got, sizeof sent) && !dropped);
    CHECK(can_read(rx, &got, &previous, &dropped) == 0);
    sent.can_id = CAN_EFF_FLAG | 0x123456;
    CHECK(write(tx, &sent, sizeof sent) == sizeof sent);
    CHECK(can_read(rx, &got, &previous, &dropped) == 1);
    CANMessage m;
    CHECK(can_decode(&got, sizeof got, &m) == CAN_VALID);
    CHECK(m.is_extended && m.id == 0x123456);
    sent.can_id = CAN_RTR_FLAG | 0x321;
    CHECK(write(tx, &sent, sizeof sent) == sizeof sent);
    CHECK(can_read(rx, &got, &previous, &dropped) == 1);
    CHECK(can_decode(&got, sizeof got, &m) == CAN_IGNORED_RTR);
    close(tx);
    close(rx);
    puts("PASS: C CAN_RAW real RX, timeout, extended and RTR frames");
    return 0;
}
