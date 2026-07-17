from pages.base_page import BasePage
from pages.locators import ManualAuditLocators


class ManualAuditPage(BasePage):
    def select_station(self, station_name: str) -> None:
        self.select_by_visible_text(ManualAuditLocators.STATION, station_name)

    def select_audit_type(self, audit_type_name: str) -> None:
        self.select_by_visible_text(ManualAuditLocators.AUDIT_TYPE, audit_type_name)

    def set_date(self, date_value: str) -> None:
        element = self.visible(ManualAuditLocators.DATE)
        self.execute_script(
            "arguments[0].value = arguments[1]; arguments[0].dispatchEvent(new Event('input', { bubbles: true })); arguments[0].dispatchEvent(new Event('change', { bubbles: true }));",
            element,
            date_value,
        )

    def select_hour(self, hour: str) -> None:
        self.select_by_value(ManualAuditLocators.HOUR, hour)

    def run(self) -> None:
        self.click(ManualAuditLocators.RUN)
