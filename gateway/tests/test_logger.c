#include "logger.h"
#include "message.h"
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#define CHECK(x)                                                                                   \
    do {                                                                                           \
        if (!(x)) {                                                                                \
            fprintf(stderr, "check failed: %s\n", #x);                                             \
            exit(1);                                                                               \
        }                                                                                          \
    } while (0)
int main(void) {
    Logger l;
    CHECK(!logger_init(&l, -1));
    int fds[2];
    CHECK(!pipe(fds));
    CHECK(logger_init(&l, fds[1]));
    logger_put(&l, "{\"ok\":true}");
    logger_close(&l);
    char text[64] = {0};
    CHECK(read(fds[0], text, sizeof text) == 12);
    CHECK(!strcmp(text, "{\"ok\":true}\n"));
    close(fds[0]);
    close(fds[1]);
    CHECK(!pipe(fds));
    CHECK(fcntl(fds[1], F_SETFL, O_NONBLOCK) == 0);
    char block[4096];
    memset(block, 'x', sizeof block);
    while (write(fds[1], block, sizeof block) > 0) {
    }
    CHECK(errno == EAGAIN);
    CHECK(logger_init(&l, fds[1]));
    uint64_t start = monotonic_ns();
    for (int i = 0; i < 100000; ++i)
        logger_put(&l, "pressure");
    logger_close(&l);
    CHECK(atomic_load(&l.dropped) == 100000);
    CHECK(monotonic_ns() - start < 5000000000ULL);
    close(fds[0]);
    close(fds[1]);
    puts("PASS: async output, blocked output loss accounting and bounded shutdown");
    return 0;
}
