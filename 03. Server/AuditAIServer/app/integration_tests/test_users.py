import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient


def get_assignments(
    client: TestClient,
    auth_headers: dict[str, str],
) -> list[dict[str, Any]]:
    """
    Obtiene las asignaciones actuales desde el endpoint real.
    """
    response = client.get(
        "/catalog/assignments",
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "GET /catalog/assignments debía devolver 200. "
        f"Código recibido: {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    assignments = response.json()

    assert isinstance(assignments, list)

    return assignments


def find_assignment(
    assignments: list[dict[str, Any]],
    user_id: str,
    station_id: int,
    audit_type_id: int,
) -> dict[str, Any] | None:
    """
    Busca una asignación específica dentro de una lista.
    """
    return next(
        (
            assignment
            for assignment in assignments
            if str(assignment.get("auditor_id")) == str(user_id)
            and assignment.get("station_id") == station_id
            and assignment.get("audit_type_id") == audit_type_id
        ),
        None,
    )


def remove_assignment(
    client: TestClient,
    auth_headers: dict[str, str],
    user_id: str,
    station_id: int,
    audit_type_id: int,
):
    """
    Elimina una asignación utilizando el endpoint real.
    """
    return client.request(
        method="DELETE",
        url="/users/remove-assignment",
        json={
            "user_id": user_id,
            "station_id": station_id,
            "audit_type_id": audit_type_id,
        },
        headers=auth_headers,
    )


def test_list_users_contains_authenticated_admin(
    client: TestClient,
    auth_headers: dict[str, str],
    admin_user_id: str,
):
    """
    Verifica GET /users/list y comprueba que el administrador
    autenticado aparezca entre los usuarios registrados.
    """
    response = client.get(
        "/users/list",
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "GET /users/list debía devolver 200. "
        f"Código recibido: {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    users = response.json()

    assert isinstance(users, list), (
        "GET /users/list debía devolver una lista."
    )

    assert len(users) > 0, (
        "GET /users/list devolvió una lista vacía."
    )

    admin_user = next(
        (
            user
            for user in users
            if str(user.get("id")) == str(admin_user_id)
        ),
        None,
    )

    assert admin_user is not None, (
        "El administrador autenticado no aparece "
        "en GET /users/list."
    )

    assert admin_user.get("role") == "admin", (
        "El usuario autenticado debía tener el rol admin, "
        f"pero tiene: {admin_user.get('role')}"
    )

    assert admin_user.get("full_name") is not None


def test_update_admin_role_without_changing_permissions(
    client: TestClient,
    auth_headers: dict[str, str],
    admin_user_id: str,
):
    """
    Verifica PUT /users/{user_id}/role.

    Se asigna nuevamente el rol 'admin' al administrador para probar
    el endpoint sin retirar sus permisos ni bloquear las demás pruebas.
    """
    response = client.put(
        f"/users/{admin_user_id}/role",
        json={
            "new_role": "admin",
        },
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "PUT /users/{user_id}/role debía devolver 200. "
        f"Código recibido: {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert response_data.get("code") == "S005", (
        "El endpoint de actualización de rol no devolvió "
        "el código de éxito esperado S005. "
        f"Respuesta: {response_data}"
    )

    list_response = client.get(
        "/users/list",
        headers=auth_headers,
    )

    assert list_response.status_code == 200

    updated_admin = next(
        (
            user
            for user in list_response.json()
            if str(user.get("id")) == str(admin_user_id)
        ),
        None,
    )

    assert updated_admin is not None
    assert updated_admin.get("role") == "admin"


def test_update_nonexistent_user_returns_404(
    client: TestClient,
    auth_headers: dict[str, str],
):
    """
    Verifica que la actualización de un usuario inexistente
    produzca un error controlado.
    """
    nonexistent_user_id = str(uuid.uuid4())

    response = client.put(
        f"/users/{nonexistent_user_id}/role",
        json={
            "new_role": "auditor",
        },
        headers=auth_headers,
    )

    assert response.status_code == 404, (
        "La actualización de un usuario inexistente debía devolver 404, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert response_data["detail"]["code"] == "U002"


def test_assign_station_to_admin(
    client: TestClient,
    auth_headers: dict[str, str],
    admin_user_id: str,
    station_id: int,
    audit_type_id: int,
):
    """
    Verifica POST /users/assign-station utilizando el administrador.

    La persistencia de la asignación se comprueba posteriormente
    mediante GET /catalog/assignments.
    """
    assignments_before = get_assignments(
        client,
        auth_headers,
    )

    existing_assignment = find_assignment(
        assignments=assignments_before,
        user_id=admin_user_id,
        station_id=station_id,
        audit_type_id=audit_type_id,
    )

    assignment_existed_before = existing_assignment is not None

    payload = {
        "user_id": admin_user_id,
        "station_id": station_id,
        "audit_type_id": audit_type_id,
    }

    try:
        response = client.post(
            "/users/assign-station",
            json=payload,
            headers=auth_headers,
        )

        assert response.status_code == 200, (
            "POST /users/assign-station debía devolver 200. "
            f"Código recibido: {response.status_code}. "
            f"Respuesta: {response.text}"
        )

        # La respuesta directa del POST no tiene un response_model
        # definido, por lo que la persistencia se comprueba mediante
        # el endpoint de consulta de asignaciones.
        assignments_after = get_assignments(
            client,
            auth_headers,
        )

        saved_assignment = find_assignment(
            assignments=assignments_after,
            user_id=admin_user_id,
            station_id=station_id,
            audit_type_id=audit_type_id,
        )

        assert saved_assignment is not None, (
            "POST /users/assign-station devolvió 200, pero la "
            "asignación no aparece en GET /catalog/assignments."
        )

        assert str(saved_assignment["auditor_id"]) == str(
            admin_user_id
        )

        assert saved_assignment["station_id"] == station_id
        assert saved_assignment["audit_type_id"] == audit_type_id
        assert saved_assignment["status"] == "ACTIVE"

    finally:
        # Conserva las asignaciones que ya existían antes de la prueba.
        # Solo elimina la asignación cuando fue creada por este test.
        if not assignment_existed_before:
            remove_response = remove_assignment(
                client=client,
                auth_headers=auth_headers,
                user_id=admin_user_id,
                station_id=station_id,
                audit_type_id=audit_type_id,
            )

            assert remove_response.status_code == 200, (
                "La asignación fue creada correctamente, pero no pudo "
                "eliminarse durante la limpieza de la prueba. "
                f"Respuesta: {remove_response.text}"
            )

def test_remove_station_assignment_from_admin(
    client: TestClient,
    auth_headers: dict[str, str],
    admin_user_id: str,
    station_id: int,
    audit_type_id: int,
):
    """
    Verifica DELETE /users/remove-assignment.

    La prueba solo elimina una asignación creada por ella misma.
    Si el administrador ya tenía esa asignación, se omite para evitar
    borrar una configuración preexistente.
    """
    assignments_before = get_assignments(
        client,
        auth_headers,
    )

    existing_assignment = find_assignment(
        assignments=assignments_before,
        user_id=admin_user_id,
        station_id=station_id,
        audit_type_id=audit_type_id,
    )

    if existing_assignment is not None:
        pytest.skip(
            "El administrador ya tenía la asignación estación 1, "
            "tipo de auditoría 1. La prueba se omite para no borrar "
            "una configuración preexistente."
        )

    assignment_payload = {
        "user_id": admin_user_id,
        "station_id": station_id,
        "audit_type_id": audit_type_id,
    }

    assign_response = client.post(
        "/users/assign-station",
        json=assignment_payload,
        headers=auth_headers,
    )

    assert assign_response.status_code == 200, (
        "No fue posible preparar la asignación temporal "
        "para probar su eliminación. "
        f"Respuesta: {assign_response.text}"
    )

    remove_response = remove_assignment(
        client=client,
        auth_headers=auth_headers,
        user_id=admin_user_id,
        station_id=station_id,
        audit_type_id=audit_type_id,
    )

    assert remove_response.status_code == 200, (
        "DELETE /users/remove-assignment debía devolver 200. "
        f"Código recibido: {remove_response.status_code}. "
        f"Respuesta: {remove_response.text}"
    )

    response_data = remove_response.json()

    assert response_data.get("code") == "S002"

    assignments_after = get_assignments(
        client,
        auth_headers,
    )

    removed_assignment = find_assignment(
        assignments=assignments_after,
        user_id=admin_user_id,
        station_id=station_id,
        audit_type_id=audit_type_id,
    )

    assert removed_assignment is None, (
        "La asignación continúa apareciendo después "
        "de ejecutar DELETE /users/remove-assignment."
    )


def test_remove_nonexistent_assignment_returns_404(
    client: TestClient,
    auth_headers: dict[str, str],
    station_id: int,
    audit_type_id: int,
):
    """
    Verifica el comportamiento cuando se intenta eliminar
    una asignación inexistente.
    """
    nonexistent_user_id = str(uuid.uuid4())

    response = remove_assignment(
        client=client,
        auth_headers=auth_headers,
        user_id=nonexistent_user_id,
        station_id=station_id,
        audit_type_id=audit_type_id,
    )

    assert response.status_code == 404, (
        "Eliminar una asignación inexistente debía devolver 404, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert response_data["detail"]["code"] == "U003"


def test_user_list_without_token_is_rejected(
    client: TestClient,
):
    """
    Verifica que GET /users/list no sea accesible sin autenticación.
    """
    response = client.get("/users/list")

    assert response.status_code in {401, 403}, (
        "GET /users/list debía rechazar una solicitud sin token, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )


def test_update_role_without_token_is_rejected(
    client: TestClient,
    admin_user_id: str,
):
    """
    Verifica que el endpoint de actualización de roles
    requiera autenticación.
    """
    response = client.put(
        f"/users/{admin_user_id}/role",
        json={
            "new_role": "admin",
        },
    )

    assert response.status_code in {401, 403}, (
        "PUT /users/{user_id}/role debía rechazar una solicitud "
        "sin token."
    )