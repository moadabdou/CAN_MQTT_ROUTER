#ifndef METRICS_HTTP_H
#define METRICS_HTTP_H
#include <pthread.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stddef.h>
typedef size_t (*MetricsRender)(void *, char *, size_t);
typedef struct {
    int fd;
    bool running;
    atomic_bool stop;
    pthread_t thread;
    MetricsRender render;
    void *context;
} MetricsHTTP;
bool metrics_start(MetricsHTTP *server, const char *bind_address, unsigned port,
                   MetricsRender render, void *context);
void metrics_stop(MetricsHTTP *server);
#endif
