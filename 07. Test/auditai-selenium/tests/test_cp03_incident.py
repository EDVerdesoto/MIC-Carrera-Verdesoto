import pytest

from pages.review_page import ReviewPage
from tests.helpers import require_settings


@pytest.mark.e2e
@pytest.mark.cp03
def test_cp03_incidente_muestra_fail_y_pass_en_detalle(auditor_dashboard, settings):
    require_settings(settings, "incident_inspection_id", "incident_fail_ingredient")

    auditor_dashboard.filter_status("INCIDENT")
    row = auditor_dashboard.row_by_inspection_id(settings.incident_inspection_id)
    assert row is not None
    assert row.get_attribute("data-status") == "INCIDENT"

    auditor_dashboard.open_review_for_inspection(settings.incident_inspection_id)
    review = ReviewPage(auditor_dashboard.driver, settings.base_url, settings.wait_seconds)
    statuses = review.statuses()

    assert statuses.get(settings.incident_fail_ingredient) == "FAIL"
    assert "PASS" in statuses.values()
