from fastapi.testclient import TestClient


def test_root_endpoint_returns_success(client: TestClient):
    """
    Verifica que el endpoint principal del servidor se encuentre disponible.
    """
    response = client.get("/")

    assert response.status_code == 200, (
        "El endpoint GET / debía devolver 200, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )


def test_root_endpoint_returns_expected_message(client: TestClient):
    """
    Verifica que el endpoint principal devuelva el mensaje configurado.
    """
    response = client.get("/")

    response_data = response.json()

    assert response_data == {
        "mensaje": "Server is running correctly"
    }, (
        "La respuesta de GET / no coincide con la estructura esperada. "
        f"Respuesta recibida: {response_data}"
    )


def test_root_endpoint_returns_json(client: TestClient):
    """
    Verifica que el servidor responda utilizando contenido JSON.
    """
    response = client.get("/")

    content_type = response.headers.get("content-type", "")

    assert "application/json" in content_type, (
        "El endpoint GET / debía devolver contenido JSON, "
        f"pero devolvió: {content_type}"
    )


def test_openapi_documentation_is_available(client: TestClient):
    """
    Verifica que FastAPI pueda generar correctamente su especificación OpenAPI.
    Esto también ayuda a detectar errores en routers, schemas o endpoints.
    """
    response = client.get("/openapi.json")

    assert response.status_code == 200, (
        "La especificación OpenAPI no se pudo generar. "
        f"Código: {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert response_data.get("info", {}).get("title") == "AuditAI System API"
    assert "paths" in response_data
    assert "/" in response_data["paths"]


def test_swagger_documentation_is_available(client: TestClient):
    """
    Verifica que la documentación Swagger se encuentre habilitada.
    """
    response = client.get("/docs")

    assert response.status_code == 200, (
        "La documentación Swagger no está disponible. "
        f"Código recibido: {response.status_code}"
    )

    assert "text/html" in response.headers.get("content-type", "")