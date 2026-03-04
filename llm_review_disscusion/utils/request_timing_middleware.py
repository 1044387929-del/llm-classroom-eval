"""记录每次请求耗时并写入日志。"""
import logging
import time

logger = logging.getLogger(__name__)


class RequestTimingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start = time.monotonic()
        response = self.get_response(request)
        elapsed = time.monotonic() - start
        logger.info(
            "%s %s %s %.3fs",
            request.method,
            request.path,
            response.status_code,
            elapsed,
        )
        return response
