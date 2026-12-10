#include "can_receiver.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x)                                                                                   \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            fprintf(stderr, "%s:%d: %s\n", __FILE__, __LINE__, #x);                                \
            exit(1);                                                                               \
        }                                                                                          \
    } while (0)
int main(void) {
    struct can_frame f = {.can_id = 0x123, .can_dlc = 8, .data = {0, 1, 2, 3, 4, 5, 6, 7}};
    CANMessage m;
    CHECK(can_decode(&f, sizeof f, &m) == CAN_VALID);
    CHECK(m.id == 0x123 && !m.is_extended && m.dlc == 8);
    CHECK(!memcmp(m.data, f.data, 8) && m.received_ns);
    f.can_id = CAN_EFF_FLAG | CAN_EFF_MASK;
    f.can_dlc = 0;
    CHECK(can_decode(&f, sizeof f, &m) == CAN_VALID);
    CHECK(m.id == CAN_EFF_MASK && m.is_extended && !m.dlc);
    f.can_dlc = 9;
    CHECK(can_decode(&f, sizeof f, &m) == CAN_INVALID);
    f.can_id = CAN_RTR_FLAG;
    CHECK(can_decode(&f, sizeof f, &m) == CAN_IGNORED_RTR);
    f.can_id = CAN_ERR_FLAG;
    CHECK(can_decode(&f, sizeof f, &m) == CAN_IGNORED_ERROR);
    CHECK(can_decode(&f, CANFD_MTU, &m) == CAN_INVALID);
    CHECK(can_decode(NULL, sizeof f, &m) == CAN_INVALID);
    CHECK(can_open("no-such-can") < 0);
    puts("PASS: classical decode, flags, lengths and invalid interface");
    return 0;
}
