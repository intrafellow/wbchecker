from __future__ import annotations
import argparse
import logging
from typing import List, Optional, Tuple
from urllib.parse import quote_plus

from tqdm import tqdm
from playwright.async_api import BrowserContext, Page, Error as PWError, async_playwright

from ..core.models import CardRow, BrandSummary
from ..infra.logging import setup_logging
from ..features.search.urls import SEARCH_URL, DETAIL_URL
from ..features.extract.classify import classify_text
from ..features.extract.parsers import extract_legal_name
from ..features.extract.patterns import RE_BROWSER_CHECK
from ..features.search.selectors import PRODUCT_CARD_SEL
from ..infra.browser import new_context, collect_top_nm_ids, extract_or_click_seller, click_tip_and_extract
from ..io.excel import load_brands_from_excel
from ..io.outputs import write_outputs_json_csv, write_excel
from ..io.artifacts import save_artifacts

def brand_slug(s: str) -> str:
    import re
    s2 = re.sub(r"\s+", "_", s.strip())
    s2 = re.sub(r"[^\w\-]+", "", s2, flags=re.UNICODE)
    return s2.lower() or "brand"

async def wait_browser_check(page: Page) -> None:
    try:
        html = await page.content()
        if RE_BROWSER_CHECK.search(html):
            await page.wait_for_timeout(3500)
    except PWError:
        pass

async def classify_nm(ctx: BrowserContext, nm: str, brand: str, artifacts_dir: str, dump_mode: str) -> CardRow:
    product_url = DETAIL_URL.format(nm=nm)
    page: Page = await ctx.new_page()
    verdict = "UNKNOWN"; seller_url: Optional[str] = None; excerpt = ""; legal_name = ""
    try:
        await page.goto(product_url, wait_until="domcontentloaded")
        await wait_browser_check(page)
        seller_url = await extract_or_click_seller(page)
        logging.info("[%s] nm=%s seller_url=%s", brand, nm, seller_url)
        if not seller_url:
            if dump_mode in ("always", "unknown"):
                await save_artifacts(page, f"{brand_slug(brand)}_{nm}_product_no_seller", artifacts_dir)
            return CardRow(brand, nm, product_url, None, verdict, excerpt, legal_name)
        txt = await click_tip_and_extract(page)
        verdict = classify_text(txt)
        excerpt = (txt[:300] + ("…" if len(txt) > 300 else "")) if txt else ""
        legal_name = extract_legal_name(txt)
        if dump_mode == "always" or (dump_mode == "unknown" and verdict == "UNKNOWN"):
            await save_artifacts(page, f"{brand_slug(brand)}_{nm}_seller", artifacts_dir)
    except PWError as e:
        logging.warning("[%s] nm=%s error: %s", brand, nm, e)
        if dump_mode in ("always", "unknown"):
            await save_artifacts(page, f"{brand_slug(brand)}_{nm}_error", artifacts_dir)
    finally:
        await page.close()
    return CardRow(brand, nm, product_url, seller_url, verdict, excerpt, legal_name)

def compute_summary(rows: List[CardRow]) -> BrandSummary:
    brand = rows[0].brand if rows else ""
    total = len(rows)
    green = sum(1 for r in rows if r.verdict == "GREEN")
    avoid = sum(1 for r in rows if r.verdict == "AVOID")
    unknown = total - green - avoid
    bracket = "avoid" if (total > 0 and avoid / total > 0.5) else "green"
    win = avoid if bracket == "avoid" else green
    conf = int(round(100 * (win / total), 0)) if total else 0
    return BrandSummary(brand=brand, samples=total, green=green, avoid=avoid, unknown=unknown, final=bracket, confidence=conf)

async def process_brand(ctx: BrowserContext, brand: str, samples: int, artifacts_root: Optional[str], dump_mode: str) -> Tuple[List[CardRow], BrandSummary]:
    logging.info("Start brand: %s", brand)
    page = await ctx.new_page()
    rows: List[CardRow] = []
    try:
        await page.goto(SEARCH_URL.format(q=quote_plus(brand)), wait_until="domcontentloaded")
        nm_ids = await collect_top_nm_ids(page, need=max(3, samples))
    finally:
        await page.close()
    nm_ids = nm_ids[:samples]
    art_dir = f"{artifacts_root}/{brand_slug(brand)}" if artifacts_root else ""
    for nm in tqdm(nm_ids, desc=f"{brand}: cards", leave=False):
        row = await classify_nm(ctx, nm, brand, art_dir, dump_mode)
        rows.append(row)
    summary = compute_summary(rows)
    logging.info("Done brand: %s | green=%d avoid=%d unknown=%d final=%s conf=%d%%",
                 brand, summary.green, summary.avoid, summary.unknown, summary.final, summary.confidence)
    return rows, summary

async def run_pipeline(args: argparse.Namespace) -> int:
    from ..infra.logging import setup_logging
    setup_logging(args.log_file)
    try:
        brands = load_brands_from_excel(args.excel, args.sheet, args.column)
    except Exception as e:
        logging.error("Failed to read Excel: %s", e)
        return 1
    if not brands:
        logging.error("No brands found in Excel")
        return 1

    async with async_playwright() as p:
        ctx = await new_context(p, headless=args.headless)
        all_rows: List[CardRow] = []
        summaries: List[BrandSummary] = []
        for brand in tqdm(brands, desc="Brands"):
            rows, summary = await process_brand(ctx, brand, args.samples, args.artifacts_dir, args.dump)
            all_rows.extend(rows)
            summaries.append(summary)
        await ctx.close()

    write_outputs_json_csv(all_rows, summaries, args.output, args.out_file)
    write_excel(summaries, all_rows, args.xlsx_out)

    print("\nSummary by brand:")
    for s in summaries:
        print(f" - {s.brand}: {s.final} @ {s.confidence}% (GREEN={s.green} AVOID={s.avoid} UNKNOWN={s.unknown} of {s.samples})")
    return 0
