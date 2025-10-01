# src/wb_seller_batch/io/outputs.py
from __future__ import annotations
from pathlib import Path
from typing import List, Optional
import csv
import json
from dataclasses import asdict
from datetime import datetime
import logging
import pandas as pd

from ..core.models import CardRow, BrandSummary

def _has_attr(rows: List[CardRow], name: str) -> bool:
    return bool(rows) and hasattr(rows[0], name)

def write_outputs_json_csv(rows: List[CardRow], summaries: List[BrandSummary], output: str, out_file: Optional[str]) -> None:
    if not output:
        return
    out_path = out_file or ("wb_batch.json" if output == "json" else "wb_batch.csv")
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)

    # JSON: dataclasses.asdict → возьмёт все поля (в т.ч. user_flow/country_of_origin)
    if output == "json":
        data = {
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "rows": [asdict(r) for r in rows],
            "brands": [asdict(s) for s in summaries],
        }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        logging.info("Saved JSON → %s", out_path)
        return

    # CSV: динамически добавляем столбцы, если есть
    base_header = [
        "brand", "nm_id", "product_url", "seller_url",
        "verdict", "legal_excerpt", "seller_legal",
    ]
    extra_cols: List[str] = []
    if _has_attr(rows, "user_flow"):
        extra_cols.append("user_flow")
    if _has_attr(rows, "country_of_origin"):
        extra_cols.append("country_of_origin")

    header = base_header + extra_cols

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        for r in rows:
            row = [
                r.brand,
                r.nm_id,
                r.product_url,
                r.seller_url or "",
                r.verdict,
                r.legal_excerpt,
                r.seller_legal,
            ]
            if "user_flow" in extra_cols:
                row.append(getattr(r, "user_flow", ""))
            if "country_of_origin" in extra_cols:
                row.append(getattr(r, "country_of_origin", ""))
            w.writerow(row)
    logging.info("Saved CSV → %s", out_path)

def write_excel(summaries: List[BrandSummary], rows: List[CardRow], xlsx_out: str) -> None:
    if not xlsx_out:
        return
    Path(xlsx_out).parent.mkdir(parents=True, exist_ok=True)

    # Sheet 1: brands_summary
    df_sum = pd.DataFrame([
        {
            "brand": s.brand,
            "bracket": s.final,
            "confidence": s.confidence,
            "green": s.green,
            "avoid": s.avoid,
            "unknown": s.unknown,
            "samples": s.samples,
        }
        for s in summaries
    ])

    # Sheet 2: details (динамические колонки)
    has_user_flow = _has_attr(rows, "user_flow")
    has_country = _has_attr(rows, "country_of_origin")

    df_rows = pd.DataFrame([
        {
            "brand": r.brand,
            "nm_id": r.nm_id,
            "product_url": r.product_url,
            "seller_url": r.seller_url,
            "verdict": r.verdict,
            "legal_excerpt": r.legal_excerpt,
            "seller_legal": r.seller_legal,
            **({"user_flow": getattr(r, "user_flow", "")} if has_user_flow else {}),
            **({"country_of_origin": getattr(r, "country_of_origin", "")} if has_country else {}),
        }
        for r in rows
    ])

    with pd.ExcelWriter(xlsx_out, engine="openpyxl") as writer:
        df_sum.to_excel(writer, index=False, sheet_name="brands_summary")
        df_rows.to_excel(writer, index=False, sheet_name="details")
    logging.info("Saved Excel → %s", xlsx_out)
