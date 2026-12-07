package com.legalai.backend.auth;

import java.util.ArrayDeque;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.LongSupplier;
import com.legalai.backend.common.exception.ApiException;

/** In-process sliding-window counter per key. One backend replica (ADR 0006), so no shared store. */
public final class RateLimiter {
    private final int limit;
    private final long windowNanos;
    private final LongSupplier clock;
    private final Map<String, ArrayDeque<Long>> events = new ConcurrentHashMap<>();

    public RateLimiter(int limit, long windowNanos, LongSupplier clock) {
        if (limit < 1 || windowNanos < 1) { throw new IllegalArgumentException("Invalid rate limit"); }
        this.limit = limit; this.windowNanos = windowNanos; this.clock = clock;
    }

    /** Records one event and returns true, or returns false without recording when the key is at its limit. */
    public boolean tryAcquire(String key) {
        var queue = events.computeIfAbsent(key, k -> new ArrayDeque<>());
        synchronized (queue) {
            long now = clock.getAsLong();
            prune(queue, now);
            if (queue.size() >= limit) { return false; }
            queue.addLast(now);
            return true;
        }
    }

    /** True when the key already has {@code limit} events in the window; records nothing. */
    public boolean blocked(String key) {
        var queue = events.get(key);
        if (queue == null) { return false; }
        synchronized (queue) {
            prune(queue, clock.getAsLong());
            return queue.size() >= limit;
        }
    }

    public void record(String key) {
        var queue = events.computeIfAbsent(key, k -> new ArrayDeque<>());
        synchronized (queue) {
            long now = clock.getAsLong();
            prune(queue, now);
            queue.addLast(now);
        }
        if (events.size() > 10_000) { events.entrySet().removeIf(e -> { synchronized (e.getValue()) { return e.getValue().isEmpty(); } }); }
    }

    public void clear(String key) { events.remove(key); }

    private void prune(ArrayDeque<Long> queue, long now) {
        while (!queue.isEmpty() && now - queue.peekFirst() >= windowNanos) { queue.removeFirst(); }
    }

    public static ApiException limited() {
        return new ApiException(429, "RATE_LIMITED", "Bạn thao tác quá nhanh. Hãy thử lại sau ít phút.", true);
    }
}
