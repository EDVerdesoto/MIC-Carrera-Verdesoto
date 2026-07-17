from typing import Any

import pytest
from fastapi.testclient import TestClient


VALID_AUDIT_STATUSES = {
    "NORMAL",
    "INCIDENT",
    "ERROR",
    "NO_VIDEO",
}

VALID_CORRECTION_STATUSES = {
    "PENDING",
    "CHECKED",
    "CORRECTED",
}


@pytest.fixture(scope="module")
def executed_audit(
    client: TestClient,
    auth_headers: dict[str, str],
    test_date: str,
    test_hour: int,
    station_id: int,
    audit_type_id: int,
) -> dict[str, Any]:
    """
    Reutiliza una auditoría existente para las pruebas de lectura y corrección.

    La ejecución horaria normal ya no crea muestras nuevas: únicamente
    reintenta estados ERROR o NO_VIDEO.
    """
    response = client.post(
        "/audit/page",
        json={
            "station_id": station_id,
            "audit_type_id": audit_type_id,
            "start_date": test_date,
            "end_date": test_date,
            "page": 1,
            "page_size": 100,
        },
        headers=auth_headers,
    )
    assert response.status_code == 200
    items = response.json()["items"]
    response_data = next(
        (item for item in items if item["scheduled_hour"] == test_hour),
        items[0] if items else None,
    )
    assert response_data is not None, "No existe una muestra para la fecha de integración."

    return {
        "response": response,
        "data": response_data,
        "inspection_id": int(response_data["inspection_id"]),
    }


def test_execute_hourly_audit_only_allows_retryable_samples(
    client: TestClient,
    auth_headers: dict[str, str],
    test_hour: int,
    station_id: int,
    audit_type_id: int,
):
    response = client.post(
        f"/audit/execute/{station_id}/{audit_type_id}",
        json={"date": "2000-01-01", "hour": test_hour},
        headers=auth_headers,
    )
    assert response.status_code == 409
    assert response.json()["code"] == "A011"


def test_list_audits_contains_executed_inspection(
    client: TestClient,
    auth_headers: dict[str, str],
    executed_audit: dict[str, Any],
    test_date: str,
    station_id: int,
    audit_type_id: int,
):
    """
    Verifica POST /audit/list y confirma que la inspección
    recién procesada haya sido persistida.
    """
    inspection_id = executed_audit["inspection_id"]

    response = client.post(
        "/audit/list",
        json={
            "station_id": station_id,
            "audit_type_id": audit_type_id,
            "start_date": test_date,
            "end_date": test_date,
            "status": None,
            "correction_status": None,
        },
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "POST /audit/list debía devolver 200. "
        f"Respuesta: {response.text}"
    )

    audits = response.json()

    assert isinstance(audits, list)

    matching_audit = next(
        (
            audit
            for audit in audits
            if audit["inspection_id"] == inspection_id
        ),
        None,
    )

    assert matching_audit is not None, (
        f"La inspección {inspection_id} fue creada, pero no aparece "
        "en POST /audit/list."
    )

    required_fields = {
        "inspection_id",
        "screenshot_url",
        "inspection_date",
        "station_name",
        "audit_type_name",
        "detected_defects",
        "status",
        "correction_status",
        "corrected_by_name",
        "corrected_at",
        "schedule_id",
    }

    assert required_fields.issubset(matching_audit.keys())

    assert matching_audit["inspection_date"] == test_date
    assert matching_audit["status"] in VALID_AUDIT_STATUSES
    assert (
        matching_audit["correction_status"]
        in VALID_CORRECTION_STATUSES
    )


def test_paginated_audits_and_statistics(
    client: TestClient,
    auth_headers: dict[str, str],
):
    response = client.post(
        "/audit/page",
        json={"page": 1, "page_size": 10},
        headers=auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) <= 10
    assert data["total"] >= len(data["items"])
    assert data["statistics"]["total"] == data["total"]

    statistics = client.post("/audit/statistics", json={}, headers=auth_headers)
    assert statistics.status_code == 200
    assert statistics.json()["total"] == data["total"]


def test_get_audit_details(
    client: TestClient,
    auth_headers: dict[str, str],
    executed_audit: dict[str, Any],
):
    """
    Verifica GET /audit/{inspection_id}/details.
    """
    inspection_id = executed_audit["inspection_id"]

    response = client.get(
        f"/audit/{inspection_id}/details",
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "GET /audit/{inspection_id}/details debía devolver 200. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert response_data["inspection_id"] == inspection_id
    assert isinstance(response_data["video_url"], str)
    assert isinstance(response_data["trays"], list)

    # En el flujo normal y en el flujo ERROR se almacenan
    # los nueve detalles de las bandejas.
    assert len(response_data["trays"]) == 9, (
        "La inspección debía contener nueve bandejas, "
        f"pero devolvió {len(response_data['trays'])}."
    )

    for tray in response_data["trays"]:
        assert {
            "detail_id",
            "category_name",
            "status",
        }.issubset(tray.keys())

        assert tray["status"] in {
            "PASS",
            "FAIL",
        }


def test_get_audit_image(
    client: TestClient,
    auth_headers: dict[str, str],
    executed_audit: dict[str, Any],
):
    """
    Verifica GET /audit/{inspection_id}/image y la extracción
    del frame desde el video de Gritsee.
    """
    inspection_id = executed_audit["inspection_id"]

    response = client.get(
        f"/audit/{inspection_id}/image",
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "GET /audit/{inspection_id}/image no pudo recuperar "
        "el frame de la auditoría. "
        f"Código: {response.status_code}. "
        f"Respuesta: {response.text}"
    )

    content_type = response.headers.get("content-type", "")

    assert "image/jpeg" in content_type, (
        "El endpoint de imagen debía devolver image/jpeg, "
        f"pero devolvió {content_type}."
    )

    assert len(response.content) > 1000, (
        "La imagen recuperada está vacía o tiene un tamaño inesperado."
    )

    assert response.content[:2] == b"\xff\xd8", (
        "La respuesta no contiene la cabecera binaria de un JPEG."
    )


def test_correct_inspection(
    client: TestClient,
    auth_headers: dict[str, str],
    executed_audit: dict[str, Any],
    station_id: int,
    audit_type_id: int,
    test_date: str,
):
    """
    Verifica PUT /audit/{inspection_id}/correct.

    Cambia temporalmente el estado de la primera bandeja y
    confirma el cambio consultando nuevamente los detalles.
    """
    inspection_id = executed_audit["inspection_id"]

    details_response = client.get(
        f"/audit/{inspection_id}/details",
        headers=auth_headers,
    )

    assert details_response.status_code == 200

    details_data = details_response.json()
    trays = details_data["trays"]

    assert len(trays) > 0

    first_tray = trays[0]
    original_status = first_tray["status"]

    new_status = (
        "PASS"
        if original_status == "FAIL"
        else "FAIL"
    )

    correction_payload = {
        "new_second": None,
        "correction_notes": (
            "Corrección realizada automáticamente durante "
            "la prueba de integración."
        ),
        "trays": [
            {
                "detail_id": first_tray["detail_id"],
                "new_status": new_status,
            }
        ],
    }

    response = client.put(
        f"/audit/{inspection_id}/correct",
        json=correction_payload,
        headers=auth_headers,
    )

    assert response.status_code == 200, (
        "PUT /audit/{inspection_id}/correct debía devolver 200. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()

    assert response_data["code"] == "S001"

    updated_details_response = client.get(
        f"/audit/{inspection_id}/details",
        headers=auth_headers,
    )

    assert updated_details_response.status_code == 200

    updated_tray = next(
        (
            tray
            for tray in updated_details_response.json()["trays"]
            if tray["detail_id"] == first_tray["detail_id"]
        ),
        None,
    )

    assert updated_tray is not None
    assert updated_tray["status"] == new_status

    list_response = client.post(
        "/audit/list",
        json={
            "station_id": station_id,
            "audit_type_id": audit_type_id,
            "start_date": test_date,
            "end_date": test_date,
            "status": None,
            "correction_status": None,
        },
        headers=auth_headers,
    )

    assert list_response.status_code == 200

    corrected_audit = next(
        (
            audit
            for audit in list_response.json()
            if audit["inspection_id"] == inspection_id
        ),
        None,
    )

    assert corrected_audit is not None
    assert corrected_audit["correction_status"] == "CORRECTED"
    assert corrected_audit["corrected_at"] is not None
    assert corrected_audit["corrected_by_name"] is not None


def test_execute_full_day_audit(
    client: TestClient,
    auth_headers: dict[str, str],
    test_date: str,
    station_id: int,
    audit_type_id: int,
):
    """
    Verifica POST /audit/execute-full-day/1/1.

    Una fecha que ya tiene muestras debe quedar bloqueada como día completo.
    """
    endpoint = (
        f"/audit/execute-full-day/{station_id}/{audit_type_id}"
    )

    response = client.post(
        endpoint,
        json={
            "date": test_date,
        },
        headers=auth_headers,
    )

    assert response.status_code == 409, (
        f"POST {endpoint} debía devolver 409. "
        f"Respuesta: {response.text}"
    )

    response_data = response.json()
    assert response_data["code"] == "A010"
    assert isinstance(response_data["retryable_hours"], list)


def test_execute_audit_without_configured_schedule_returns_404(
    client: TestClient,
    auth_headers: dict[str, str],
    test_date: str,
    station_id: int,
    audit_type_id: int,
):
    """
    Busca dinámicamente una hora no configurada y verifica
    el error A003.
    """
    schedules_response = client.get(
        f"/catalog/schedules/{station_id}/{audit_type_id}",
        headers=auth_headers,
    )

    assert schedules_response.status_code == 200

    configured_hours = {
        schedule["scheduled_hour"]
        for schedule in schedules_response.json()
    }

    missing_hour = next(
        (
            hour
            for hour in range(24)
            if hour not in configured_hours
        ),
        None,
    )

    if missing_hour is None:
        pytest.skip(
            "La configuración contiene horarios para las 24 horas."
        )

    response = client.post(
        f"/audit/execute/{station_id}/{audit_type_id}",
        json={
            "date": test_date,
            "hour": missing_hour,
        },
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "A003"


def test_get_nonexistent_audit_details_returns_404(
    client: TestClient,
    auth_headers: dict[str, str],
):
    """
    Verifica el manejo de una inspección inexistente.
    """
    nonexistent_inspection_id = 2_147_483_647

    response = client.get(
        f"/audit/{nonexistent_inspection_id}/details",
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "A002"


def test_get_nonexistent_audit_image_returns_404(
    client: TestClient,
    auth_headers: dict[str, str],
):
    """
    Verifica GET /audit/{inspection_id}/image con un ID inexistente.
    """
    nonexistent_inspection_id = 2_147_483_647

    response = client.get(
        f"/audit/{nonexistent_inspection_id}/image",
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "A006"


def test_correct_nonexistent_audit_returns_404(
    client: TestClient,
    auth_headers: dict[str, str],
):
    """
    Verifica PUT /audit/{inspection_id}/correct con un ID inexistente.
    """
    nonexistent_inspection_id = 2_147_483_647

    response = client.put(
        f"/audit/{nonexistent_inspection_id}/correct",
        json={
            "new_second": None,
            "correction_notes": "Prueba de inspección inexistente",
            "trays": [],
        },
        headers=auth_headers,
    )

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "A002"


def test_audit_list_without_token_is_rejected(
    client: TestClient,
):
    """
    Verifica que el listado de auditorías requiera autenticación.
    """
    response = client.post(
        "/audit/list",
        json={
            "station_id": None,
            "audit_type_id": None,
            "start_date": None,
            "end_date": None,
            "status": None,
            "correction_status": None,
        },
    )

    assert response.status_code in {401, 403}
