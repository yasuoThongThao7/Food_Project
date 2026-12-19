"""Build a standalone HTML report from Locust CSV exports.

Usage:
  python scripts/report_locust.py --input-dir locust-results --output locust-results/report.html
"""

from __future__ import annotations

import argparse
import csv
import html
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def number(row: dict[str, str], *keys: str) -> float:
    for key in keys:
        value = row.get(key, "")
        if value and value not in {"N/A", "--"}:
            try:
                return float(value)
            except ValueError:
                continue
    return 0.0


def fmt(value: float, digits: int = 2) -> str:
    return f"{value:,.{digits}f}"


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def find_aggregate(rows: list[dict[str, str]]) -> dict[str, str]:
    for row in rows:
        if row.get("Name", "").strip().lower() == "aggregated":
            return row
    return {}


def svg_chart(
    title: str,
    series: list[tuple[str, list[float], str]],
    width: int = 720,
    height: int = 210,
) -> str:
    values = [value for _, points, _ in series for value in points]
    if not values:
        return f'<div class="empty-chart">No history data for {esc(title)}</div>'

    left, top, right, bottom = 46, 26, width - 18, height - 34
    plot_width, plot_height = right - left, bottom - top
    maximum = max(values)
    if maximum <= 0:
        maximum = 1
    grid = []
    for index in range(5):
        y = top + plot_height * index / 4
        label = maximum * (4 - index) / 4
        grid.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" '
            f'class="grid"/><text x="{left - 8}" y="{y + 4:.1f}" '
            f'text-anchor="end" class="axis">{fmt(label, 0)}</text>'
        )

    paths = []
    for label, points, color in series:
        if not points:
            continue
        count = len(points)
        coordinates = []
        for index, value in enumerate(points):
            x = left + (plot_width * index / max(count - 1, 1))
            y = bottom - (plot_height * value / maximum)
            coordinates.append(f"{x:.1f},{y:.1f}")
        paths.append(
            f'<polyline points="{" ".join(coordinates)}" fill="none" '
            f'stroke="{color}" stroke-width="2.5"><title>{esc(label)}</title></polyline>'
        )
    legends = " ".join(
        f'<span><i style="background:{color}"></i>{esc(label)}</span>'
        for label, points, color in series
        if points
    )
    return (
        f'<div class="chart"><h4>{esc(title)}</h4><svg viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{esc(title)}">{ "".join(grid) }'
        f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" class="axis-line"/>'
        f'{"".join(paths)}</svg><div class="legend">{legends}</div></div>'
    )


def _series_for_history(path: Path) -> tuple[list[float], list[float], list[float], list[int]]:
    if not path.exists():
        return [], [], [], []
    rows = read_csv(path)
    aggregate_rows = [
        row for row in rows if row.get("Name", "").strip().lower() == "aggregated"
    ]
    if not aggregate_rows:
        return [], [], [], []
    aggregate_rows.sort(key=lambda row: number(row, "Timestamp"))
    return (
        [number(row, "95%") for row in aggregate_rows],
        [number(row, "Requests/s") for row in aggregate_rows],
        [number(row, "Failures/s") for row in aggregate_rows],
        [int(number(row, "User Count")) for row in aggregate_rows],
    )


def build_report(input_dir: Path, output: Path, title: str) -> int:
    stats_files = sorted(
        path
        for path in input_dir.rglob("*_stats.csv")
        if not path.name.endswith("_stats_history.csv")
    )
    if not stats_files:
        raise FileNotFoundError(f"No Locust *_stats.csv files found under {input_dir}")

    manifest_path = input_dir / "manifest.json"
    manifest = (
        json.loads(manifest_path.read_text(encoding="utf-8-sig"))
        if manifest_path.exists()
        else {}
    )
    environment_rows = "".join(
        f"<tr><th>{esc(key.replace('_', ' ').title())}</th><td>{esc(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False))}</td></tr>"
        for key, value in manifest.items()
        if key != "runs"
    )
    run_configs = {
        row.get("name"): row
        for row in manifest.get("runs", [])
        if isinstance(row, dict) and row.get("name")
    }

    runs: list[dict[str, Any]] = []
    endpoint_rows: list[str] = []
    failure_rows: list[str] = []
    charts: list[str] = []

    for stats_path in stats_files:
        rows = read_csv(stats_path)
        aggregate = find_aggregate(rows)
        run_name = stats_path.name.removesuffix("_stats.csv")
        requests = number(aggregate, "Request Count")
        failures = number(aggregate, "Failure Count")
        avg = number(aggregate, "Average Response Time")
        median = number(aggregate, "Median Response Time")
        p95 = number(aggregate, "95%")
        p99 = number(aggregate, "99%")
        rps = number(aggregate, "Requests/s")
        fail_rate = 100 * failures / requests if requests else 0
        runs.append(
            {
                "name": run_name,
                "requests": requests,
                "failures": failures,
                "fail_rate": fail_rate,
                "avg": avg,
                "median": median,
                "p95": p95,
                "p99": p99,
                "rps": rps,
            }
        )

        for row in rows:
            if row.get("Name", "").strip().lower() == "aggregated":
                continue
            endpoint_rows.append(
                "<tr>"
                f"<td>{esc(run_name)}</td><td>{esc(row.get('Type', ''))}</td>"
                f"<td>{esc(row.get('Name', ''))}</td>"
                f"<td>{fmt(number(row, 'Request Count'), 0)}</td>"
                f"<td>{fmt(number(row, 'Failure Count'), 0)}</td>"
                f"<td>{fmt(number(row, 'Average Response Time'))}</td>"
                f"<td>{fmt(number(row, 'Median Response Time'))}</td>"
                f"<td>{fmt(number(row, '95%'))}</td><td>{fmt(number(row, '99%'))}</td>"
                f"<td>{fmt(number(row, 'Requests/s'), 3)}</td></tr>"
            )

        history_path = stats_path.with_name(
            stats_path.name.removesuffix("_stats.csv") + "_stats_history.csv"
        )
        p95_series, rps_series, fail_series, users_series = _series_for_history(history_path)
        charts.append(
            f'<section class="run"><h3>{esc(run_name)}</h3>'
            f'<div class="charts">{svg_chart("P95 response time (ms)", [("P95", p95_series, "#6d5dfc")])}'
            f'{svg_chart("Requests and failures per second", [("Requests/s", rps_series, "#12805c"), ("Failures/s", fail_series, "#db3c4b")])}'
            f'{svg_chart("Virtual users", [("Users", [float(value) for value in users_series], "#e69b19")])}'
            "</div></section>"
        )

        failures_path = stats_path.with_name(
            stats_path.name.removesuffix("_stats.csv") + "_failures.csv"
        )
        if failures_path.exists():
            for failure in read_csv(failures_path):
                failure_rows.append(
                    "<tr>"
                    f"<td>{esc(run_name)}</td><td>{esc(failure.get('Method', ''))}</td>"
                    f"<td>{esc(failure.get('Name', ''))}</td>"
                    f"<td>{esc(failure.get('Error', ''))}</td>"
                    f"<td>{esc(failure.get('Occurrences', ''))}</td></tr>"
                )

    total_requests = sum(run["requests"] for run in runs)
    total_failures = sum(run["failures"] for run in runs)
    overall_fail_rate = 100 * total_failures / total_requests if total_requests else 0
    run_summary = "".join(
        "<tr>"
        f"<td>{esc(run['name'])}</td><td>{fmt(run['requests'], 0)}</td>"
        f"<td>{fmt(run['failures'], 0)}</td><td>{fmt(run['fail_rate'])}%</td>"
        f"<td>{fmt(run['avg'])}</td><td>{fmt(run['median'])}</td>"
        f"<td>{fmt(run['p95'])}</td><td>{fmt(run['p99'])}</td>"
        f"<td>{fmt(run['rps'], 3)}</td>"
        f"<td>{esc(run_configs.get(run['name'], {}).get('status', 'CSV found'))}</td></tr>"
        for run in runs
    )
    config_rows = "".join(
        "<tr>"
        f"<td>{esc(run.get('name', ''))}</td><td>{esc(run.get('tag', ''))}</td>"
        f"<td>{esc(run.get('users', ''))}</td><td>{esc(run.get('spawn_rate', ''))}</td>"
        f"<td>{esc(run.get('run_time', ''))}</td><td>{esc(run.get('wait', 'default'))}</td>"
        f"<td>{esc(run.get('status', 'planned'))}</td></tr>"
        for run in manifest.get("runs", [])
        if isinstance(run, dict)
    )
    if not failure_rows:
        failure_rows.append('<tr><td colspan="5" class="empty">No failures recorded.</td></tr>')
    if not endpoint_rows:
        endpoint_rows.append('<tr><td colspan="10" class="empty">No endpoint statistics found.</td></tr>')

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    environment_section = (
        f'<h2>Test environment</h2><div class="table-wrap"><table><tbody>{environment_rows}</tbody></table></div>'
        if environment_rows
        else ""
    )
    config_section = (
        '<h2>Test profiles</h2><div class="table-wrap"><table><thead><tr>'
        "<th>Run</th><th>Locust tag</th><th>Users</th><th>Spawn/s</th>"
        f"<th>Duration</th><th>Wait</th><th>Status</th></tr></thead><tbody>{config_rows}</tbody></table></div>"
        if config_rows
        else ""
    )
    document = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<style>
:root{{--ink:#1d2634;--muted:#667085;--line:#e4e8ef;--paper:#f5f7fb;--card:#fff}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--paper);color:var(--ink);font:14px/1.5 Segoe UI,Arial,sans-serif}}
main{{max-width:1440px;margin:0 auto;padding:30px}}h1{{margin:0 0 4px}}h2{{margin:34px 0 12px}}h3{{margin:18px 0 10px}}
.subtle,.note{{color:var(--muted)}}.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px;margin:22px 0}}
.card,.run{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px}}
.card strong{{display:block;font-size:23px;margin-top:3px}}.table-wrap{{overflow:auto;background:var(--card);border:1px solid var(--line);border-radius:10px}}
table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{padding:9px 11px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}}
th{{background:#f8f9fc;white-space:nowrap}}td{{overflow-wrap:anywhere}}.charts{{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:12px}}
.chart{{background:#fff;border:1px solid var(--line);border-radius:9px;padding:12px;min-width:0}}.chart h4{{margin:0 0 6px}}
svg{{width:100%;height:auto;display:block}}.grid{{stroke:#e9edf3;stroke-width:1}}.axis{{fill:#758094;font-size:11px}}
.axis-line{{stroke:#aab3c2;stroke-width:1}}.legend{{display:flex;gap:14px;color:var(--muted);font-size:12px}}
.legend i{{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px}}.empty,.empty-chart{{color:var(--muted);padding:16px}}
.note{{background:#fff9e8;border:1px solid #f1dfaa;border-radius:9px;padding:12px;margin:14px 0}}
@media(max-width:640px){{main{{padding:14px}}.charts{{grid-template-columns:1fr}}}}
</style></head><body><main>
<h1>{esc(title)}</h1><div class="subtle">Generated {esc(generated)} · Source: {esc(input_dir.resolve())}</div>
<div class="note">This report reflects the Locust CSV files found in the selected input directory. HTTP 400 for the 6 MiB image upload is expected because the API currently enforces a 5 MiB limit. Food search uses the implemented /api/foods?q=... route; /api/foods/search is not implemented.</div>
{environment_section}
<div class="cards">
<div class="card">Runs<strong>{len(runs)}</strong></div>
<div class="card">Total requests<strong>{fmt(total_requests, 0)}</strong></div>
<div class="card">Failures<strong>{fmt(total_failures, 0)} ({fmt(overall_fail_rate)}%)</strong></div>
<div class="card">Slowest run P95<strong>{fmt(max((run['p95'] for run in runs), default=0))} ms</strong></div>
</div>
<h2>Run summary</h2><div class="table-wrap"><table><thead><tr><th>Run</th><th>Requests</th><th>Failures</th><th>Failure rate</th><th>Avg ms</th><th>Median ms</th><th>P95 ms</th><th>P99 ms</th><th>Req/s</th><th>Status</th></tr></thead><tbody>{run_summary}</tbody></table></div>
{config_section}
<h2>Endpoint statistics</h2><div class="table-wrap"><table><thead><tr><th>Run</th><th>Method</th><th>Endpoint</th><th>Requests</th><th>Failures</th><th>Avg ms</th><th>Median ms</th><th>P95 ms</th><th>P99 ms</th><th>Req/s</th></tr></thead><tbody>{"".join(endpoint_rows)}</tbody></table></div>
<h2>Failures</h2><div class="table-wrap"><table><thead><tr><th>Run</th><th>Method</th><th>Endpoint</th><th>Error</th><th>Count</th></tr></thead><tbody>{"".join(failure_rows)}</tbody></table></div>
<h2>Time series</h2>{''.join(charts)}
<p class="subtle">Percentiles and rates are taken from Locust CSV exports. Charts use aggregate history rows when full-history CSV is available.</p>
</main></body></html>"""

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(document, encoding="utf-8")
    return len(runs)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=Path("locust-results"))
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--title", default="Food Guide API — Locust performance report")
    args = parser.parse_args()
    output = args.output or args.input_dir / "report.html"
    count = build_report(args.input_dir, output, args.title)
    print(f"Generated {output} from {count} Locust run(s).")


if __name__ == "__main__":
    main()
