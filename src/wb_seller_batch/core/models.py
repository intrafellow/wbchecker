# src/wb_seller_batch/core/models.py
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

@dataclass
class CardRow:
    brand: str
    nm_id: str
    product_url: str
    seller_url: Optional[str]
    verdict: str
    legal_excerpt: str
    seller_legal: str
    # v3.1 extras (optional; заполняются в country-пайплайне)
    user_flow: str = ""
    country_of_origin: str = ""

@dataclass
class BrandSummary:
    brand: str
    samples: int
    green: int
    avoid: int
    unknown: int
    final: str  # "green" | "avoid"
    confidence: int  # 0..100

class CardResult(CardRow):
    pass
