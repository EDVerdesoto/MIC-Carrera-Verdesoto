import pytest

from tests.helpers import cell_text, require_settings


@pytest.mark.e2e
@pytest.mark.cp02
def test_cp02_muestra_seis_reportes_del_dia_preparado(auditor_dashboard, settings):
    require_settings(settings, "test_date", "test_location")

    auditor_dashboard.filter_station(settings.test_location)
    auditor_dashboard.filter_date_range(settings.test_date, settings.test_date)
    rows = auditor_dashboard.require_rows()

    assert len(rows) == settings.expected_daily_reports
    for row in rows:
        assert row.get_attribute("data-inspection-date") == settings.test_date
        assert row.get_attribute("data-station-name") == settings.test_location
        assert cell_text(row, "audit-row-date-time")
        assert cell_text(row, "audit-row-status")
        assert cell_text(row, "audit-row-defects")
