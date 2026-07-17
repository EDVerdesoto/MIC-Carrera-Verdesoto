from selenium.webdriver.remote.webelement import WebElement

from pages.base_page import BasePage
from pages.locators import ReviewLocators


class ReviewPage(BasePage):
    def ingredients(self) -> list[WebElement]:
        return self.all_present(ReviewLocators.INGREDIENTS)

    def ingredient_by_name(self, name: str) -> WebElement | None:
        expected = name.strip().lower()
        return self.wait.until(lambda _: self._find_ingredient(expected))

    def statuses(self) -> dict[str, str]:
        return {
            ingredient.get_attribute("data-category-name"): ingredient.get_attribute("data-status")
            for ingredient in self.ingredients()
        }

    def _find_ingredient(self, expected: str) -> WebElement | bool:
        for ingredient in self.driver.find_elements(*ReviewLocators.INGREDIENTS):
            category = ingredient.get_attribute("data-category-name") or ""
            if category.strip().lower() == expected:
                return ingredient
        return False

    def video_current_time(self) -> float:
        video = self.visible(ReviewLocators.VIDEO)
        return float(self.execute_script("return arguments[0].currentTime", video))

    def set_video_time(self, seconds: float) -> None:
        video = self.visible(ReviewLocators.VIDEO)
        self.execute_script("arguments[0].currentTime = arguments[1]", video, seconds)

    def pause_video(self) -> None:
        video = self.visible(ReviewLocators.VIDEO)
        self.execute_script("arguments[0].pause()", video)

    def play_video(self) -> None:
        video = self.visible(ReviewLocators.VIDEO)
        self.execute_script("arguments[0].play()", video)

    def fill_comment(self, comment: str) -> None:
        self.fill(ReviewLocators.COMMENT, comment)

    def save(self) -> None:
        self.click(ReviewLocators.SAVE)

    def back(self) -> None:
        self.click(ReviewLocators.BACK)
