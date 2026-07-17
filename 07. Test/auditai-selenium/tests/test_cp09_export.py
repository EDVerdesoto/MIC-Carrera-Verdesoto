import pytest
from openpyxl import load_workbook
from selenium.webdriver.support.ui import WebDriverWait

from pages.locators import ExportLocators
from tests.helpers import require_settings
from utils.downloads import clean_downloads, wait_for_xlsx


def _header_key(value):
    return str(value or "").replace("Ã³", "o").replace("ó", "o").strip().lower()


@pytest.mark.e2e
@pytest.mark.cp09
def test_cp09_exporta_excel_y_valida_columnas(auditor_dashboard, settings):
    require_settings(settings, "test_week_start", "test_week_end")
    clean_downloads(settings.downloads_dir)

    auditor_dashboard.filter_status("INCIDENT")
    auditor_dashboard.filter_date_range(settings.test_week_start, settings.test_week_end)
    auditor_dashboard.open_export_modal()

    preview_rows = WebDriverWait(auditor_dashboard.driver, settings.wait_seconds).until(
        lambda driver: driver.find_elements(*ExportLocators.PREVIEW_ROWS)
    )
    assert len(preview_rows) >= settings.export_expected_min_rows

    if not auditor_dashboard.export_download_button_exists():
        pytest.fail("El modal de exportacion no expone un boton de descarga; renderiza botones de revision.")

    auditor_dashboard.click(ExportLocators.DOWNLOAD_BUTTON)
    xlsx_path = wait_for_xlsx(settings.downloads_dir, settings.wait_seconds)
    workbook = load_workbook(xlsx_path)
    sheet = workbook.active
    headers = {_header_key(cell.value) for cell in sheet[1]}
    expected = {
        "estado de incidente",
        "tipo de incidente",
        "captura del incidente",
        "observacion",
        "analista",
    }
    assert expected.issubset(headers)
    assert sheet.max_row > 1
