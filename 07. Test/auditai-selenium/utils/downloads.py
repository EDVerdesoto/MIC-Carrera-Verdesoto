from __future__ import annotations

import time
from pathlib import Path


def clean_downloads(downloads_dir: Path) -> None:
    downloads_dir.mkdir(parents=True, exist_ok=True)
    for path in downloads_dir.iterdir():
        if path.is_file():
            path.unlink()


def wait_for_xlsx(downloads_dir: Path, timeout_seconds: int) -> Path:
    deadline = time.time() + timeout_seconds
    while time.time() < deadline:
        candidates = sorted(downloads_dir.glob("*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True)
        if candidates and not list(downloads_dir.glob("*.crdownload")):
            return candidates[0]
        time.sleep(0.25)
    raise TimeoutError(f"No se descargo ningun .xlsx en {downloads_dir}")
