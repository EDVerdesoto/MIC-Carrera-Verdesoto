import pytest
from selenium.webdriver.support.ui import WebDriverWait

from pages.review_page import ReviewPage
from tests.helpers import require_settings


@pytest.mark.e2e
@pytest.mark.cp07
def test_cp07_revision_manual_marca_revisado_sin_cambiar_ingredientes(auditor_dashboard, settings):
    require_settings(settings, "review_inspection_id")

    auditor_dashboard.open_review_for_inspection(settings.review_inspection_id)
    review = ReviewPage(auditor_dashboard.driver, settings.base_url, settings.wait_seconds)
    before = review.statuses()
    review.back()

    WebDriverWait(auditor_dashboard.driver, settings.wait_seconds).until(
        lambda _: auditor_dashboard.row_by_inspection_id(settings.review_inspection_id).get_attribute("data-correction-status") == "CHECKED"
    )
    row = auditor_dashboard.row_by_inspection_id(settings.review_inspection_id)
    assert row.find_element("css selector", '[data-testid="audit-row-corrected-by"]').text.strip() != "-"
    assert row.find_element("css selector", '[data-testid="audit-row-corrected-at"]').text.strip() != "-"

    auditor_dashboard.open_review_for_inspection(settings.review_inspection_id)
    after = ReviewPage(auditor_dashboard.driver, settings.base_url, settings.wait_seconds).statuses()
    assert after == before
