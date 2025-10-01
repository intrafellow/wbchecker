from __future__ import annotations
import argparse
import logging
from pathlib import Path

from wb_seller_batch.reports.pipeline_reports import run_pipeline, \
    DEFAULT_UNKNOWN_RATIO_MONITORING, DEFAULT_AVOID_RATIO_BUCKET, \
    DEFAULT_UNKNOWN_INVEST_THRESHOLD, DEFAULT_AVOID_INVEST_THRESHOLD

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Brand Minto reports (ALL sheets, RU-site inference, hard guards, pros sanitization)")
    p.add_argument("--file1", type=Path, required=True, help="XLSX #1")
    p.add_argument("--file2", type=Path, required=True, help="XLSX #2")
    p.add_argument("--out_dir", type=Path, required=True, help="Output directory")
    p.add_argument("--unknown_ratio_monitoring", type=float, default=DEFAULT_UNKNOWN_RATIO_MONITORING)
    p.add_argument("--avoid_ratio_threshold", type=float, default=DEFAULT_AVOID_RATIO_BUCKET)
    p.add_argument("--unknown_invest_threshold", type=float, default=DEFAULT_UNKNOWN_INVEST_THRESHOLD)
    p.add_argument("--avoid_invest_threshold", type=float, default=DEFAULT_AVOID_INVEST_THRESHOLD)
    p.add_argument("--xlsx_mode", choices=["sorted_one_sheet", "multi_sheet"], default="sorted_one_sheet")
    p.add_argument("--opinion_mode", action="store_true", help="Model decides invest/hold/avoid; hard guards still apply")
    p.add_argument("--log_level", default="INFO")
    return p.parse_args()

def main() -> int:
    args = parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO), format="%(levelname)s %(message)s")
    run_pipeline(
        file1=args.file1,
        file2=args.file2,
        out_dir=args.out_dir,
        unknown_ratio_monitoring=args.unknown_ratio_monitoring,
        avoid_ratio_threshold=args.avoid_ratio_threshold,
        xlsx_mode=args.xlsx_mode,
        unknown_invest_threshold=args.unknown_invest_threshold,
        avoid_invest_threshold=args.avoid_invest_threshold,
        opinion_mode=args.opinion_mode,
    )
    return 0
