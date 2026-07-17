import pytest
from selenium.webdriver.support.ui import WebDriverWait

from pages.review_page import ReviewPage
from tests.helpers import require_settings


@pytest.mark.e2e
@pytest.mark.cp06
def test_cp06_video_inicia_en_segundo_esperado_y_permite_control(auditor_dashboard, settings):
    require_settings(settings, "video_inspection_id", "video_expected_second")

    expected_second = float(settings.video_expected_second)
    auditor_dashboard.open_review_for_inspection(settings.video_inspection_id)
    review = ReviewPage(auditor_dashboard.driver, settings.base_url, settings.wait_seconds)

    WebDriverWait(auditor_dashboard.driver, settings.wait_seconds).until(
        lambda _: abs(review.video_current_time() - expected_second) <= settings.video_tolerance_seconds
    )
    review.pause_video()
    review.set_video_time(expected_second + 5)
    assert review.video_current_time() >= expected_second + 4
    review.set_video_time(max(expected_second - 2, 0))
    assert review.video_current_time() <= expected_second + settings.video_tolerance_seconds
