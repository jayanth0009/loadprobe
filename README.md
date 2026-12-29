# loadprobe

**Problem:** a load test that reports the average hides the requests that took ten times longer, and those are the ones users notice. This drives a fixed number of workers at one endpoint for a fixed time and reports p50, p95 and p99, throughput, errors and a latency histogram, with no dependencies and no service to run.

![Load test report](docs/report.png)

That report is a real 10 second run against [webhook-relay](https://github.com/jayanth0009/webhook-relay), the service in the next repo over.

## What it does

- Runs N worker threads for D seconds against one URL, with a method, headers and a body.
- Records every request: status, latency, error and which second it landed in.
- Reports p50, p95 and p99 by nearest rank, so every number quoted is a request that actually happened rather than an interpolation.
- Writes one HTML page: summary cards, latency histogram, status table, per-second throughput and per-second p95.
- Exits 1 when the error rate goes over `--max-error-rate`, so it can gate a deploy.
- `--sequence-header X-Event-ID` gives every request a unique id, which matters against an endpoint that deduplicates: without it you measure the duplicate path, not the work.

```bash
python -m loadprobe --url http://127.0.0.1:8480/healthz --workers 4 --duration 10
python -m loadprobe --url https://example.com/api --method POST --body '{"a":1}' \
  --header 'Content-Type: application/json' --workers 16 --duration 30 \
  --format html --out report.html
python -m unittest discover -s tests     # 22 tests
```

Python 3.10 or newer. No dependencies.

## The numbers in the screenshot

Both runs are against the relay on loopback, from the same machine, ten seconds each.

| run | requests | rps | p50 | p95 | p99 | errors |
| --- | --- | --- | --- | --- | --- | --- |
| `POST /hooks/load`, signed, unique event id, 16 workers | 27,707 | 2,769 | 5.6 ms | 7.8 ms | 17.7 ms | 0 |
| `GET /healthz`, 4 workers | 47,356 | 4,735 | 0.7 ms | 1.2 ms | 4.3 ms | 0 |

What the difference says, which is the reason for running it:

- The write path costs about 5 ms more per request than a health check, because every accepted webhook is appended to disk and fsynced before the relay answers.
- Adding workers did not add throughput on that path: 4 workers reached 2,744 rps and 16 workers 2,769 rps. Something is serialised, and in the relay it is the store's single mutex plus one fsync per append.
- The relay's own `events.jsonl` had exactly 27,707 lines after the run, one per accepted request, so the load reached the write path and was not short-circuited by the duplicate check.
- The relay delivered only 500 of those events during the ten seconds, because its delivery loop takes ten every 200 ms. A burst at this rate builds a backlog immediately. That is a real limit of the relay, found by pointing this tool at it.

## Design decisions

- **Nearest-rank percentiles.** The 95th percentile is a latency that was measured, not a number between two of them. It makes the report quotable in a bug ticket.
- **Closed-loop workers.** A fixed number of workers that each send the next request when the last returns is what a small pool of real clients looks like. It is not an open-loop arrival rate, and the README says so.
- **Client-side latency.** The measurement includes the client, the network and the server. That is what a user experiences, and it is why the numbers here cannot be read as "the server takes 5.6 ms".
- **A sequence header.** The most common way to mis-measure an idempotent endpoint is to replay one id and measure the fast path. One flag avoids it.

## Limits

- One machine. The client competes with the server for CPU, so at these rates the client is part of the bottleneck.
- No ramp, no open-loop rate, no distributed load. One process, one endpoint.
- HTTP/1.1 through `urllib`, no HTTP/2, no connection pooling tuning, no TLS session reuse.
- Run-to-run variation is a few percent: the POST path measured between 2,744 and 2,899 rps across runs. Treat these as the shape of the thing, not a benchmark.
- Only the error rate is a gate. There is no `--max-p95`, so a latency regression has to be read off the report rather than failed by it.

## Layout

```
loadprobe/client.py   the worker pool and the request loop
loadprobe/stats.py    percentiles, histogram buckets, the summary
loadprobe/report.py   the HTML report
loadprobe/cli.py      flags, output formats, the error-rate gate
tests/                22 tests, standard library only
docs/report.png       the screenshot above
```
