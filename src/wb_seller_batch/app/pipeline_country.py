from __future__ import annotations
import argparse
import asyncio
import logging
import os
from dataclasses import asdict
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import quote_plus

import pandas as pd
from tqdm import tqdm
from playwright.async_api import BrowserContext, Page, Error as PWError, async_playwright

from wb_seller_batch.core.models import CardRow, BrandSummary
from wb_seller_batch.infra.logging import setup_logging
from wb_seller_batch.features.navigation.breadcrumbs import extract_breadcrumbs
from wb_seller_batch.features.product.details_panel import (
    ensure_expanded_characteristics,
    extract_country_from_section,
)
from wb_seller_batch.features.extract.classify_country import verdict_by_country
from wb_seller_batch.features.extract.patterns_country import RE_BROWSER_CHECK
from wb_seller_batch.features.search.selectors import PRODUCT_CARD_SEL
from wb_seller_batch.features.search.urls import SEARCH_URL, DETAIL_URL
from wb_seller_batch.infra.browser import new_context, collect_top_nm_ids
from wb_seller_batch.io.excel import load_brands_from_excel
from wb_seller_batch.io.outputs import write_outputs_json_csv, write_excel
from wb_seller_batch.io.artifacts import save_artifacts

def brand_slug(s: str) -> str:
    import re as _re
    s2 = _re.sub(r"\\s+", "_", s.strip())
    s2 = _re.sub(r"[^\\w\\-]+", "", s2, flags=_re.UNICODE)
    return s2.lower() or "brand"

async def wait_browser_check(page: Page) -> None:
    try:
        html = await page.content()
        if RE_BROWSER_CHECK.search(html):
            await page.wait_for_timeout(3500)
    except PWError:
        pass

async def classify_nm(ctx: BrowserContext, nm: str, brand: str, artifacts_dir: str, dump_mode: str, live_csv_path: Optional[str]) -> CardRow:
    product_url = DETAIL_URL.format(nm=nm)
    page = await ctx.new_page()
    verdict = "UNKNOWN"; country = ""; user_flow = ""
    try:
        await page.goto(product_url, wait_until="domcontentloaded")
        await wait_browser_check(page)
        user_flow = await extract_breadcrumbs(page)

        section = await ensure_expanded_characteristics(page)
        if section:
            country = await extract_country_from_section(section)
        else:
            logging.info("DETAILS_PANEL | missing → body fallback")
            try:
                body_txt = await page.evaluate("document.body.innerText")
                import re as _re
                m = _re.search(r"(Страна\\s*производства|Страна[-\\s]*изготовителя|Страна\\s*происхождения|Country\\s*of\\s*origin)\\s*[:\\-–]\\s*([^\\n\\r]+)", body_txt, _re.I)
                if m:
                    country = m.group(2).strip()
                    logging.info("COUNTRY_FOUND | body | value=%s", country)
            except PWError:
                pass

        verdict = verdict_by_country(country)

        logging.info('XLSX_ROW | brand=%s nm=%s user_flow=\"%s\" country=\"%s\" verdict=%s',
                     brand, nm, user_flow, country, verdict)

        if live_csv_path:
            Path(live_csv_path).parent.mkdir(parents=True, exist_ok=True)
            is_new = not os.path.exists(live_csv_path)
            with open(live_csv_path, "a", newline="", encoding="utf-8") as f:
                import csv
                w = csv.writer(f)
                if is_new:
                    w.writerow(["brand","nm_id","product_url","user_flow","country_of_origin","verdict"])
                w.writerow([brand, nm, product_url, user_flow, country, verdict])

        if dump_mode == "always" or (dump_mode == "unknown" and verdict == "UNKNOWN"):
            await save_artifacts(page, f"{brand_slug(brand)}_{nm}_details", artifacts_dir)
    except PWError as e:
        logging.warning("[%s] nm=%s error: %s", brand, nm, e)
        if dump_mode in ("always", "unknown"):
            await save_artifacts(page, f"{brand_slug(brand)}_{nm}_error", artifacts_dir)
    finally:
        await page.close()

    return CardRow(
        brand=brand,
        nm_id=nm,
        product_url=product_url,
        seller_url=None,
        verdict=verdict,
        legal_excerpt="",
        seller_legal="",
        user_flow=user_flow,
        country_of_origin=country,
    )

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

async def process_brand(ctx: BrowserContext, brand: str, samples: int, artifacts_root: Optional[str], dump_mode: str, live_csv_path: Optional[str]):
    logging.info("BRAND_START | %s", brand)
    page = await ctx.new_page()
    rows: List[CardRow] = []
    try:
        await page.goto(SEARCH_URL.format(q=quote_plus(brand)), wait_until="domcontentloaded")
        nm_ids = await collect_top_nm_ids(page, need=max(5, samples))
    finally:
        await page.close()
    nm_ids = nm_ids[:samples]
    art_dir = os.path.join(artifacts_root, brand_slug(brand)) if artifacts_root else ""
    for nm in tqdm(nm_ids, desc=f"{brand}: cards", leave=False):
        row = await classify_nm(ctx, nm, brand, art_dir, dump_mode, live_csv_path)
        rows.append(row)
    summary = compute_summary(rows)
    logging.info("BRAND_DONE  | %s | green=%d avoid=%d unknown=%d final=%s conf=%d%%",
                 brand, summary.green, summary.avoid, summary.unknown, summary.final, summary.confidence)
    return rows, summary

async def run_pipeline(args: argparse.Namespace) -> int:
    setup_logging(args.log_file)
    try:
        brands = load_brands_from_excel(args.excel, args.sheet, args.column)
    except Exception as e:
        logging.error("Failed to read Excel: %s", e)
        return 1
    if not brands:
        logging.error("No brands found in Excel")
        return 1

    live_csv_path = args.live_csv
    if live_csv_path:
        Path(live_csv_path).parent.mkdir(parents=True, exist_ok=True)
        try:
            os.remove(live_csv_path)
        except FileNotFoundError:
            pass

    async with async_playwright() as p:
        ctx = await new_context(p, headless=args.headless)
        all_rows: List[CardRow] = []
        summaries: List[BrandSummary] = []
        for brand in tqdm(brands, desc="Brands"):
            rows, summary = await process_brand(ctx, brand, args.samples, args.artifacts_dir, args.dump, live_csv_path)
            all_rows.extend(rows)
            summaries.append(summary)
        await ctx.close()

    write_outputs_json_csv(all_rows, summaries, args.output, args.out_file)
    write_excel(summaries, all_rows, args.xlsx_out)

    print("\nSummary by brand:")
    for s in summaries:
        print(f" - {s.brand}: {s.final} @ {s.confidence}% (GREEN={s.green} AVOID={s.avoid} UNKNOWN={s.unknown} of {s.samples})")
    return 0
