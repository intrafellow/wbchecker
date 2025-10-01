from __future__ import annotations
from typing import List, Optional
import pandas as pd


def load_brands_from_excel(path: str, sheet: Optional[str], column: Optional[str]) -> List[str]:
    df = pd.read_excel(path, sheet_name=sheet or 0)
    if column and column in df.columns:
        col = df[column]
    else:
        candidates = [c for c in df.columns if str(c).strip().lower() in {"brand", "бренд", "brand_name", "название бренда"}]
        col = df[candidates[0]] if candidates else df[df.columns[0]]
    brands = [str(x).strip() for x in col.tolist() if isinstance(x, (str,)) and str(x).strip()]
    seen = set(); uniq: List[str] = []
    for b in brands:
        key = b.lower()
        if key not in seen:
            uniq.append(b); seen.add(key)
    return uniq
