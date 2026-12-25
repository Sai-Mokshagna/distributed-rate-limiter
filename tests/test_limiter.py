import json
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer

from rate_limiter.algorithms import SlidingWindowLimiter, TokenBucketLimiter
from rate_limiter.models import LimitPolicy
from rate_limiter.server import build_handler
from rate_limiter.store import ShardedRateLimiter


class FakeClock:
    def __init__(self, now: float = 100.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def test_token_bucket_refills_over_time():
    clock = FakeClock()
    tb = TokenBucketLimiter(LimitPolicy(capacity=2, refill_per_sec=1.0), clock=clock)
    assert tb.check("u1").allowed
    assert tb.check("u1").allowed
    blocked = tb.check("u1")
    assert not blocked.allowed
    clock.now += 1.5
    assert tb.check("u1").allowed


def test_sliding_window_expires_old_hits():
    clock = FakeClock()
    sw = SlidingWindowLimiter(LimitPolicy(capacity=2, refill_per_sec=0, window_seconds=10.0), clock=clock)
    assert sw.check("u1").allowed
    assert sw.check("u1").allowed
    assert not sw.check("u1").allowed
    clock.now += 10.1
    assert sw.check("u1").allowed


def test_sharded_concurrency_and_http_429():
    limiter = ShardedRateLimiter(LimitPolicy(capacity=5, refill_per_sec=0.0), shards=8)
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: limiter.allow("hot-key").allowed, range(20)))
    assert sum(results) == 5

    srv_limiter = ShardedRateLimiter(LimitPolicy(capacity=1, refill_per_sec=0.0))
    srv = ThreadingHTTPServer(("127.0.0.1", 0), build_handler(srv_limiter))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        url = f"http://127.0.0.1:{srv.server_port}/ping"
        with urllib.request.urlopen(url) as resp:
            assert resp.status == 200
            assert json.loads(resp.read())["ok"] is True
        try:
            urllib.request.urlopen(url)
            raise AssertionError('Expected 429')
        except urllib.error.HTTPError as err:
            assert err.code == 429
            assert err.headers.get("Retry-After") is not None
    finally:
        srv.shutdown()
        srv.server_close()
