"""The part that actually makes requests: a fixed number of workers for a fixed time."""
from __future__ import annotations

import itertools
import threading
import time
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple

from .stats import Result


def _one_request(url: str, method: str, body: Optional[bytes],
                 headers: Dict[str, str], timeout: float) -> Tuple[int, str]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            response.read()
            return response.status, ""
    except urllib.error.HTTPError as exc:  # a response, just not a happy one
        exc.read()
        return exc.code, ""
    except Exception as exc:  # no response at all
        return 0, f"{type(exc).__name__}: {exc}"


def run(url: str, method: str = "GET", body: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None, workers: int = 4,
        duration: float = 5.0, timeout: float = 5.0,
        sequence_header: str = "", sequence_prefix: str = "") -> Tuple[List[Result], float]:
    """Run the load and return every result plus how long it actually took."""
    if workers < 1:
        raise ValueError("workers must be at least 1")
    if duration <= 0:
        raise ValueError("duration must be positive")

    results: List[Result] = []
    counter = itertools.count(1)
    lock = threading.Lock()
    start = time.monotonic()
    deadline = start + duration
    headers = headers or {}

    def worker() -> None:
        local: List[Result] = []
        while time.monotonic() < deadline:
            request_headers = dict(headers)
            if sequence_header:
                # A unique value per request, so an idempotent endpoint is
                # exercised rather than short-circuited by its duplicate check.
                request_headers[sequence_header] = f"{sequence_prefix}{next(counter)}"
            sent = time.monotonic()
            status, error = _one_request(url, method, body, request_headers, timeout)
            local.append(Result(status=status,
                                latency_ms=(time.monotonic() - sent) * 1000.0,
                                error=error,
                                at=sent - start))
        with lock:
            results.extend(local)

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    return results, time.monotonic() - start
