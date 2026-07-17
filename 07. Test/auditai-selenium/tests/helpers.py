from __future__ import annotations

import pytest
from selenium.webdriver.remote.webelement import WebElement


def require_settings(settings, *names: str) -> None:
    missing = settings.missing(*names)
    if missing:
        pytest.skip(f"Faltan datos deterministas en .env: {', '.join(missing)}")


def row_text(row: WebElement) -> str:
    return " ".join(row.text.split())


def cell_text(row: WebElement, testid: str) -> str:
    return row.find_element("css selector", f'[data-testid="{testid}"]').text.strip()
