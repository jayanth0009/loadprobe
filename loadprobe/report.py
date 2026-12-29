"""One self-contained HTML page: the numbers, a histogram and a per-second timeline."""
from __future__ import annotations

import datetime as _dt
import html
from typing import Dict

CSS = """
:root { --ink:#101828; --muted:#667085; --line:#e4e7ec; --good:#067647; --warn:#b54708; --bad:#b42318; --blue:#2e90fa; }
* { box-sizing:border-box; }
body { margin:0; padding:40px 44px 56px; max-width:1120px; color:var(--ink); background:#fff;
       font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; }
h1 { font-size:26px; margin:0 0 4px; letter-spacing:-0.01em; }
h2 { font-size:17px; margin:32px 0 12px; letter-spacing:-0.01em; }
.sub { color:var(--muted); font-size:13px; margin-bottom:24px; }
.sub code { background:#f2f4f7; padding:1px 5px; border-radius:4px; }
.cards { display:flex; gap:12px; flex-wrap:wrap; }
.card { border:1px solid var(--line); border-radius:10px; padding:12px 18px; min-width:132px; }
.card .label { font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }
.card .value { font-size:24px; font-weight:650; }
.card .note { font-size:12px; color:var(--muted); }
.good { color:var(--good); } .bad { color:var(--bad); } .warn { color:var(--warn); }
table { border-collapse:collapse; width:100%; font-size:14px; }
th,td { text-align:left; padding:8px 10px; border-bottom:1px solid var(--line); }
th { font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }
td.num,th.num { text-align:right; font-variant-numeric:tabular-nums; }
.mono { font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace; font-size:12.5px; }
.bar { height:14px; background:var(--blue); border-radius:3px; }
.track { background:#f2f4f7; border-radius:3px; }
footer { margin-top:34px; color:var(--muted); font-size:12px; }
"""


def _svg_histogram(rows, width=980, height=180) -> str:
    peak = max((count for _, count in rows), default=0) or 1
    slot = width / max(len(rows), 1)
    bars = []
    for index, (label, count) in enumerate(rows):
        bar_height = (count / peak) * (height - 56)
        x = index * slot + 6
        bars.append(
            f"<rect x='{x:.1f}' y='{height - 24 - bar_height:.1f}' width='{slot - 12:.1f}' "
            f"height='{bar_height:.1f}' fill='#2e90fa' rx='3'/>"
            f"<text x='{x + (slot - 12) / 2:.1f}' y='{height - 30 - bar_height:.1f}' text-anchor='middle' "
            f"font-size='11' fill='#475467'>{count}</text>"
            f"<text x='{x + (slot - 12) / 2:.1f}' y='{height - 6}' text-anchor='middle' "
            f"font-size='10' fill='#667085'>{html.escape(label.replace(' ms', ''))}</text>")
    return (f"<svg viewBox='0 0 {width} {height}' width='100%' height='{height}' role='img' "
            f"aria-label='latency histogram'>{''.join(bars)}</svg>")


def _svg_timeline(timeline, width=980, height=140) -> str:
    if not timeline:
        return ""
    peak = max(row["requests"] for row in timeline) or 1
    slot = width / len(timeline)
    bars = []
    for index, row in enumerate(timeline):
        bar_height = (row["requests"] / peak) * (height - 30)
        x = index * slot + 3
        bars.append(
            f"<rect x='{x:.1f}' y='{height - 20 - bar_height:.1f}' width='{slot - 6:.1f}' "
            f"height='{bar_height:.1f}' fill='#84caff' rx='2'/>")
    return (f"<svg viewBox='0 0 {width} {height}' width='100%' height='{height}' role='img' "
            f"aria-label='requests per second'>{''.join(bars)}</svg>")


def render(summary: Dict[str, object], target: str, method: str,
           generated_at: str | None = None) -> str:
    stamp = generated_at or _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    error_class = "bad" if summary["errors"] else "good"
    parts = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<title>Load test report</title>", f"<style>{CSS}</style></head><body>",
        "<h1>Load test report</h1>",
        (f"<div class='sub'><span class='mono'>{html.escape(method)} {html.escape(target)}</span> &middot; "
         f"{summary['requests']} requests in {summary['duration_s']} s &middot; generated {html.escape(stamp)}</div>"),
        "<div class='cards'>",
        (f"<div class='card'><div class='label'>Throughput</div><div class='value'>{summary['rps']}</div>"
         f"<div class='note'>requests per second</div></div>"),
        (f"<div class='card'><div class='label'>p50</div><div class='value'>{summary['p50_ms']} ms</div>"
         f"<div class='note'>median</div></div>"),
        (f"<div class='card'><div class='label'>p95</div><div class='value'>{summary['p95_ms']} ms</div>"
         f"<div class='note'>19 in 20 faster</div></div>"),
        (f"<div class='card'><div class='label'>p99</div><div class='value'>{summary['p99_ms']} ms</div>"
         f"<div class='note'>worst 1%</div></div>"),
        (f"<div class='card'><div class='label'>Errors</div>"
         f"<div class='value {error_class}'>{summary['errors']}</div>"
         f"<div class='note'>{summary['error_rate']}% of requests</div></div>"),
        "</div>",
        "<h2>Latency distribution</h2>",
        _svg_histogram(summary["histogram"]),
        "<h2>Responses</h2>",
        "<table><thead><tr><th>status</th><th class='num'>count</th><th class='num'>share</th>"
        "</tr></thead><tbody>",
    ]
    total = summary["requests"] or 1
    for status, count in sorted(summary["statuses"].items()):
        label = "no response" if status == 0 else str(status)
        parts.append(f"<tr><td class='mono'>{label}</td><td class='num'>{count}</td>"
                     f"<td class='num'>{100.0 * count / total:.1f}%</td></tr>")
    parts.append("</tbody></table>")

    parts.append("<h2>Requests per second</h2>")
    parts.append(_svg_timeline(summary["timeline"]))
    parts.append("<table><thead><tr><th>second</th><th class='num'>requests</th>"
                 "<th class='num'>p95 in that second</th></tr></thead><tbody>")
    for row in summary["timeline"][:30]:
        parts.append(f"<tr><td class='num'>{row['second']}</td><td class='num'>{row['requests']}</td>"
                     f"<td class='num'>{row['p95_ms']} ms</td></tr>")
    parts.append("</tbody></table>")
    parts.append("<footer>Percentiles use nearest rank, so every number quoted is a request that actually "
                 "happened. Latency is measured from this client, which means it includes the client, "
                 "the network and the server together.</footer>")
    parts.append("</body></html>")
    return "\n".join(parts)
