from __future__ import annotations

import argparse
import csv
import json
import os
import subprocess
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv


ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"


def load_config() -> dict:
    selenium_env = ROOT.parent / "auditai-selenium" / ".env"
    if selenium_env.exists():
        load_dotenv(selenium_env, override=False)
    load_dotenv(ROOT / ".env", override=True)

    return {
        "base_url": os.getenv("BASE_URL", "http://localhost:5173").rstrip("/"),
        "users": int(os.getenv("PERF_USERS", "5")),
        "spawn_rate": float(os.getenv("PERF_SPAWN_RATE", "1")),
        "run_time": os.getenv("PERF_RUN_TIME", "30s"),
        "expected_p95_ms": int(os.getenv("PERF_EXPECTED_P95_MS", "2500")),
    }


def parse_args(config: dict) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Prueba de rendimiento AuditAI con Locust.")
    parser.add_argument("--users", type=int, default=config["users"], help="Usuarios concurrentes.")
    parser.add_argument("--spawn-rate", type=float, default=config["spawn_rate"], help="Usuarios por segundo.")
    parser.add_argument("--run-time", default=config["run_time"], help="Duracion de la prueba. Ej: 30s, 1m, 5m.")
    parser.add_argument("--p95", type=int, default=config["expected_p95_ms"], help="Umbral p95 esperado en ms.")
    return parser.parse_args()


def read_stats(csv_path: Path) -> dict:
    with csv_path.open(newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    total = next(row for row in rows if row["Name"] == "Aggregated")
    return total


@dataclass
class Summary:
    generated_at: str
    base_url: str
    users: int
    spawn_rate: float
    run_time: str
    expected_p95_ms: int
    requests: int
    failures: int
    requests_per_second: float
    avg_ms: float
    min_ms: float
    max_ms: float
    median_ms: float
    p95_ms: float
    p99_ms: float
    passed_threshold: bool


def build_summary_html(summary: Summary, locust_report: Path, output: Path) -> None:
    status = "PASO" if summary.passed_threshold else "NO PASO"
    status_color = "#16a34a" if summary.passed_threshold else "#dc2626"
    rows = "".join(f"<tr><th>{key}</th><td>{value}</td></tr>" for key, value in asdict(summary).items())
    html = f"""<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <title>Reporte de Rendimiento AuditAI - Locust</title>
  <style>
    body {{ margin:0; font-family:Arial, sans-serif; background:#f8fafc; color:#0f172a; }}
    header {{ background:#0f172a; color:white; padding:28px 36px; }}
    main {{ padding:28px 36px 48px; }}
    .status {{ display:inline-block; background:{status_color}; color:white; border-radius:999px; padding:5px 12px; font-weight:700; }}
    .grid {{ display:grid; grid-template-columns:repeat(4, minmax(140px, 1fr)); gap:12px; margin:20px 0; }}
    .metric {{ background:white; border:1px solid #e2e8f0; border-radius:8px; padding:16px; }}
    .metric b {{ display:block; font-size:26px; }}
    table {{ width:100%; border-collapse:collapse; background:white; border:1px solid #e2e8f0; border-radius:8px; overflow:hidden; }}
    th, td {{ padding:12px; border-bottom:1px solid #e2e8f0; text-align:left; }}
    th {{ width:230px; background:#f1f5f9; color:#475569; }}
    a {{ color:#0f766e; font-weight:700; }}
  </style>
</head>
<body>
  <header>
    <h1>Reporte de Rendimiento AuditAI - Locust</h1>
    <div>Resultado de umbral p95: <span class="status">{status}</span></div>
  </header>
  <main>
    <section class="grid">
      <div class="metric"><b>{summary.users}</b>Usuarios</div>
      <div class="metric"><b>{summary.p95_ms} ms</b>p95</div>
      <div class="metric"><b>{summary.requests_per_second}</b>Req/s</div>
      <div class="metric"><b>{summary.failures}</b>Fallos</div>
    </section>
    <p>Reporte completo Locust: <a href="{locust_report.as_posix()}">abrir dashboard</a></p>
    <table>{rows}</table>
  </main>
</body>
</html>"""
    output.write_text(html, encoding="utf-8")


def run_locust(config: dict, args: argparse.Namespace) -> Summary:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_dir = REPORTS / timestamp
    run_dir.mkdir(parents=True, exist_ok=True)

    html_report = run_dir / "locust_report.html"
    csv_prefix = run_dir / "locust"
    command = [
        sys.executable,
        "-m",
        "locust",
        "-f",
        str(ROOT / "locustfile.py"),
        "--headless",
        "--host",
        config["base_url"],
        "--users",
        str(args.users),
        "--spawn-rate",
        str(args.spawn_rate),
        "--run-time",
        args.run_time,
        "--stop-timeout",
        "30",
        "--html",
        str(html_report),
        "--csv",
        str(csv_prefix),
        "--expected-p95-ms",
        str(args.p95),
    ]

    env = os.environ.copy()
    env["BASE_URL"] = config["base_url"]
    env["PERF_EXPECTED_P95_MS"] = str(args.p95)

    completed = subprocess.run(command, cwd=ROOT, env=env, text=True)
    stats = read_stats(Path(f"{csv_prefix}_stats.csv"))
    p95 = float(stats["95%"])
    failures = int(stats["Failure Count"])
    summary = Summary(
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        base_url=config["base_url"],
        users=args.users,
        spawn_rate=args.spawn_rate,
        run_time=args.run_time,
        expected_p95_ms=args.p95,
        requests=int(stats["Request Count"]),
        failures=failures,
        requests_per_second=round(float(stats["Requests/s"]), 2),
        avg_ms=round(float(stats["Average Response Time"]), 2),
        min_ms=round(float(stats["Min Response Time"]), 2),
        max_ms=round(float(stats["Max Response Time"]), 2),
        median_ms=round(float(stats["50%"]), 2),
        p95_ms=p95,
        p99_ms=round(float(stats["99%"]), 2),
        passed_threshold=completed.returncode == 0 and failures == 0 and p95 <= args.p95,
    )
    (run_dir / "summary.json").write_text(json.dumps(asdict(summary), indent=2), encoding="utf-8")
    build_summary_html(summary, html_report, run_dir / "reporte_rendimiento.html")
    print(json.dumps(asdict(summary), indent=2))
    print(f"Reporte resumen: {run_dir / 'reporte_rendimiento.html'}")
    print(f"Reporte Locust: {html_report}")
    return summary


def main() -> int:
    config = load_config()
    args = parse_args(config)
    summary = run_locust(config, args)
    return 0 if summary.passed_threshold else 1


if __name__ == "__main__":
    raise SystemExit(main())
