from __future__ import annotations
import asyncio
import logging
import re
from typing import Optional
from playwright.async_api import Error as PWError

DETAILS_BUTTON_SEL = "button.btnDetail--im7UR"
CHAR_SECTION_CANDIDATES = [
    "section[data-qa*='characteristics']",
    "section[id*='characteristics']",
    "section:has(h2:has-text('Характеристики'))",
    "section:has(h3:has-text('Характеристики'))",
    "section:has(table)",
    "div:has(> table)",
    "#params",
    ".product-params",
]
RE_COUNTRY_LABEL = re.compile(
    r"(Страна\s*производства|Страна[-\s]*изготовителя|Страна\s*происхождения|Country\s*of\s*origin)",
    re.I,
)

async def click_open_details(page) -> None:
    btn = page.locator(DETAILS_BUTTON_SEL).first
    try:
        await btn.scroll_into_view_if_needed()
        await btn.click(timeout=3_000)
        await page.wait_for_timeout(200)
        logging.info("DETAILS_CLICK | selector")
        return
    except PWError:
        pass
    for pat in [r"Характеристики.*описани", r"Характеристики", r"Описание", r"Подробнее"]:
        try:
            b2 = page.get_by_role("button", name=re.compile(pat, re.I)).first
            await b2.scroll_into_view_if_needed()
            await b2.click(timeout=3_000)
            await page.wait_for_timeout(200)
            logging.info("DETAILS_CLICK | by_text=%s", pat)
            return
        except PWError:
            continue
    logging.info("DETAILS_CLICK | not found")

async def find_characteristics_section(page) -> Optional[any]:
    for sel in CHAR_SECTION_CANDIDATES:
        loc = page.locator(sel).first
        try:
            await loc.wait_for(state="attached", timeout=1200)
            has_rows = await loc.locator("tr, li, dt, dd").count()
            if has_rows:
                logging.info("DETAILS_PANEL | found sel=%s rows=%d", sel, has_rows)
                return loc
        except PWError:
            continue
    logging.info("DETAILS_PANEL | not found")
    return None

async def scroll_container(section_loc, max_steps: int = 12, step_px: int = 1200) -> None:
    try:
        last = -1
        steps = 0
        for _ in range(max_steps):
            cur = await section_loc.evaluate("(e) => e.scrollHeight")
            if cur == last:
                break
            last = cur
            await section_loc.evaluate(f"(e) => e.scrollBy(0, {step_px})")
            steps += 1
            await asyncio.sleep(0.25)
        await section_loc.evaluate("(e) => e.scrollTo(0, e.scrollHeight)")
        logging.info("PANEL_SCROLL | steps=%d lastHeight=%s", steps, last)
    except PWError:
        pass

async def expand_more_in_section(section_loc) -> None:
    texts = ["Показать ещё", "Показать еще", "Развернуть", "Показать полностью", "Ещё", "Еще"]
    clicked = 0
    for t in texts:
        try:
            loc = section_loc.locator(f"button:has-text('{t}')")
            n = await loc.count()
            for i in range(n):
                try:
                    await loc.nth(i).click(timeout=800)
                    clicked += 1
                    await asyncio.sleep(0.15)
                except PWError:
                    continue
        except PWError:
            continue
    if clicked:
        logging.info("DETAILS_EXPAND | clicked=%d", clicked)

async def ensure_expanded_characteristics(page):
    await click_open_details(page)
    section = await find_characteristics_section(page)
    if section is None:
        return None
    await scroll_container(section)
    await expand_more_in_section(section)
    return section

async def extract_country_from_section(section) -> str:
    try:
        row = section.locator("tr:has(th:has-text('Страна производства'))").first
        await row.wait_for(state="attached", timeout=800)
        val = (await row.locator("td").first.inner_text()).strip()
        logging.info("COUNTRY_ROW | method=tr-th-td | value=%s", val)
        return val
    except PWError:
        pass
    try:
        rows = section.locator("tr")
        n = await rows.count()
        for i in range(n):
            r = rows.nth(i)
            try:
                txt = (await r.inner_text()).strip()
            except PWError:
                continue
            norm = re.sub(r"\s+", " ", txt)
            if RE_COUNTRY_LABEL.search(norm):
                tds = await r.locator("td").all_text_contents()
                if tds:
                    val = tds[-1].strip()
                    logging.info("COUNTRY_ROW | method=tr-any | row=%d | value=%s", i, val)
                    return val
    except PWError:
        pass
    try:
        dts = section.locator("dt")
        m = await dts.count()
        for i in range(m):
            dt = dts.nth(i)
            try:
                key = (await dt.inner_text()).strip()
            except PWError:
                continue
            if RE_COUNTRY_LABEL.search(key):
                dd = section.locator("dd").nth(i)
                try:
                    val = (await dd.inner_text()).strip()
                    logging.info("COUNTRY_ROW | method=dl-dt-dd | value=%s", val)
                    return val
                except PWError:
                    break
    except PWError:
        pass
    try:
        rows = section.locator("li, .product-params__row")
        n = await rows.count()
        for i in range(n):
            r = rows.nth(i)
            try:
                txt = (await r.inner_text()).strip()
            except PWError:
                continue
            norm = re.sub(r"\s+", " ", txt)
            if RE_COUNTRY_LABEL.search(norm):
                import re as _re
                parts = _re.split(r"[:\\-–]\\s*|\\t|\\s{2,}", norm, maxsplit=1)
                val = parts[1].strip() if len(parts) == 2 else RE_COUNTRY_LABEL.sub("", norm).strip(" :—-")
                logging.info("COUNTRY_ROW | method=list | row=%d | value=%s", i, val)
                return val
    except PWError:
        pass
    try:
        text = await section.inner_text()
        m = re.search(r"(Страна\\s*производства|Страна[-\\s]*изготовителя|Страна\\s*происхождения|Country\\s*of\\s*origin)\\s*[:\\-–]\\s*([^\\n\\r]+)", text, re.I)
        if m:
            val = m.group(2).strip()
            logging.info("COUNTRY_FOUND | fallback-section | value=%s", val)
            return val
    except PWError:
        pass
    logging.info("COUNTRY_NOT_FOUND | in-panel")
    return ""
