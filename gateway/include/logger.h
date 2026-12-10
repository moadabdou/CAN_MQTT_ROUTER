#ifndef GATEWAY_LOGGER_H
#define GATEWAY_LOGGER_H
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
typedef struct {
    char lines[64][2048];
    unsigned head, tail, count;
    bool closed;
    int fd;
    atomic_uint_fast64_t dropped;
    pthread_mutex_t mutex;
    pthread_cond_t ready;
    pthread_t thread;
} Logger;
bool logger_init(Logger *l, int fd);
void logger_put(Logger *l, const char *line);
void logger_close(Logger *l);
#endif
