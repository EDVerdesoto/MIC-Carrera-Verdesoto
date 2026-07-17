import pytest
from selenium.webdriver.support.ui import WebDriverWait

from pages.review_page import ReviewPage
from tests.helpers import require_settings


@pytest.mark.e2e
@pytest.mark.cp08
def test_cp08_correccion_manual_persiste_cambio(auditor_dashboard, settings):
    require_settings(settings, "correction_inspection_id", "incident_fail_ingredient")

    auditor_dashboard.open_review_for_inspection(settings.correction_inspection_id)
    review = ReviewPage(auditor_dashboard.driver, settings.base_url, settings.wait_seconds)
    ingredient = review.ingredient_by_name(settings.incident_fail_ingredient)
    assert ingredient is not None
    if ingredient.get_attribute("data-status") == "FAIL":
        ingredient.click()
    review.set_video_time(12)
    review.fill_comment("Falso positivo")
    review.save()

    WebDriverWait(auditor_dashboard.driver, settings.wait_seconds).until(
        lambda _: auditor_dashboard.row_by_inspection_id(settings.correction_inspection_id).get_attribute("data-correction-status") == "CORRECTED"
    )
    row = auditor_dashboard.row_by_inspection_id(settings.correction_inspection_id)
    assert row.find_element("css selector", '[data-testid="audit-row-corrected-by"]').text.strip() != "-"
    assert row.find_element("css selector", '[data-testid="audit-row-corrected-at"]').text.strip() != "-"

    auditor_dashboard.open_review_for_inspection(settings.correction_inspection_id)
    persisted = ReviewPage(auditor_dashboard.driver, settings.base_url, settings.wait_seconds).ingredient_by_name(settings.incident_fail_ingredient)
    assert persisted.get_attribute("data-status") == "PASS"
