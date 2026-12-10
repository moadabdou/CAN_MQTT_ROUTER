#ifndef GATEWAY_BUFFER_H
#define GATEWAY_BUFFER_H
#include "message.h"
#include <pthread.h>
typedef struct {
    CANMessage *items;
    size_t capacity, head, tail, count, high_water;
    bool closed, priority_overflow;
    pthread_mutex_t mutex;
    pthread_cond_t not_empty;
} Buffer;
bool buffer_init(Buffer *b, size_t capacity);
void buffer_destroy(Buffer *b);
bool buffer_try_push(Buffer *b, const CANMessage *m);
bool buffer_pop(Buffer *b, CANMessage *m);
void buffer_close(Buffer *b);
/* Caller holds mutex for these operations; used for coherent gateway snapshots. */
typedef enum { BUFFER_REJECTED, BUFFER_ENQUEUED, BUFFER_REPLACED } BufferPushResult;
BufferPushResult buffer_offer_locked(Buffer *b, const CANMessage *m);
bool buffer_push_locked(Buffer *b, const CANMessage *m);
bool buffer_pop_locked(Buffer *b, CANMessage *m);
#endif
