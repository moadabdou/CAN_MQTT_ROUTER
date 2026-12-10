#include "metrics_http.h"
#include "message.h"
#include <arpa/inet.h>
#include <errno.h>
#include <poll.h>
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <unistd.h>
static bool ready(int fd, short events, MetricsHTTP *s, uint64_t deadline) {
    while (!atomic_load(&s->stop) && monotonic_ns() < deadline) {
        struct pollfd p = {.fd = fd, .events = events};
        int n = poll(&p, 1, 20);
        if (n > 0)
            return (p.revents & events) != 0;
        if (n < 0 && errno != EINTR)
            return false;
    }
    return false;
}
static void respond(MetricsHTTP *s, int client) {
    uint64_t deadline = monotonic_ns() + 250000000ULL;
    char request[1024] = {0}, response[16384], body[15000];
    size_t used = 0;
    while (!strstr(request, "\r\n\r\n")) {
        if (used == sizeof request - 1 || !ready(client, POLLIN, s, deadline))
            return;
        ssize_t n = recv(client, request + used, sizeof request - used - 1, 0);
        if (n <= 0)
            return;
        used += (size_t)n;
        request[used] = '\0';
    }
    const char *status = "200 OK";
    size_t length;
    if (strncmp(request, "GET ", 4)) {
        status = "405 Method Not Allowed";
        strcpy(body, "GET required\n");
        length = strlen(body);
    } else if (strncmp(request, "GET /metrics HTTP/1.", 20)) {
        status = "404 Not Found";
        strcpy(body, "Not found\n");
        length = strlen(body);
    } else {
        length = s->render(s->context, body, sizeof body);
        if (!length || length >= sizeof body)
            return;
    }
    int n = snprintf(response, sizeof response,
                     "HTTP/1.1 %s\r\nContent-Type: text/plain; version=0.0.4; charset=utf-8\r\n"
                     "Content-Length: %zu\r\nConnection: close\r\n\r\n%s",
                     status, length, body);
    if (n < 0 || (size_t)n >= sizeof response)
        return;
    size_t sent = 0;
    while (sent < (size_t)n && ready(client, POLLOUT, s, deadline)) {
        ssize_t out = send(client, response + sent, (size_t)n - sent, MSG_NOSIGNAL);
        if (out <= 0)
            return;
        sent += (size_t)out;
    }
}
static void *serve(void *arg) {
    MetricsHTTP *s = arg;
    while (!atomic_load(&s->stop)) {
        if (!ready(s->fd, POLLIN, s, monotonic_ns() + 50000000ULL))
            continue;
        int client = accept(s->fd, NULL, NULL);
        if (client < 0)
            continue;
        /* Short I/O timeouts bound reads/writes even if readiness changes. */
        struct timeval timeout = {.tv_sec = 0, .tv_usec = 20000};
        setsockopt(client, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof timeout);
        setsockopt(client, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof timeout);
        respond(s, client);
        close(client);
    }
    return NULL;
}
bool metrics_start(MetricsHTTP *s, const char *address, unsigned port, MetricsRender render,
                   void *context) {
    memset(s, 0, sizeof *s);
    s->fd = -1;
    atomic_init(&s->stop, false);
    if (!port)
        return true;
    struct sockaddr_in addr = {.sin_family = AF_INET, .sin_port = htons((uint16_t)port)};
    if (inet_pton(AF_INET, address, &addr.sin_addr) != 1)
        return false;
    s->fd = socket(AF_INET, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    if (s->fd < 0)
        return false;
    int reuse = 1;
    setsockopt(s->fd, SOL_SOCKET, SO_REUSEADDR, &reuse, sizeof reuse);
    if (bind(s->fd, (struct sockaddr *)&addr, sizeof addr) || listen(s->fd, 8)) {
        close(s->fd);
        s->fd = -1;
        return false;
    }
    s->render = render;
    s->context = context;
    if (pthread_create(&s->thread, NULL, serve, s)) {
        close(s->fd);
        s->fd = -1;
        return false;
    }
    s->running = true;
    return true;
}
void metrics_stop(MetricsHTTP *s) {
    if (!s->running)
        return;
    atomic_store(&s->stop, true);
    pthread_join(s->thread, NULL);
    close(s->fd);
    s->running = false;
}
