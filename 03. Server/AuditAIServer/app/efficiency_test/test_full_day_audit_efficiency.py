"""
Medición automatizada de tiempos del endpoint de auditoría de día completo.

Ejecución desde la raíz del backend:
    python -m app.efficiency_test.run_full_day_audit_efficiency

El script:
1. Inicia sesión en POST /users/login.
2. Obtiene el access_token.
3. Ejecuta secuencialmente:
       POST /audit/execute-full-day/{station_id}/{audit_type_id}
4. Recorre todas las fechas entre 2026-06-10 y 2026-07-10, inclusive.
5. Guarda resultados individuales en CSV y el resumen en JSON.
"""

from __future__ import annotations

import csv
import json
import math
import os
import statistics
import sys
import time
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

import httpx
from dotenv import load_dotenv


STANDARD_TIME_SECONDS = 240.0
DEFAULT_BASE_URL = "http://127.0.0.1:8000"
DEFAULT_START_DATE = date(2026, 6, 10)
DEFAULT_END_DATE = date(2026, 7, 10)
DEFAULT_TIMEOUT_SECONDS = 900.0


@dataclass
class AuditExecutionResult:
    execution_number: int
    audit_date: str
    started_at_utc: str
    finished_at_utc: str
    elapsed_seconds: float
    status_code: int | None
    success: bool
    response_excerpt: str
    error: str | None


def load_project_env() -> None:
    """Carga el .env buscando desde el archivo hacia la raíz del proyecto."""
    load_dotenv()

    for parent in Path(__file__).resolve().parents:
        env_file = parent / ".env"
        if env_file.exists():
            load_dotenv(env_file, override=False)
            return


def required_env(name: str) -> str:
    value = os.getenv(name)
    if value is None or not value.strip():
        raise RuntimeError(f"Falta la variable obligatoria {name} en el archivo .env.")
    return value.strip()


def optional_int_env(name: str) -> int | None:
    value = os.getenv(name)
    if value is None or not value.strip():
        return None

    try:
        return int(value)
    except ValueError as exc:
        raise RuntimeError(f"{name} debe ser un número entero.") from exc


def parse_date_env(name: str, default: date) -> date:
    value = os.getenv(name, default.isoformat()).strip()

    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise RuntimeError(
            f"{name} debe tener formato YYYY-MM-DD. Valor recibido: {value!r}"
        ) from exc


def parse_bool_env(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default

    return value.strip().lower() in {"1", "true", "yes", "y", "si", "sí"}


def iter_dates(start_date: date, end_date: date) -> Iterator[date]:
    if end_date < start_date:
        raise ValueError("TEST_END_DATE no puede ser anterior a TEST_START_DATE.")

    current_date = start_date
    while current_date <= end_date:
        yield current_date
        current_date += timedelta(days=1)


def percentile(values: list[float], probability: float) -> float:
    """Calcula un percentil mediante interpolación lineal."""
    if not values:
        raise ValueError("No hay valores para calcular el percentil.")

    ordered = sorted(values)

    if len(ordered) == 1:
        return ordered[0]

    position = (len(ordered) - 1) * probability
    lower_index = math.floor(position)
    upper_index = math.ceil(position)

    if lower_index == upper_index:
        return ordered[lower_index]

    weight = position - lower_index
    return (
        ordered[lower_index] * (1 - weight)
        + ordered[upper_index] * weight
    )


def response_excerpt(response: httpx.Response, max_length: int = 600) -> str:
    try:
        content = response.json()
        text = json.dumps(content, ensure_ascii=False)
    except ValueError:
        text = response.text

    return text.replace("\n", " ").strip()[:max_length]


def login_admin(
    client: httpx.Client,
    base_url: str,
    email: str,
    password: str,
) -> None:
    """
    Inicia sesión usando la estructura real de la API:

        POST /users/login
        {
            "email": "...",
            "password": "..."
        }

    La respuesta esperada contiene:
        access_token, token_type y user_id.
    """
    login_url = f"{base_url}/users/login"

    response = client.post(
        login_url,
        json={
            "email": email,
            "password": password,
        },
    )

    if response.status_code != 200:
        raise RuntimeError(
            "Falló el inicio de sesión. "
            f"HTTP {response.status_code}: {response_excerpt(response)}"
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise RuntimeError(
            "El endpoint /users/login no devolvió una respuesta JSON válida."
        ) from exc

    access_token = payload.get("access_token")
    token_type = payload.get("token_type", "bearer")

    if not isinstance(access_token, str) or not access_token.strip():
        raise RuntimeError(
            "La respuesta de /users/login no contiene un access_token válido."
        )

    client.headers.update(
        {
            "Authorization": f"{str(token_type).capitalize()} {access_token}",
            "Content-Type": "application/json",
        }
    )


def execute_full_day_audit(
    client: httpx.Client,
    base_url: str,
    station_id: int,
    audit_type_id: int,
    audit_date: date,
    optional_hour: int | None,
) -> tuple[httpx.Response, float]:
    """
    Ejecuta una auditoría de día completo y devuelve la respuesta junto con
    el tiempo total end-to-end medido en segundos.
    """
    audit_url = (
        f"{base_url}/audit/execute-full-day/"
        f"{station_id}/{audit_type_id}"
    )

    payload: dict[str, Any] = {
        "date": audit_date.isoformat(),
    }

    # Solo se envía si AuditExecutionRequest todavía declara hour como obligatorio.
    if optional_hour is not None:
        payload["hour"] = optional_hour

    started_counter = time.perf_counter()
    response = client.post(audit_url, json=payload)
    elapsed_seconds = time.perf_counter() - started_counter

    return response, elapsed_seconds


def build_summary(
    results: list[AuditExecutionResult],
    start_date: date,
    end_date: date,
) -> dict[str, Any]:
    successful_results = [result for result in results if result.success]
    failed_results = [result for result in results if not result.success]
    execution_times = [
        result.elapsed_seconds
        for result in successful_results
    ]

    summary: dict[str, Any] = {
        "test_configuration": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "inclusive_days": (end_date - start_date).days + 1,
            "standard_time_seconds": STANDARD_TIME_SECONDS,
            "execution_mode": "sequential",
            "authentication_included_in_measurement": False,
        },
        "requests": {
            "total": len(results),
            "successful": len(successful_results),
            "failed": len(failed_results),
        },
        "statistics": None,
    }

    if not execution_times:
        return summary

    mean_seconds = statistics.fmean(execution_times)
    median_seconds = statistics.median(execution_times)
    standard_deviation = (
        statistics.stdev(execution_times)
        if len(execution_times) > 1
        else 0.0
    )
    compliant_count = sum(
        elapsed <= STANDARD_TIME_SECONDS
        for elapsed in execution_times
    )

    summary["statistics"] = {
        "sample_size": len(execution_times),
        "mean_seconds": round(mean_seconds, 6),
        "mean_minutes": round(mean_seconds / 60, 6),
        "median_seconds": round(median_seconds, 6),
        "sample_standard_deviation_seconds": round(
            standard_deviation,
            6,
        ),
        "minimum_seconds": round(min(execution_times), 6),
        "maximum_seconds": round(max(execution_times), 6),
        "p95_seconds": round(percentile(execution_times, 0.95), 6),
        "executions_at_or_below_240_seconds": compliant_count,
        "compliance_percentage": round(
            compliant_count / len(execution_times) * 100,
            4,
        ),
        "mean_time_reduction_percentage": round(
            (
                (STANDARD_TIME_SECONDS - mean_seconds)
                / STANDARD_TIME_SECONDS
            )
            * 100,
            4,
        ),
    }

    return summary


def save_results(
    results: list[AuditExecutionResult],
    summary: dict[str, Any],
) -> tuple[Path, Path]:
    results_directory = Path(__file__).resolve().parent / "results"
    results_directory.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = results_directory / f"full_day_audit_times_{timestamp}.csv"
    json_path = results_directory / f"full_day_audit_summary_{timestamp}.json"

    fieldnames = list(AuditExecutionResult.__dataclass_fields__.keys())

    with csv_path.open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()

        for result in results:
            writer.writerow(asdict(result))

    with json_path.open("w", encoding="utf-8") as json_file:
        json.dump(
            {
                "generated_at_utc": datetime.now(timezone.utc).isoformat(),
                "summary": summary,
                "executions": [
                    asdict(result)
                    for result in results
                ],
            },
            json_file,
            ensure_ascii=False,
            indent=2,
        )

    return csv_path, json_path


def main() -> int:
    load_project_env()

    try:
        base_url = os.getenv(
            "TEST_BASE_URL",
            DEFAULT_BASE_URL,
        ).rstrip("/")

        admin_email = required_env("TEST_ADMIN_EMAIL")
        admin_password = required_env("TEST_ADMIN_PASSWORD")
        station_id = int(required_env("TEST_STATION_ID"))
        audit_type_id = int(required_env("TEST_AUDIT_TYPE_ID"))

        start_date = parse_date_env(
            "TEST_START_DATE",
            DEFAULT_START_DATE,
        )
        end_date = parse_date_env(
            "TEST_END_DATE",
            DEFAULT_END_DATE,
        )

        timeout_seconds = float(
            os.getenv(
                "TEST_REQUEST_TIMEOUT_SECONDS",
                str(DEFAULT_TIMEOUT_SECONDS),
            )
        )
        optional_hour = optional_int_env("TEST_AUDIT_HOUR")
        stop_on_error = parse_bool_env(
            "TEST_STOP_ON_ERROR",
            default=False,
        )

    except (RuntimeError, ValueError) as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 1

    dates_to_test = list(iter_dates(start_date, end_date))
    results: list[AuditExecutionResult] = []

    print("=" * 76)
    print("VALIDACIÓN DE EFICIENCIA: AUDITORÍA DE DÍA COMPLETO")
    print(f"API:              {base_url}")
    print(f"Login:            POST {base_url}/users/login")
    print(
        "Auditoría:        POST "
        f"{base_url}/audit/execute-full-day/"
        f"{station_id}/{audit_type_id}"
    )
    print(
        f"Rango:            {start_date.isoformat()} "
        f"a {end_date.isoformat()}"
    )
    print(f"Ejecuciones:      {len(dates_to_test)}")
    print(f"Tiempo estándar:  {STANDARD_TIME_SECONDS:.0f} segundos")
    print("Modo:             secuencial")
    print("=" * 76)

    timeout = httpx.Timeout(timeout_seconds)
    limits = httpx.Limits(
        max_connections=1,
        max_keepalive_connections=1,
    )

    try:
        with httpx.Client(
            timeout=timeout,
            limits=limits,
            follow_redirects=True,
        ) as client:
            print("\nAutenticando administrador...")
            login_admin(
                client=client,
                base_url=base_url,
                email=admin_email,
                password=admin_password,
            )
            print("Autenticación correcta.\n")

            for execution_number, audit_date in enumerate(
                dates_to_test,
                start=1,
            ):
                started_at = datetime.now(timezone.utc)
                status_code: int | None = None
                excerpt = ""
                error_message: str | None = None

                request_started_counter = time.perf_counter()

                try:
                    response, elapsed_seconds = execute_full_day_audit(
                        client=client,
                        base_url=base_url,
                        station_id=station_id,
                        audit_type_id=audit_type_id,
                        audit_date=audit_date,
                        optional_hour=optional_hour,
                    )

                    status_code = response.status_code
                    excerpt = response_excerpt(response)
                    success = 200 <= status_code < 300

                    if not success:
                        error_message = (
                            f"Respuesta HTTP no exitosa: {status_code}"
                        )

                except httpx.RequestError as exc:
                    elapsed_seconds = (
                        time.perf_counter()
                        - request_started_counter
                    )
                    success = False
                    error_message = (
                        f"{type(exc).__name__}: {exc}"
                    )

                finished_at = datetime.now(timezone.utc)

                result = AuditExecutionResult(
                    execution_number=execution_number,
                    audit_date=audit_date.isoformat(),
                    started_at_utc=started_at.isoformat(),
                    finished_at_utc=finished_at.isoformat(),
                    elapsed_seconds=round(elapsed_seconds, 6),
                    status_code=status_code,
                    success=success,
                    response_excerpt=excerpt,
                    error=error_message,
                )
                results.append(result)

                status_text = (
                    f"HTTP {status_code}"
                    if status_code is not None
                    else "SIN RESPUESTA"
                )
                result_text = "OK" if success else "ERROR"

                print(
                    f"[{execution_number:02d}/{len(dates_to_test):02d}] "
                    f"{audit_date.isoformat()} | "
                    f"{elapsed_seconds:10.4f} s | "
                    f"{status_text:<13} | "
                    f"{result_text}"
                )

                if not success and stop_on_error:
                    print(
                        "\nEjecución detenida porque "
                        "TEST_STOP_ON_ERROR=true."
                    )
                    break

    except RuntimeError as exc:
        print(f"\nNo se pudo iniciar la medición: {exc}", file=sys.stderr)
        return 1
    except httpx.RequestError as exc:
        print(
            f"\nNo se pudo conectar con la API: {exc}",
            file=sys.stderr,
        )
        return 1

    summary = build_summary(
        results=results,
        start_date=start_date,
        end_date=end_date,
    )
    csv_path, json_path = save_results(
        results=results,
        summary=summary,
    )

    print("\n" + "=" * 76)
    print("RESUMEN")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\nCSV:  {csv_path}")
    print(f"JSON: {json_path}")
    print("=" * 76)

    return 0 if summary["requests"]["failed"] == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
