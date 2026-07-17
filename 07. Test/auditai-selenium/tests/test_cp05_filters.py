import pytest

from tests.helpers import require_settings


@pytest.mark.e2e
@pytest.mark.cp05
def test_cp05_filtros_combinados_y_limpieza(auditor_dashboard, settings):
    require_settings(settings, "test_week_start", "test_week_end", "test_location")

    auditor_dashboard.filter_station(settings.test_location)
    auditor_dashboard.filter_status("INCIDENT")
    auditor_dashboard.filter_correction_status("CHECKED")
    auditor_dashboard.filter_date_range(settings.test_week_start, settings.test_week_end)

    rows = auditor_dashboard.require_rows()
    for row in rows:
        assert row.get_attribute("data-station-name") == settings.test_location
        assert row.get_attribute("data-status") == "INCIDENT"
        assert row.get_attribute("data-correction-status") == "CHECKED"
