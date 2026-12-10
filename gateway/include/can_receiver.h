#ifndef GATEWAY_CAN_RECEIVER_H
#define GATEWAY_CAN_RECEIVER_H
#include "message.h"
#include <linux/can.h>
typedef enum { CAN_VALID, CAN_IGNORED_RTR, CAN_IGNORED_ERROR, CAN_INVALID } CANResult;
CANResult can_decode(const struct can_frame *frame, size_t size, CANMessage *out);
/* Open nonblocking CAN_RAW, enable error frames and kernel overflow accounting. */
int can_open(const char *interface);
/* 1 frame, 0 timeout/interrupted, -1 error; drops is SO_RXQ_OVFL delta. */
int can_read(int fd, struct can_frame *frame, unsigned *previous_overflow, unsigned *drops);
#endif
