from __future__ import annotations
import os
import random
from typing import List, Optional
from playwright.async_api import BrowserContext, Error as PWError, Page, Playwright

from ..features.search.selectors import (
    PRODUCT_CARD_SEL,
    SELLER_INFO_BLOCK_SEL,
    PRODUCT_SELLER_LINK_SEL,
    ALL_TOOLTIP_SELECTORS,
    TOOLTIP_PREFERRED_SEL,
)
from ..features.extract.patterns import RE_ABS_SELLER_URL as ABS, RE_REL_SELLER_URL as REL

async def new_context(p: Playwright, headless: bool) -> BrowserContext:
    ua_pool = [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36",
    ]
    try:
        ctx = await p.chromium.launch_persistent_context(
            user_data_dir=os.path.join(".pw-user", "wb-profile"),
            channel="chrome",
            headless=headless,
            viewport={"width": 1366, "height": 860},
            user_agent=random.choice(ua_pool),
            locale="ru-RU",
            timezone_id="Europe/Moscow",
            bypass_csp=True,
        )
    except PWError:
        browser = await p.chromium.launch(headless=headless, args=[
            "--disable-blink-features=AutomationControlled",
            "--disable-features=IsolateOrigins,site-per-process",
            "--no-sandbox",
        ])
        ctx = await browser.new_context(
            user_agent=random.choice(ua_pool),
            locale="ru-RU",
            timezone_id="Europe/Moscow",
            viewport={"width": 1366, "height": 860},
        )
    await ctx.add_init_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined});")
    return ctx

async def collect_top_nm_ids(page: Page, need: int) -> List[str]:
    await page.wait_for_selector(PRODUCT_CARD_SEL, timeout=8_000)
    cards = page.locator(PRODUCT_CARD_SEL)
    count = await cards.count()
    out: List[str] = []
    for i in range(min(count, need)):
        nm = await cards.nth(i).get_attribute("data-nm-id")
        if nm:
            out.append(nm)
    return out

async def extract_or_click_seller(page: Page) -> Optional[str]:
    try:
        await page.wait_for_selector(SELLER_INFO_BLOCK_SEL, timeout=6_000)
        await page.locator(SELLER_INFO_BLOCK_SEL).first.scroll_into_view_if_needed()
    except PWError:
        pass

    link = page.locator(PRODUCT_SELLER_LINK_SEL).first
    try:
        await link.wait_for(state="attached", timeout=6_000)
    except PWError:
        html = await page.content()
        m = ABS.search(html) or REL.search(html)
        if m:
            href = m.group(0) if m.re is ABS else m.group(1)
            if href.startswith("/"):
                href = "https://www.wildberries.ru" + href
            try:
                await page.goto(href, wait_until="domcontentloaded")
                return page.url
            except PWError:
                return None
        return None

    href = await link.get_attribute("href")
    if href:
        if href.startswith("/"):
            href = "https://www.wildberries.ru" + href
        try:
            await page.goto(href, wait_until="domcontentloaded")
            return page.url
        except PWError:
            pass

    try:
        async with page.expect_navigation(wait_until="domcontentloaded"):
            await link.click()
        return page.url
    except PWError:
        return None

async def read_tooltip(page: Page) -> str:
    try:
        await page.wait_for_selector(ALL_TOOLTIP_SELECTORS, state="visible", timeout=3_000)
        txt = await page.locator(TOOLTIP_PREFERRED_SEL).first.inner_text()
        if not txt.strip():
            txt = await page.locator(ALL_TOOLTIP_SELECTORS).first.inner_text()
        return txt.strip()
    except PWError:
        try:
            return (await page.evaluate("document.body.innerText.slice(0, 6000)")) or ""
        except PWError:
            return ""

async def click_tip_and_extract(page: Page) -> str:
    trigger = page.locator("span.seller-details__tip-info, .seller-details__tip-info").first
    try:
        await trigger.wait_for(state="visible", timeout=6_000)
    except PWError:
        return ""
    try:
        await trigger.hover(); await page.wait_for_timeout(200)
    except PWError:
        pass
    try:
        await trigger.click()
    except PWError:
        pass
    return await read_tooltip(page)

