from pages.base_page import BasePage
from pages.locators import LoginLocators


class LoginPage(BasePage):
    def open(self) -> None:
        self.open_path("/login")
        self.wait_until_loaded()

    def wait_until_loaded(self) -> None:
        self.visible(LoginLocators.EMAIL)
        self.visible(LoginLocators.PASSWORD)

    def login(self, email: str, password: str) -> None:
        self.wait_until_loaded()
        self.fill(LoginLocators.EMAIL, email)
        self.fill(LoginLocators.PASSWORD, password)
        self.click(LoginLocators.SUBMIT)

    def error_text(self) -> str:
        return self.text(LoginLocators.ERROR)
