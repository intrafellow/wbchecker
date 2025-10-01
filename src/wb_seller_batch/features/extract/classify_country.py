from __future__ import annotations
from .patterns_country import RE_RUSSIA

def verdict_by_country(country: str) -> str:
    if not country:
        return "UNKNOWN"
    return "GREEN" if RE_RUSSIA.search(country) else "AVOID"
