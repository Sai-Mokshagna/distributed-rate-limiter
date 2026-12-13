from rate_limiter.models import RateLimitDecision


def test_decision_headers_include_retry_after_when_blocked():
    d = RateLimitDecision(allowed=False, remaining=0, retry_after_sec=1.2, limit=10)
    hdrs = d.headers()
    assert hdrs["Retry-After"] == "2"
    assert hdrs["X-RateLimit-Limit"] == "10"
