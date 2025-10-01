from __future__ import annotations
import os
import re
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from .prompts import MODEL_NAME, CLOTHING_KEYWORD

def ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)

def clean_str(x: Optional[str]) -> Optional[str]:
    if pd.isna(x):
        return None
    s = str(x).strip()
    return s or None

def normalize_brand(s: Optional[str]) -> Optional[str]:
    if s is None:
        return None
    return re.sub(r"\s+", " ", s.strip().lower())

def split_user_flow(flow: Optional[str]) -> List[str]:
    if not flow:
        return []
    return [seg.strip() for seg in str(flow).split("/") if seg.strip()]

def top_category_from_flow(flow: Optional[str]) -> Optional[str]:
    segs = split_user_flow(flow)
    return segs[0] if segs else None

def is_clothing_category(flow: Optional[str]) -> bool:
    top = top_category_from_flow(flow)
    return bool(top and CLOTHING_KEYWORD in top.lower())

def safe_ratio(n: int, d: int) -> float:
    return (n / d) if d else 0.0

def pick(a, b):
    return a if clean_str(a) else (b if clean_str(b) else None)

# --- Legal & country normalize ---
IP_PATTERN = re.compile(r"^\s*ИП\b", re.IGNORECASE)
LLC_PATTERNS = [
    re.compile(pat, re.IGNORECASE)
    for pat in [r"\bООО\b", r"\bАО\b", r"\bОАО\b", r"\bЗАО\b", r"\bПАО\b", r"общество\s+с\s+ограниченной\s+ответственностью"]
]
RU_ALIASES = {"россия", "рф", "russia", "russian federation", "российская федерация"}

def detect_legal_type(name: Optional[str]) -> str:
    if not name:
        return "OTHER"
    s = name.strip().lower()
    if IP_PATTERN.search(s):
        return "IP"
    if any(p.search(s) for p in LLC_PATTERNS):
        return "LLC"
    return "OTHER"

def normalize_country(s: Optional[str]) -> Optional[str]:
    if not s:
        return None
    t = re.sub(r"\s+", " ", s.strip().lower())
    return "Россия" if t in RU_ALIASES else s.strip()

def is_russia(s: Optional[str]) -> bool:
    if not s:
        return False
    return s.strip().lower() in RU_ALIASES or s.strip() == "Россия"

def rus_legal_display(typ: Optional[str]) -> str:
    if typ == "LLC":
        return "ООО"
    if typ == "IP":
        return "ИП"
    if typ:
        return typ
    return "—"

def _as_text(x) -> str:
    """Коэрсит поле в строку; списки -> склеить пробелом."""
    if x is None:
        return ""
    if isinstance(x, list):
        return " ".join(str(i) for i in x if i is not None)
    return str(x)

# ---------- Extra helpers used by pipeline/render ----------
def build_country_sentence(dominant_country: Optional[str]) -> Optional[str]:
    if not dominant_country:
        return None
    not_ru = " (не Россия)" if not is_russia(dominant_country) else ""
    return f"Доминирующая страна производства — {dominant_country}{not_ru}."

def build_legal_sentence(dominant_legal_type: Optional[str]) -> Optional[str]:
    if not dominant_legal_type:
        return None
    return f"Доминирующее юрлицо — {rus_legal_display(dominant_legal_type)}."

def prefix_invest_rationale(brand, current: str) -> str:
    """Добавляет в rationale префикс из страны/юрлица, если его там ещё нет."""
    parts: List[str] = []
    c = build_country_sentence(brand.dominant_country)
    l = build_legal_sentence(brand.dominant_legal_type)
    if c and c.lower().rstrip(".") not in (current or "").lower():
        parts.append(c)
    if l and l.lower().rstrip(".") not in (current or "").lower():
        parts.append(l)
    if parts:
        return (" ".join(parts) + " " + (current or "")).strip()
    return current or "нет данных"

def non_russia_country_phrase(brand) -> Optional[str]:
    if brand.dominant_country and not is_russia(brand.dominant_country):
        return f"Доминирующая страна производства — {brand.dominant_country} (не Россия)."
    return None

def auto_avoid_tag(brand) -> Optional[str]:
    if brand.auto_avoid_reason:
        return brand.auto_avoid_reason
    if brand.dominant_legal_type == "IP":
        return "Доминирующее юрлицо — ИП."
    if brand.dominant_country and not is_russia(brand.dominant_country):
        return f"Доминирующая страна производства — {brand.dominant_country} (не Россия)."
    return None

def sanitize_pros_for_non_russia(pros: List[str], brand) -> List[str]:
    """Убираем «страна не Россия» из плюсов, если доминирующая страна не РФ (логика из монолита)."""
    if brand.dominant_country and not is_russia(brand.dominant_country):
        bad_patterns = [
            r"\b(иностран|зарубеж|сша|китай|германи|eu|европ|usa|china)\b",
            r"страна.*(не\s*росси|иностр)",
            r"происхождени[ея].*(не\s*росси|иностр)"
        ]
        out = []
        for p in pros:
            txt = p.lower()
            if any(re.search(pat, txt, re.I) for pat in bad_patterns):
                continue
            out.append(p)
        return out
    return pros

# ------------- Data model for reports -------------
@dataclass
class BrandAgg:
    brand: str
    total: int
    greens: int
    avoids: int
    unknowns: int
    has_any_red: bool
    countries: List[str]
    dominant_country: Optional[str]
    dominant_seller: Optional[str]
    dominant_legal_type: Optional[str]
    example_flows: List[str]
    example_products: List[str]
    top_category: Optional[str]
    is_clothing: bool
    bucket: str  # green / monitoring / avoid
    auto_avoid_reason: Optional[str]
    agent_bucket: Optional[str]
    agent_confidence: Optional[str]
    agent_green: Optional[int]
    agent_avoid: Optional[int]
    agent_unknown: Optional[int]
