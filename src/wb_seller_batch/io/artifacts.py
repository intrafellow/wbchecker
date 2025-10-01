from __future__ import annotations
import os
from playwright.async_api import Page


def ensure_dir(path: str) -> None:
    if path and not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)


async def save_artifacts(page: Page, base: str, artifacts_dir: str) -> None:
    if not artifacts_dir:
        return
    html_dir = os.path.join(artifacts_dir, "html"); ensure_dir(html_dir)
    img_dir = os.path.join(artifacts_dir, "img"); ensure_dir(img_dir)
    try:
        with open(os.path.join(html_dir, f"{base}.html"), "w", encoding="utf-8") as f:
            f.write(await page.content())
    except Exception:
        pass
    try:
        await page.screenshot(path=os.path.join(img_dir, f"{base}.png"), full_page=True)
    except Exception:
        pass
