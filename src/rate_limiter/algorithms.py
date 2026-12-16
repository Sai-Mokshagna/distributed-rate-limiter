from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable

from rate_limiter.models import LimitPolicy, RateLimitDecision


class TokenBucketLimiter:
    def __init__(
        self, policy: LimitPolicy, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.policy = policy
        self.clock = clock
        self._buckets: dict[str, tuple[float, float]] = {}

    def check(self, key: str, cost: int = 1) -> RateLimitDecision:
        now = self.clock()
        tokens, updated = self._buckets.get(key, (float(self.policy.capacity), now))
        elapsed = max(0.0, now - updated)
        tokens = min(float(self.policy.capacity), tokens + elapsed * self.policy.refill_per_sec)
        if tokens >= cost:
            tokens -= cost
            self._buckets[key] = (tokens, now)
            return RateLimitDecision(
                allowed=True,
                remaining=int(tokens),
                retry_after_sec=0.0,
                limit=self.policy.capacity,
            )
        self._buckets[key] = (tokens, now)
        deficit = cost - tokens
        retry = deficit / self.policy.refill_per_sec if self.policy.refill_per_sec > 0 else 1.0
        return RateLimitDecision(
            allowed=False,
            remaining=0,
            retry_after_sec=retry,
            limit=self.policy.capacity,
        )


class SlidingWindowLimiter:
    def __init__(
        self, policy: LimitPolicy, *, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.policy = policy
        self.clock = clock
        self._windows: dict[str, deque[float]] = {}

    def check(self, key: str) -> RateLimitDecision:
        now = self.clock()
        q = self._windows.setdefault(key, deque())
        cutoff = now - self.policy.window_seconds
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) < self.policy.capacity:
            q.append(now)
            return RateLimitDecision(
                allowed=True,
                remaining=self.policy.capacity - len(q),
                retry_after_sec=0.0,
                limit=self.policy.capacity,
            )
        retry = max(0.0, q[0] + self.policy.window_seconds - now)
        return RateLimitDecision(
            allowed=False,
            remaining=0,
            retry_after_sec=retry,
            limit=self.policy.capacity,
        )
