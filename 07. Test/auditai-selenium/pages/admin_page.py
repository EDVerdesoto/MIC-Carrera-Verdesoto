from pages.base_page import BasePage
from pages.locators import AdminLocators, CommonLocators


class AdminPage(BasePage):
    def open_users(self) -> None:
        self.click(CommonLocators.NAV_USERS)
        self.visible(AdminLocators.USERS_TABLE)

    def open_audits(self) -> None:
        self.click(CommonLocators.NAV_AUDITS)
        self.visible(AdminLocators.AUDITS_TABLE)
