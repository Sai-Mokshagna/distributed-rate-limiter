from __future__ import annotations

import hashlib
import threading
import time
from collections.abc import Callable

from rate_limiter.algorithms import SlidingWindowLimiter, TokenBucketLimiter
from rate_limiter.models import LimitPolicy, RateLimitDecision


class ShardedRateLimiter:
    def __init__(
        self,
        policy: LimitPolicy,
        *,
        shards: int = 16,
        algorithm: str = "token_bucket",
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if shards <= 0:
            raise ValueError("shards must be positive")
        self.shards = shards
        self._locks = [threading.Lock() for _ in range(shards)]
        if algorithm == 'token_bucket':
            self._limiters = [TokenBucketLimiter(policy, clock=clock) for _ in range(shards)]
        elif algorithm == 'sliding_window':
            self._limiters = [SlidingWindowLimiter(policy, clock=clock) for _ in range(shards)]
        else:
            raise ValueError(f"Unsupported algorithm: {algorithm}")

    def _shard_index(self, key: str) -> int:
        digest = hashlib.blake2b(key.encode('utf-8'), digest_size=4).digest()
        return int.from_bytes(digest, 'big') % self.shards

    def allow(self, key: str) -> RateLimitDecision:
        idx = self._shard_index(key)
        with self._locks[idx]:
            return self._limiters[idx].check(key)
