"""Turning a list of request results into the numbers a report needs."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence


@dataclass(frozen=True)
class Result:
    status: int          # 0 when the request never got a response
    latency_ms: float
    error: str = ""
    at: float = 0.0      # seconds since the run started


def percentile(values: Sequence[float], p: float) -> float:
    """Nearest-rank percentile: the smallest value at or above p% of the data.

    Nearest rank rather than interpolation on purpose: it always returns a
    latency that was actually measured, which is what a report should quote.
    """
    if not values:
        return 0.0
    if not 0 < p <= 100:
        raise ValueError("percentile must be in (0, 100]")
    ordered = sorted(values)
    rank = max(1, int(round(p / 100.0 * len(ordered) + 0.4999)))
    return ordered[min(rank, len(ordered)) - 1]


def histogram(values: Sequence[float], buckets: Sequence[float] | None = None) -> List[tuple]:
    """Count values into buckets: [0,10), [10,25), ... with a final open bucket."""
    edges = list(buckets or (10, 25, 50, 100, 250, 500, 1000))
    counts = [[edge, 0] for edge in edges]
    overflow = 0
    for value in values:
        placed = False
        for index, edge in enumerate(edges):
            if value < edge:
                counts[index][1] += 1
                placed = True
                break
        if not placed:
            overflow += 1
    rows = [(f"under {edge:g} ms", count) for edge, count in counts]
    if overflow:
        rows.append((f"{edges[-1]:g} ms or more", overflow))
    return rows


def summarise(results: List[Result], duration_s: float) -> Dict[str, object]:
    """Everything the report shows, in one dict so tests can assert on it."""
    latencies = [r.latency_ms for r in results if r.status != 0]
    errors = [r for r in results if r.status == 0 or r.status >= 500]
    statuses: Dict[int, int] = {}
    for result in results:
        statuses[result.status] = statuses.get(result.status, 0) + 1

    per_second: Dict[int, List[float]] = {}
    for result in results:
        per_second.setdefault(int(result.at), []).append(result.latency_ms)
    timeline = [
        {"second": second,
         "requests": len(per_second[second]),
         "p95_ms": round(percentile(per_second[second], 95), 1)}
        for second in sorted(per_second)
    ]

    return {
        "requests": len(results),
        "duration_s": round(duration_s, 2),
        "rps": round(len(results) / duration_s, 1) if duration_s > 0 else 0.0,
        "errors": len(errors),
        "error_rate": round(100.0 * len(errors) / len(results), 2) if results else 0.0,
        "statuses": statuses,
        "p50_ms": round(percentile(latencies, 50), 1),
        "p95_ms": round(percentile(latencies, 95), 1),
        "p99_ms": round(percentile(latencies, 99), 1),
        "max_ms": round(max(latencies), 1) if latencies else 0.0,
        "min_ms": round(min(latencies), 1) if latencies else 0.0,
        "mean_ms": round(sum(latencies) / len(latencies), 1) if latencies else 0.0,
        "histogram": histogram(latencies),
        "timeline": timeline,
    }
