#include "logger.h"
#include <fcntl.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>
static void *write_logs(void *arg) {
    Logger *l = arg;
    for (;;) {
        char line[2048];
        pthread_mutex_lock(&l->mutex);
        while (!l->count && !l->closed)
            pthread_cond_wait(&l->ready, &l->mutex);
        if (!l->count) {
            pthread_mutex_unlock(&l->mutex);
            break;
        }
        memcpy(line, l->lines[l->tail], sizeof line);
        l->tail = (l->tail + 1) % 64;
        --l->count;
        pthread_mutex_unlock(&l->mutex);
        size_t n = strlen(line);
        if (write(l->fd, line, n) != (ssize_t)n)
            atomic_fetch_add(&l->dropped, 1);
    }
    return NULL;
}
bool logger_init(Logger *l, int fd) {
    memset(l, 0, sizeof *l);
    atomic_init(&l->dropped, 0);
    l->fd = fd;
    int flags = fcntl(fd, F_GETFL);
    if (flags < 0 || fcntl(fd, F_SETFL, flags | O_NONBLOCK) < 0)
        return false;
    if (pthread_mutex_init(&l->mutex, NULL))
        return false;
    if (pthread_cond_init(&l->ready, NULL)) {
        pthread_mutex_destroy(&l->mutex);
        return false;
    }
    if (pthread_create(&l->thread, NULL, write_logs, l)) {
        pthread_cond_destroy(&l->ready);
        pthread_mutex_destroy(&l->mutex);
        return false;
    }
    return true;
}
void logger_put(Logger *l, const char *line) {
    pthread_mutex_lock(&l->mutex);
    size_t n = strlen(line);
    if (l->closed || l->count == 64 || n > sizeof l->lines[0] - 2) {
        atomic_fetch_add(&l->dropped, 1);
    } else {
        memcpy(l->lines[l->head], line, n);
        l->lines[l->head][n] = '\n';
        l->lines[l->head][n + 1] = '\0';
        l->head = (l->head + 1) % 64;
        ++l->count;
        pthread_cond_signal(&l->ready);
    }
    pthread_mutex_unlock(&l->mutex);
}
void logger_close(Logger *l) {
    pthread_mutex_lock(&l->mutex);
    l->closed = true;
    pthread_cond_signal(&l->ready);
    pthread_mutex_unlock(&l->mutex);
    pthread_join(l->thread, NULL);
    pthread_cond_destroy(&l->ready);
    pthread_mutex_destroy(&l->mutex);
}
