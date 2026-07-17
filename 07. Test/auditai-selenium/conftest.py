from __future__ import annotations

import base64
import sys
import urllib.request
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.webdriver.edge.options import Options as EdgeOptions
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.remote.webdriver import WebDriver

from config.settings import Settings, settings as suite_settings
from pages.dashboard_page import DashboardPage
from pages.login_page import LoginPage
from utils.evidence import screenshot


def _url_responds(url: str, timeout: int = 3) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status < 500
    except Exception:
        return False


def _chrome(settings: Settings) -> WebDriver:
    options = ChromeOptions()
    options.add_argument("--window-size=1366,900")
    if settings.headless:
        options.add_argument("--headless=new")
    prefs = {
        "download.default_directory": str(settings.downloads_dir),
        "download.prompt_for_download": False,
        "download.directory_upgrade": True,
        "safebrowsing.enabled": True,
    }
    options.add_experimental_option("prefs", prefs)
    return webdriver.Chrome(options=options)


def _edge(settings: Settings) -> WebDriver:
    options = EdgeOptions()
    options.add_argument("--window-size=1366,900")
    if settings.headless:
        options.add_argument("--headless=new")
    return webdriver.Edge(options=options)


def _firefox(settings: Settings) -> WebDriver:
    options = FirefoxOptions()
    if settings.headless:
        options.add_argument("--headless")
    driver = webdriver.Firefox(options=options)
    driver.set_window_size(1366, 900)
    return driver


def _build_driver(settings: Settings) -> WebDriver:
    builders = {
        "chrome": _chrome,
        "edge": _edge,
        "firefox": _firefox,
    }
    if settings.browser not in builders:
        raise ValueError(f"Navegador no soportado: {settings.browser}")
    return builders[settings.browser](settings)


def pytest_configure(config):
    suite_settings.reports_dir.mkdir(parents=True, exist_ok=True)
    suite_settings.screenshots_dir.mkdir(parents=True, exist_ok=True)
    suite_settings.downloads_dir.mkdir(parents=True, exist_ok=True)
    metadata = getattr(config, "_metadata", None)
    if metadata is not None:
        metadata["AuditAI Base URL"] = suite_settings.base_url
        metadata["Browser"] = suite_settings.browser
        metadata["Headless"] = str(suite_settings.headless)
        metadata["Python"] = sys.version.split()[0]


@pytest.fixture(scope="session")
def settings() -> Settings:
    return suite_settings


@pytest.fixture
def driver(request: pytest.FixtureRequest, settings: Settings) -> WebDriver:
    if not _url_responds(settings.base_url):
        pytest.skip(
            "Frontend no disponible. Levanta Vite con: "
            'cd "04. Client\\AuditAIClient"; npm.cmd run dev'
        )

    web_driver = _build_driver(settings)
    web_driver.implicitly_wait(0)

    try:
        yield web_driver
    finally:
        failed = getattr(request.node, "rep_call", None)
        if failed and failed.failed:
            screenshot(web_driver, settings.screenshots_dir, request.node.name)
        web_driver.quit()


@pytest.fixture
def auditor_dashboard(driver: WebDriver, settings: Settings) -> DashboardPage:
    missing = settings.missing("auditor_email", "auditor_password")
    if missing:
        pytest.skip(f"Faltan credenciales auditor en .env: {', '.join(missing)}")
    login = LoginPage(driver, settings.base_url, settings.wait_seconds)
    login.open()
    login.login(settings.auditor_email, settings.auditor_password)
    dashboard = DashboardPage(driver, settings.base_url, settings.wait_seconds)
    dashboard.wait_until_loaded()
    return dashboard


@pytest.fixture
def admin_dashboard(driver: WebDriver, settings: Settings) -> DashboardPage:
    missing = settings.missing("admin_email", "admin_password")
    if missing:
        pytest.skip(f"Faltan credenciales admin en .env: {', '.join(missing)}")
    login = LoginPage(driver, settings.base_url, settings.wait_seconds)
    login.open()
    login.login(settings.admin_email, settings.admin_password)
    dashboard = DashboardPage(driver, settings.base_url, settings.wait_seconds)
    dashboard.wait_until_loaded()
    return dashboard


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    setattr(item, f"rep_{report.when}", report)

    if report.when != "call" or not report.failed:
        return

    driver = item.funcargs.get("driver")
    settings = item.funcargs.get("settings", suite_settings)
    if not driver:
        return

    path = screenshot(driver, settings.screenshots_dir, item.name)
    extra = getattr(report, "extras", [])
    try:
        from pytest_html import extras

        image_data = base64.b64encode(Path(path).read_bytes()).decode("ascii")
        extra.append(extras.image(image_data, mime_type="image/png", extension="png"))
        extra.append(extras.text(driver.current_url, name="URL actual"))
    except Exception:
        extra.append(str(path))
    report.extras = extra
