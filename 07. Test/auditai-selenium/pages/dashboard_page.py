from __future__ import annotations

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import Select
from selenium.webdriver.support.ui import WebDriverWait

from pages.base_page import BasePage
from pages.locators import CommonLocators, DashboardLocators, ExportLocators, ReviewLocators


class DashboardPage(BasePage):
    def open(self) -> None:
        self.open_path("/")
        self.wait_until_loaded()

    def wait_until_loaded(self) -> None:
        self.visible(CommonLocators.NAV_DASHBOARD)
        self.visible(DashboardLocators.TABLE)
        self.set_items_per_page("100")

    def filter_station(self, station_name: str) -> None:
        WebDriverWait(self.driver, self.wait._timeout).until(
            lambda _: any(option.text.strip() == station_name for option in Select(self.visible(DashboardLocators.FILTER_STATION)).options)
        )
        self.select_by_visible_text(DashboardLocators.FILTER_STATION, station_name)
        WebDriverWait(self.driver, self.wait._timeout).until(
            lambda _: self._all_rows_match("data-station-name", station_name)
        )

    def filter_status(self, status: str) -> None:
        self.select_by_value(DashboardLocators.FILTER_STATUS, status)
        WebDriverWait(self.driver, self.wait._timeout).until(
            lambda _: self._all_rows_match("data-status", status)
        )

    def filter_date_range(self, start: str, end: str) -> None:
        element = self.visible(DashboardLocators.FILTER_DATE_RANGE)
        self.execute_script(
            "arguments[0]._flatpickr.setDate([arguments[1], arguments[2]], true)",
            element,
            start,
            end,
        )
        WebDriverWait(self.driver, self.wait._timeout).until(
            lambda _: self._all_rows_in_date_range(start, end)
        )

    def filter_correction_status(self, status: str) -> None:
        self.select_by_value(DashboardLocators.FILTER_CORRECTION_STATUS, status)
        WebDriverWait(self.driver, self.wait._timeout).until(
            lambda _: self._all_rows_match("data-correction-status", status)
        )

    def set_items_per_page(self, value: str) -> None:
        self.select_by_value(DashboardLocators.ITEMS_PER_PAGE, value)

    def rows(self) -> list[WebElement]:
        return self.driver.find_elements(*DashboardLocators.ROWS)

    def require_rows(self) -> list[WebElement]:
        return self.all_present(DashboardLocators.ROWS)

    def row_by_inspection_id(self, inspection_id: str) -> WebElement | None:
        try:
            for row in self.rows():
                if row.get_attribute("data-inspection-id") == str(inspection_id):
                    return row
        except StaleElementReferenceException:
            return None
        return None

    def open_review_for_inspection(self, inspection_id: str) -> None:
        self.set_items_per_page("100")
        row = WebDriverWait(self.driver, self.wait._timeout).until(
            lambda _: self.row_by_inspection_id(inspection_id)
        )
        if row is None:
            raise AssertionError(f"No se encontro la inspeccion {inspection_id} en la tabla visible")
        row.find_element(*DashboardLocators.REVIEW_BUTTONS).click()
        self.visible(ReviewLocators.MODAL)

    def open_export_modal(self) -> None:
        self.click(DashboardLocators.EXPORT_BUTTON)
        self.visible(ExportLocators.MODAL)

    def open_manual_audit_modal(self) -> None:
        self.click(DashboardLocators.OPEN_MANUAL_AUDIT)

    def correction_filter_exists(self) -> bool:
        return bool(self.driver.find_elements(*DashboardLocators.FILTER_CORRECTION_STATUS))

    def export_download_button_exists(self) -> bool:
        return bool(self.driver.find_elements(*ExportLocators.DOWNLOAD_BUTTON))

    def total_results(self) -> int:
        summary = self.text(DashboardLocators.PAGINATION_SUMMARY)
        return int(summary.rsplit(" ", 2)[-2])

    def wait_for_total_at_least(self, expected: int, timeout: int) -> None:
        WebDriverWait(self.driver, timeout).until(lambda _: self.total_results() >= expected)

    def _all_rows_match(self, attribute: str, expected: str) -> bool:
        try:
            rows = self.rows()
            return bool(rows) and all(row.get_attribute(attribute) == expected for row in rows)
        except StaleElementReferenceException:
            return False

    def _all_rows_in_date_range(self, start: str, end: str) -> bool:
        try:
            rows = self.rows()
            return bool(rows) and all(start <= row.get_attribute("data-inspection-date") <= end for row in rows)
        except StaleElementReferenceException:
            return False
