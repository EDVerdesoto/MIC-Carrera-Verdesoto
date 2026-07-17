from fastapi.testclient import TestClient


def test_admin_login_returns_access_token(
    login_response,
    admin_credentials: dict[str, str],
):
    """
    Verifica el inicio de sesión real del administrador mediante Supabase.
    """
    assert login_response.status_code == 200

    response_data = login_response.json()

    assert isinstance(response_data.get("access_token"), str)
    assert response_data["access_token"].strip() != ""
    assert response_data.get("token_type") == "bearer"
    assert isinstance(response_data.get("user_id"), str)

    assert admin_credentials["email"]


def test_admin_token_allows_access_to_protected_endpoint(
    client: TestClient,
    auth_headers: dict[str, str],
):
    """
    Verifica que el token obtenido permita consumir un endpoint
    protegido para administradores.
    """
    response = client.get(
        "/users/list",
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "El token del administrador no permitió acceder a GET /users/list. "
        f"Código: {response.status_code}. "
        f"Respuesta: {response.text}"
    )


def test_login_with_incorrect_password_returns_401(
    client: TestClient,
    admin_credentials: dict[str, str],
):
    """
    Verifica el rechazo de credenciales incorrectas.
    """
    response = client.post(
        "/users/login",
        json={
            "email": admin_credentials["email"],
            "password": admin_credentials["password"] + "_incorrecta",
        },
    )

    assert response.status_code == 401, (
        "El login con una contraseña incorrecta debía devolver 401, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert response_data["detail"]["code"] == "U005"


def test_login_with_invalid_email_format_returns_422(
    client: TestClient,
):
    """
    Verifica la validación de Pydantic sobre el correo electrónico.
    """
    response = client.post(
        "/users/login",
        json={
            "email": "correo-no-valido",
            "password": "ContraseñaPrueba123!",
        },
    )

    assert response.status_code == 422, (
        "Un correo con formato inválido debía devolver 422, "
        f"pero devolvió {response.status_code}."
    )


def test_protected_endpoint_without_token_is_rejected(
    client: TestClient,
):
    """
    Verifica que un endpoint administrativo no sea accesible
    sin encabezado Authorization.
    """
    response = client.get("/users/list")

    # Dependiendo de la versión de FastAPI/HTTPBearer,
    # la ausencia del token puede representarse como 401 o 403.
    assert response.status_code in {401, 403}, (
        "GET /users/list debía rechazar una solicitud sin token, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )


def test_protected_endpoint_with_invalid_token_returns_401(
    client: TestClient,
):
    """
    Verifica que un JWT inventado sea rechazado por el servidor.
    """
    response = client.get(
        "/users/list",
        headers={
            "Authorization": "Bearer token-invalido-para-prueba",
        },
    )

    assert response.status_code == 401, (
        "Un token inválido debía devolver 401, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )