from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from locust import HttpUser, between, events, task


ROOT = Path(__file__).resolve().parent
SELENIUM_ENV = ROOT.parent / "auditai-selenium" / ".env"

if SELENIUM_ENV.exists():
    load_dotenv(SELENIUM_ENV, override=False)
load_dotenv(ROOT / ".env", override=True)


def env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


THINK_MIN_SECONDS = env_int("PERF_THINK_TIME_MIN_MS", 250) / 1000
THINK_MAX_SECONDS = env_int("PERF_THINK_TIME_MAX_MS", 900) / 1000
INCIDENT_INSPECTION_ID = os.getenv("PERF_INCIDENT_INSPECTION_ID") or os.getenv("TEST_INCIDENT_INSPECTION_ID", "455")
AUDITOR_EMAIL = os.getenv("AUDITOR_EMAIL", "")
AUDITOR_PASSWORD = os.getenv("AUDITOR_PASSWORD", "")


@events.init_command_line_parser.add_listener
def add_custom_arguments(parser) -> None:
    parser.add_argument(
        "--expected-p95-ms",
        type=int,
        env_var="PERF_EXPECTED_P95_MS",
        default=2500,
        help="Umbral esperado para percentil 95 en milisegundos.",
    )


@events.quitting.add_listener
def enforce_threshold(environment, **_kwargs) -> None:
    stats = environment.stats.total
    p95 = stats.get_response_time_percentile(0.95) if stats.num_requests else 0
    expected = environment.parsed_options.expected_p95_ms
    if stats.num_failures > 0 or p95 > expected:
        environment.process_exit_code = 1
    else:
        environment.process_exit_code = 0


class AuditAIUser(HttpUser):
    wait_time = between(THINK_MIN_SECONDS, THINK_MAX_SECONDS)

    def on_start(self) -> None:
        if not AUDITOR_EMAIL or not AUDITOR_PASSWORD:
            raise RuntimeError("Faltan AUDITOR_EMAIL/AUDITOR_PASSWORD en .env")

        response = self.client.post(
            "/api/users/login",
            json={"email": AUDITOR_EMAIL, "password": AUDITOR_PASSWORD},
            name="01 Login auditor",
        )
        response.raise_for_status()
        token = response.json()["access_token"]
        self.client.headers.update({"Authorization": f"Bearer {token}"})

    @task(4)
    def listar_incidentes(self) -> None:
        with self.client.post(
            "/api/audit/list",
            json={"status": "INCIDENT"},
            name="02 Listar auditorias INCIDENT",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
                return
            try:
                data = response.json()
            except ValueError:
                response.failure("Respuesta no es JSON")
                return
            if not isinstance(data, list):
                response.failure("La respuesta no es una lista")

    @task(3)
    def ver_detalle_incidente(self) -> None:
        with self.client.get(
            f"/api/audit/{INCIDENT_INSPECTION_ID}/details",
            name="03 Detalle auditoria incidente",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
                return
            try:
                data = response.json()
            except ValueError:
                response.failure("Respuesta no es JSON")
                return
            if "trays" not in data:
                response.failure("No contiene trays")

    @task(1)
    def preview_exportacion(self) -> None:
        with self.client.post(
            "/api/audit/export-preview",
            json={"status": "INCIDENT"},
            name="04 Preview exportacion",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
