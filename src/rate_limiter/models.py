from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LimitPolicy:
    capacity: int
    refill_per_sec: float
    window_seconds: float = 60.0


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    remaining: int
    retry_after_sec: float
    limit: int

    def headers(self) -> dict[str, str]:
        hdrs = {
            "X-RateLimit-Limit": str(self.limit),
            "X-RateLimit-Remaining": str(max(0, self.remaining)),
        }
        if not self.allowed:
            hdrs["Retry-After"] = str(max(1, int(self.retry_after_sec + 0.999)))
        return hdrs
