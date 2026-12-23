import time

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware

REQUEST_COUNT = Counter(
    "family_ai_http_requests_total",
    "HTTP requests",
    ["method", "path", "status"],
)
REQUEST_LATENCY = Histogram(
    "family_ai_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "path"],
)
OUTBOX_PENDING = Gauge(
    "family_ai_outbox_pending",
    "Number of pending outbox events",
)
WORKER_HEARTBEAT = Gauge(
    "family_ai_worker_heartbeat_unixtime",
    "Last successful worker heartbeat timestamp",
)
QUEUE_DEPTH = Gauge(
    "family_ai_queue_depth",
    "Redis stream queue length",
)


class MetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        elapsed = time.perf_counter() - start
        path = request.url.path
        REQUEST_COUNT.labels(request.method, path, str(response.status_code)).inc()
        REQUEST_LATENCY.labels(request.method, path).observe(elapsed)
        return response
