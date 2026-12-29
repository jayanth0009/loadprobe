"""Command line: run a load test and print, save or gate on the result."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

from .client import run
from .report import render
from .stats import summarise


def parse_headers(pairs: List[str]) -> Dict[str, str]:
    headers: Dict[str, str] = {}
    for pair in pairs or []:
        if ":" not in pair:
            raise SystemExit(f"header must look like Name: value, got {pair!r}")
        name, value = pair.split(":", 1)
        headers[name.strip()] = value.strip()
    return headers


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="loadprobe", description="Load test one HTTP endpoint.")
    parser.add_argument("--url", required=True)
    parser.add_argument("--method", default="GET")
    parser.add_argument("--body", default=None)
    parser.add_argument("--header", action="append", default=[], metavar="NAME: VALUE")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--duration", type=float, default=5.0, help="seconds")
    parser.add_argument("--timeout", type=float, default=5.0, help="per request, seconds")
    parser.add_argument("--sequence-header", default="",
                        help="header given a unique value per request, for example X-Event-ID")
    parser.add_argument("--sequence-prefix", default="evt-")
    parser.add_argument("--format", choices=["text", "json", "html"], default="text")
    parser.add_argument("--out", help="write the HTML report here")
    parser.add_argument("--max-error-rate", type=float, default=0.0,
                        help="fail when more than this percentage of requests error (default 0)")
    args = parser.parse_args(argv)

    headers = parse_headers(args.header)
    body = args.body.encode() if args.body else None
    results, elapsed = run(args.url, method=args.method, body=body, headers=headers,
                           workers=args.workers, duration=args.duration, timeout=args.timeout,
                           sequence_header=args.sequence_header,
                           sequence_prefix=args.sequence_prefix)
    summary = summarise(results, elapsed)

    if args.format == "html":
        page = render(summary, args.url, args.method)
        if args.out:
            Path(args.out).write_text(page, encoding="utf-8")
            print(f"wrote {args.out}: {summary['requests']} requests, p95 {summary['p95_ms']} ms, "
                  f"{summary['error_rate']}% errors")
        else:
            print(page)
    elif args.format == "json":
        print(json.dumps(summary, indent=2))
    else:
        print(f"{args.method} {args.url}: {summary['requests']} requests in {summary['duration_s']} s "
              f"({summary['rps']} rps, {args.workers} workers)")
        print(f"p50 {summary['p50_ms']} ms   p95 {summary['p95_ms']} ms   "
              f"p99 {summary['p99_ms']} ms   max {summary['max_ms']} ms")
        print("statuses: " + ", ".join(f"{('no response' if s == 0 else s)}={n}"
                                       for s, n in sorted(summary["statuses"].items())))
        print(f"errors: {summary['errors']} ({summary['error_rate']}%)")

    if summary["error_rate"] > args.max_error_rate:
        print(f"FAIL error rate {summary['error_rate']}% is above the allowed {args.max_error_rate}%",
              file=sys.stderr)
        return 1
    return 0
