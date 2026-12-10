#include "can_receiver.h"
#include <errno.h>
#include <fcntl.h>
#include <linux/can/raw.h>
#include <net/if.h>
#include <poll.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
CANResult can_decode(const struct can_frame *f, size_t size, CANMessage *out) {
    if (!f || !out || size != CAN_MTU)
        return CAN_INVALID;
    if (f->can_id & CAN_ERR_FLAG)
        return CAN_IGNORED_ERROR;
    if (f->can_id & CAN_RTR_FLAG)
        return CAN_IGNORED_RTR;
    if (f->can_dlc > 8)
        return CAN_INVALID;
    *out = (CANMessage){.is_extended = (f->can_id & CAN_EFF_FLAG) != 0,
                        .dlc = f->can_dlc,
                        .received_ns = monotonic_ns()};
    out->id = f->can_id & (out->is_extended ? CAN_EFF_MASK : CAN_SFF_MASK);
    memcpy(out->data, f->data, out->dlc);
    return CAN_VALID;
}
int can_open(const char *interface) {
    unsigned index = if_nametoindex(interface);
    if (!index) {
        errno = ENODEV;
        return -1;
    }
    int fd = socket(PF_CAN, SOCK_RAW | SOCK_NONBLOCK | SOCK_CLOEXEC, CAN_RAW);
    if (fd < 0)
        return -1;
    can_err_mask_t errors = CAN_ERR_MASK;
    int enable = 1;
    int receive_buffer = 4 * 1024 * 1024;
    struct sockaddr_can address = {.can_family = AF_CAN, .can_ifindex = (int)index};
    if (setsockopt(fd, SOL_CAN_RAW, CAN_RAW_ERR_FILTER, &errors, sizeof errors) ||
        setsockopt(fd, SOL_SOCKET, SO_RXQ_OVFL, &enable, sizeof enable) ||
        setsockopt(fd, SOL_SOCKET, SO_RCVBUF, &receive_buffer, sizeof receive_buffer) ||
        bind(fd, (struct sockaddr *)&address, sizeof address)) {
        int saved = errno;
        close(fd);
        errno = saved;
        return -1;
    }
    return fd;
}
int can_read(int fd, struct can_frame *frame, unsigned *previous_overflow, unsigned *drops) {
    struct pollfd p = {.fd = fd, .events = POLLIN};
    *drops = 0;
    int result = poll(&p, 1, 50);
    if (!result || (result < 0 && errno == EINTR))
        return 0;
    if (result < 0)
        return -1;
    if (p.revents & (POLLERR | POLLHUP | POLLNVAL)) {
        errno = EIO;
        return -1;
    }
    char control[CMSG_SPACE(sizeof(unsigned))];
    struct iovec iov = {.iov_base = frame, .iov_len = sizeof *frame};
    struct msghdr msg = {
        .msg_iov = &iov, .msg_iovlen = 1, .msg_control = control, .msg_controllen = sizeof control};
    ssize_t n = recvmsg(fd, &msg, 0);
    if (n < 0 && (errno == EAGAIN || errno == EINTR))
        return 0;
    if (n != CAN_MTU) {
        if (n >= 0)
            errno = EPROTO;
        return -1;
    }
    for (struct cmsghdr *c = CMSG_FIRSTHDR(&msg); c; c = CMSG_NXTHDR(&msg, c)) {
        if (c->cmsg_level == SOL_SOCKET && c->cmsg_type == SO_RXQ_OVFL &&
            c->cmsg_len >= CMSG_LEN(sizeof(unsigned))) {
            unsigned total;
            memcpy(&total, CMSG_DATA(c), sizeof total);
            *drops = total - *previous_overflow;
            *previous_overflow = total;
        }
    }
    return 1;
}
