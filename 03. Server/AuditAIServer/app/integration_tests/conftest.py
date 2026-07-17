import os
import sys
from pathlib import Path
from typing import Generator

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient


# ============================================================
# Configuración del proyecto
# ============================================================

# Ruta raíz de AuditAIServer/
PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Permite importar módulos como: from app.main import app
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Carga explícitamente el archivo AuditAIServer/.env
ENV_PATH = PROJECT_ROOT / ".env"
load_dotenv(dotenv_path=ENV_PATH, override=False)

# Integration tests must never launch the real automatic catch-up process.
os.environ["AUTO_AUDIT_ENABLED"] = "false"

# La importación debe realizarse después de cargar el .env,
# porque varios módulos leen variables durante su importación.
from app.main import app  # noqa: E402


# ============================================================
# Datos generales de las pruebas
# ============================================================

TEST_DATE = "2026-07-06"
TEST_HOUR = 12
TEST_STATION_ID = 1
TEST_AUDIT_TYPE_ID = 1


# ============================================================
# Cliente de FastAPI
# ============================================================

@pytest.fixture(scope="session")
def client() -> Generator[TestClient, None, None]:
    """
    Cliente compartido durante toda la ejecución.

    TestClient ejecuta los endpoints de FastAPI sin necesidad
    de levantar manualmente Uvicorn, pero utiliza los servicios,
    la base de datos y las integraciones configuradas realmente.
    """
    with TestClient(app) as test_client:
        yield test_client


# ============================================================
# Credenciales del administrador
# ============================================================

@pytest.fixture(scope="session")
def admin_credentials() -> dict[str, str]:
    """
    Obtiene las credenciales del administrador desde el archivo .env.
    """
    email = os.getenv("TEST_ADMIN_EMAIL")
    password = os.getenv("TEST_ADMIN_PASSWORD")

    missing_variables = []

    if not email:
        missing_variables.append("TEST_ADMIN_EMAIL")

    if not password:
        missing_variables.append("TEST_ADMIN_PASSWORD")

    if missing_variables:
        pytest.fail(
            "Faltan las siguientes variables en el archivo .env: "
            + ", ".join(missing_variables)
        )

    return {
        "email": email,
        "password": password,
    }


# ============================================================
# Inicio de sesión
# ============================================================

@pytest.fixture(scope="session")
def login_response(
    client: TestClient,
    admin_credentials: dict[str, str],
):
    """
    Ejecuta el endpoint real de inicio de sesión una sola vez.
    """
    response = client.post(
        "/users/login",
        json=admin_credentials,
    )

    if response.status_code != 200:
        pytest.fail(
            "No fue posible iniciar sesión como administrador.\n"
            f"Código recibido: {response.status_code}\n"
            f"Respuesta: {response.text}"
        )

    return response


@pytest.fixture(scope="session")
def admin_token(login_response) -> str:
    """
    Extrae y valida el token obtenido desde /users/login.
    """
    response_data = login_response.json()

    access_token = response_data.get("access_token")

    if not access_token:
        pytest.fail(
            "El endpoint /users/login respondió correctamente, "
            "pero no devolvió el campo 'access_token'."
        )

    return access_token


@pytest.fixture(scope="session")
def admin_user_id(login_response) -> str:
    """
    Obtiene el identificador del administrador autenticado.
    """
    response_data = login_response.json()

    user_id = response_data.get("user_id")

    if not user_id:
        pytest.fail(
            "El endpoint /users/login no devolvió el campo 'user_id'."
        )

    return user_id


@pytest.fixture(scope="session")
def auth_headers(admin_token: str) -> dict[str, str]:
    """
    Encabezado reutilizable para todos los endpoints protegidos.
    """
    return {
        "Authorization": f"Bearer {admin_token}",
    }


# ============================================================
# Parámetros del entorno de integración
# ============================================================

@pytest.fixture(scope="session")
def test_date() -> str:
    return TEST_DATE


@pytest.fixture(scope="session")
def test_hour() -> int:
    return TEST_HOUR


@pytest.fixture(scope="session")
def station_id() -> int:
    return TEST_STATION_ID


@pytest.fixture(scope="session")
def audit_type_id() -> int:
    return TEST_AUDIT_TYPE_ID


@pytest.fixture(scope="session")
def audit_test_data() -> dict:
    """
    Datos compartidos por las futuras pruebas de auditorías.
    """
    return {
        "date": TEST_DATE,
        "hour": TEST_HOUR,
        "station_id": TEST_STATION_ID,
        "audit_type_id": TEST_AUDIT_TYPE_ID,
    }
