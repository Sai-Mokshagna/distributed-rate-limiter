from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from rate_limiter.models import LimitPolicy
from rate_limiter.store import ShardedRateLimiter


def build_handler(limiter: ShardedRateLimiter) -> type[BaseHTTPRequestHandler]:
    class RateLimitedHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            client_key = self.headers.get("X-Client-Id") or self.client_address[0]
            decision = limiter.allow(client_key)
            status = 200 if decision.allowed else 429
            payload: dict[str, Any] = {
                "ok": decision.allowed,
                "remaining": decision.remaining,
                "path": self.path,
            }
            body = json.dumps(payload).encode('utf-8')
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            for k, v in decision.headers().items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:
            return

    return RateLimitedHandler


def create_server(host: str = '127.0.0.1', port: int = 0) -> ThreadingHTTPServer:
    limiter = ShardedRateLimiter(LimitPolicy(capacity=20, refill_per_sec=5.0))
    return ThreadingHTTPServer((host, port), build_handler(limiter))
