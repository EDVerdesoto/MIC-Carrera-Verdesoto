import pytest

from pages.locators import ReviewLocators
from tests.helpers import require_settings


@pytest.mark.e2e
@pytest.mark.cp04
def test_cp04_auditoria_sin_video_mantiene_interfaz_operativa(auditor_dashboard, settings):
    require_settings(settings, "no_video_inspection_id")

    auditor_dashboard.filter_status("NO_VIDEO")
    row = auditor_dashboard.row_by_inspection_id(settings.no_video_inspection_id)
    assert row is not None
    assert row.get_attribute("data-status") == "NO_VIDEO"

    auditor_dashboard.open_review_for_inspection(settings.no_video_inspection_id)
    assert auditor_dashboard.visible(ReviewLocators.NO_VIDEO).is_displayed()
    assert auditor_dashboard.rows()
