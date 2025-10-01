from __future__ import annotations
import argparse
import asyncio
import sys

from .pipeline import run_pipeline

def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="WB seller-type batch checker (modular layout)")
    p.add_argument("--excel", required=True, help="Path to Excel file with brands")
    p.add_argument("--sheet", help="Sheet name (default: first)")
    p.add_argument("--column", help="Column name with brands (auto-detect if omitted)")
    p.add_argument("--samples", type=int, default=3, help="Cards per brand (default: 3)")
    p.add_argument("--headless", action="store_true", help="Run headless")
    p.add_argument("--output", choices=["csv", "json"], help="Aggregated output format (optional)")
    p.add_argument("--out-file", help="Output file path for JSON/CSV")
    p.add_argument("--xlsx-out", required=True, help="Excel output path (brands_summary + details)")
    p.add_argument("--artifacts-dir", help="Root dir for html/png artifacts (per brand)")
    p.add_argument("--dump", choices=["unknown", "always"], default="unknown", help="When to dump artifacts")
    p.add_argument("--log-file", help="Path to log file")
    return p.parse_args(argv)

def main() -> int:
    args = parse_args(sys.argv[1:])
    try:
        return asyncio.run(run_pipeline(args))
    except KeyboardInterrupt:
        print("\nОстановлено пользователем")
        return 1
