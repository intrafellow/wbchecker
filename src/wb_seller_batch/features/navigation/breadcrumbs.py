from __future__ import annotations
import logging
from typing import List
from playwright.async_api import Page, Error as PWError

BREADCRUMB_ITEMS_SEL = "li[class^='breadcrumbsItem'] span[itemprop='name']"

async def extract_breadcrumbs(page: Page) -> str:
    try:
        await page.wait_for_selector(BREADCRUMB_ITEMS_SEL, timeout=6_000)
        items = page.locator(BREADCRUMB_ITEMS_SEL)
        n = await items.count()
        names: List[str] = []
        for i in range(n):
            txt = (await items.nth(i).inner_text()).strip()
            if not txt or txt.lower().startswith("главная"):
                continue
            names.append(txt)
        flow = "/".join(names)
        logging.info("BREADCRUMBS | %s", flow)
        return flow
    except PWError:
        try:
            title = await page.title()
            logging.info("BREADCRUMBS_FALLBACK | %s", title.strip())
            return title.strip()
        except PWError:
            logging.info("BREADCRUMBS_NOT_FOUND")
            return ""
