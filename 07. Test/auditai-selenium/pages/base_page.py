from __future__ import annotations

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait


class BasePage:
    def __init__(self, driver: WebDriver, base_url: str, wait_seconds: int) -> None:
        self.driver = driver
        self.base_url = base_url.rstrip("/")
        self.wait = WebDriverWait(driver, wait_seconds)

    def open_path(self, path: str) -> None:
        self.driver.get(f"{self.base_url}{path}")

    def visible(self, locator: tuple[str, str]) -> WebElement:
        return self.wait.until(EC.visibility_of_element_located(locator))

    def clickable(self, locator: tuple[str, str]) -> WebElement:
        return self.wait.until(EC.element_to_be_clickable(locator))

    def all_present(self, locator: tuple[str, str]) -> list[WebElement]:
        return self.wait.until(EC.presence_of_all_elements_located(locator))

    def maybe_visible(self, locator: tuple[str, str]) -> WebElement | None:
        try:
            return self.visible(locator)
        except TimeoutException:
            return None

    def click(self, locator: tuple[str, str]) -> None:
        self.clickable(locator).click()

    def fill(self, locator: tuple[str, str], value: str) -> None:
        element = self.visible(locator)
        element.clear()
        element.send_keys(value)

    def select_by_visible_text(self, locator: tuple[str, str], text: str) -> None:
        Select(self.visible(locator)).select_by_visible_text(text)

    def select_by_value(self, locator: tuple[str, str], value: str) -> None:
        Select(self.visible(locator)).select_by_value(value)

    def wait_for_url_contains(self, fragment: str) -> None:
        self.wait.until(EC.url_contains(fragment))

    def text(self, locator: tuple[str, str]) -> str:
        return self.visible(locator).text

    def execute_script(self, script: str, *args):
        return self.driver.execute_script(script, *args)
