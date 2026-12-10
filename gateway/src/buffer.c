#include "buffer.h"
#include <stdlib.h>
#include <string.h>
bool buffer_init(Buffer *b, size_t capacity) {
    if (!b || !capacity || capacity > SIZE_MAX / sizeof(CANMessage))
        return false;
    memset(b, 0, sizeof *b);
    b->items = calloc(capacity, sizeof *b->items);
    if (!b->items)
        return false;
    b->capacity = capacity;
    if (pthread_mutex_init(&b->mutex, NULL)) {
        free(b->items);
        return false;
    }
    if (pthread_cond_init(&b->not_empty, NULL)) {
        pthread_mutex_destroy(&b->mutex);
        free(b->items);
        return false;
    }
    return true;
}
void buffer_destroy(Buffer *b) {
    pthread_cond_destroy(&b->not_empty);
    pthread_mutex_destroy(&b->mutex);
    free(b->items);
}
bool buffer_push_locked(Buffer *b, const CANMessage *m) {
    if (b->closed || b->count == b->capacity)
        return false;
    b->items[b->head] = *m;
    b->head = (b->head + 1) % b->capacity;
    ++b->count;
    if (b->count > b->high_water)
        b->high_water = b->count;
    pthread_cond_signal(&b->not_empty);
    return true;
}
bool buffer_pop_locked(Buffer *b, CANMessage *m) {
    if (!b->count)
        return false;
    *m = b->items[b->tail];
    b->tail = (b->tail + 1) % b->capacity;
    --b->count;
    return true;
}
bool buffer_try_push(Buffer *b, const CANMessage *m) {
    pthread_mutex_lock(&b->mutex);
    bool ok = buffer_push_locked(b, m);
    pthread_mutex_unlock(&b->mutex);
    return ok;
}
bool buffer_pop(Buffer *b, CANMessage *m) {
    pthread_mutex_lock(&b->mutex);
    while (!b->count && !b->closed)
        pthread_cond_wait(&b->not_empty, &b->mutex);
    bool ok = buffer_pop_locked(b, m);
    pthread_mutex_unlock(&b->mutex);
    return ok;
}
void buffer_close(Buffer *b) {
    pthread_mutex_lock(&b->mutex);
    b->closed = true;
    pthread_cond_broadcast(&b->not_empty);
    pthread_mutex_unlock(&b->mutex);
}
