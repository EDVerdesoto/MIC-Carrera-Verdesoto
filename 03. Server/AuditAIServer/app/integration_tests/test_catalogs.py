from typing import Any

from fastapi.testclient import TestClient


def assert_list_response(response, endpoint: str) -> list[dict[str, Any]]:
    """
    Valida la respuesta general de un endpoint que devuelve una lista.
    """
    assert response.status_code == 200, (
        f"{endpoint} debía devolver 200, "
        f"pero devolvió {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert isinstance(response_data, list), (
        f"{endpoint} debía devolver una lista. "
        f"Respuesta recibida: {response_data}"
    )

    return response_data


def test_list_statuses(
    client: TestClient,
):
    """
    Verifica GET /catalog/statuses.

    Actualmente este endpoint es público porque el router
    no incluye una dependencia de autenticación.
    """
    response = client.get("/catalog/statuses")
    statuses = assert_list_response(response, "GET /catalog/statuses")

    assert len(statuses) > 0, (
        "El catálogo de estados está vacío."
    )

    required_fields = {
        "id",
        "name",
        "description",
    }

    for status in statuses:
        assert required_fields.issubset(status.keys())


def test_list_stations_contains_test_station(
    client: TestClient,
    station_id: int,
):
    """
    Verifica GET /catalog/stations y confirma que exista la estación 1.
    """
    response = client.get("/catalog/stations")
    stations = assert_list_response(response, "GET /catalog/stations")

    assert len(stations) > 0, (
        "El catálogo de estaciones está vacío."
    )

    required_fields = {
        "id",
        "name",
        "company",
    }

    for station in stations:
        assert required_fields.issubset(station.keys())

    matching_station = next(
        (
            station
            for station in stations
            if station["id"] == station_id
        ),
        None,
    )

    assert matching_station is not None, (
        f"No se encontró la estación configurada con ID {station_id}."
    )

    assert matching_station["name"].strip() != ""


def test_list_audit_types_contains_test_audit_type(
    client: TestClient,
    audit_type_id: int,
):
    """
    Verifica GET /catalog/audit-types y confirma que exista
    el tipo de auditoría utilizado en las pruebas.
    """
    response = client.get("/catalog/audit-types")
    audit_types = assert_list_response(
        response,
        "GET /catalog/audit-types",
    )

    assert len(audit_types) > 0, (
        "El catálogo de tipos de auditoría está vacío."
    )

    required_fields = {
        "id",
        "name",
        "description",
        "methodology",
        "samples_per_slot",
        "is_active",
    }

    for audit_type in audit_types:
        assert required_fields.issubset(audit_type.keys())

    matching_type = next(
        (
            audit_type
            for audit_type in audit_types
            if audit_type["id"] == audit_type_id
        ),
        None,
    )

    assert matching_type is not None, (
        "No se encontró el tipo de auditoría configurado "
        f"con ID {audit_type_id}."
    )

    assert matching_type["name"].strip() != ""
    assert isinstance(matching_type["samples_per_slot"], int)
    assert isinstance(matching_type["is_active"], bool)


def test_list_schedules_contains_hour_12(
    client: TestClient,
    auth_headers: dict[str, str],
    station_id: int,
    audit_type_id: int,
    test_hour: int,
):
    """
    Verifica GET /catalog/schedules/{station_id}/{audit_type_id}.
    """
    endpoint = (
        f"/catalog/schedules/{station_id}/{audit_type_id}"
    )

    response = client.get(
        endpoint,
        headers=auth_headers,
    )

    schedules = assert_list_response(
        response,
        f"GET {endpoint}",
    )

    assert len(schedules) > 0, (
        "No existen horarios configurados para la estación "
        f"{station_id} y el tipo de auditoría {audit_type_id}."
    )

    required_fields = {
        "id",
        "station_id",
        "audit_type_id",
        "scheduled_hour",
    }

    for schedule in schedules:
        assert required_fields.issubset(schedule.keys())

        assert schedule["station_id"] == station_id
        assert schedule["audit_type_id"] == audit_type_id
        assert 0 <= schedule["scheduled_hour"] <= 23

    matching_schedule = next(
        (
            schedule
            for schedule in schedules
            if schedule["scheduled_hour"] == test_hour
        ),
        None,
    )

    assert matching_schedule is not None, (
        f"No existe un horario configurado para las {test_hour}:00."
    )


def test_list_assignments(
    client: TestClient,
    auth_headers: dict[str, str],
):
    """
    Verifica GET /catalog/assignments.
    """
    response = client.get(
        "/catalog/assignments",
        headers=auth_headers,
    )

    assignments = assert_list_response(
        response,
        "GET /catalog/assignments",
    )

    required_fields = {
        "id",
        "station_id",
        "audit_type_id",
        "auditor_id",
        "status",
    }

    for assignment in assignments:
        assert required_fields.issubset(assignment.keys())
        assert isinstance(assignment["id"], int)
        assert isinstance(assignment["station_id"], int)
        assert isinstance(assignment["audit_type_id"], int)
        assert isinstance(assignment["auditor_id"], str)


def test_schedules_without_token_are_rejected(
    client: TestClient,
    station_id: int,
    audit_type_id: int,
):
    """
    Verifica que el catálogo de horarios sí requiera autenticación.
    """
    response = client.get(
        f"/catalog/schedules/{station_id}/{audit_type_id}"
    )

    assert response.status_code in {401, 403}


def test_assignments_without_token_are_rejected(
    client: TestClient,
):
    """
    Verifica que las asignaciones no puedan consultarse sin token.
    """
    response = client.get("/catalog/assignments")

    assert response.status_code in {401, 403}