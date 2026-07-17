import pytest
from selenium.webdriver.support.ui import WebDriverWait

from pages.admin_page import AdminPage
from pages.dashboard_page import DashboardPage
from pages.login_page import LoginPage
from pages.locators import CommonLocators


@pytest.mark.e2e
@pytest.mark.cp01
def test_cp01_auditor_accede_dashboard_y_no_ve_admin(driver, settings):
    if settings.missing("auditor_email", "auditor_password"):
        pytest.skip("Faltan credenciales auditor en .env")

    login = LoginPage(driver, settings.base_url, settings.wait_seconds)
    login.open()
    login.login(settings.auditor_email, settings.auditor_password)

    dashboard = DashboardPage(driver, settings.base_url, settings.wait_seconds)
    dashboard.wait_until_loaded()
    assert driver.find_elements(*CommonLocators.NAV_DASHBOARD)
    assert not driver.find_elements(*CommonLocators.NAV_USERS)
    assert not driver.find_elements(*CommonLocators.NAV_AUDITS)

    driver.get(f"{settings.base_url}/admin/users")
    WebDriverWait(driver, settings.wait_seconds).until(lambda d: d.current_url.rstrip("/") == settings.base_url)
    assert not driver.find_elements(*CommonLocators.NAV_USERS)


@pytest.mark.e2e
@pytest.mark.cp01
def test_cp01_admin_accede_dashboard_y_configuracion(driver, settings):
    if settings.missing("admin_email", "admin_password"):
        pytest.skip("Faltan credenciales admin en .env")

    login = LoginPage(driver, settings.base_url, settings.wait_seconds)
    login.open()
    login.login(settings.admin_email, settings.admin_password)

    DashboardPage(driver, settings.base_url, settings.wait_seconds).wait_until_loaded()
    admin = AdminPage(driver, settings.base_url, settings.wait_seconds)
    admin.open_users()
    assert "/admin/users" in driver.current_url
