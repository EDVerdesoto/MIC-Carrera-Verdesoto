from __future__ import annotations

from datetime import datetime
from pathlib import Path

from selenium.webdriver.remote.webdriver import WebDriver


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def screenshot(driver: WebDriver, directory: Path, name: str) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{name}_{timestamp()}.png"
    driver.save_screenshot(str(path))
    return path
