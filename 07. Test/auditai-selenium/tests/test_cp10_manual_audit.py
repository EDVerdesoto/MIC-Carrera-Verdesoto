import pytest
from selenium.webdriver.support.ui import WebDriverWait

from pages.manual_audit_page import ManualAuditPage
from tests.helpers import require_settings


@pytest.mark.e2e
@pytest.mark.cp10
def test_cp10_ejecucion_manual_genera_un_reporte(auditor_dashboard, settings):
    require_settings(settings, "test_location", "test_audit_type", "test_manual_date", "test_manual_hour")

    auditor_dashboard.filter_station(settings.test_location)
    auditor_dashboard.filter_date_range(settings.test_manual_date, settings.test_manual_date)
    initial_count = auditor_dashboard.total_results()
    auditor_dashboard.open_manual_audit_modal()
    manual = ManualAuditPage(auditor_dashboard.driver, settings.base_url, settings.wait_seconds)
    manual.select_station(settings.test_location)
    manual.select_audit_type(settings.test_audit_type)
    manual.set_date(settings.test_manual_date)
    manual.select_hour(settings.test_manual_hour)
    manual.run()

    auditor_dashboard.wait_for_total_at_least(initial_count + 1, settings.manual_audit_timeout_seconds)
    assert auditor_dashboard.total_results() >= initial_count + 1
