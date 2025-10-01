from __future__ import annotations
from .patterns import RE_LLC, RE_IP

def classify_text(txt: str) -> str:
    if RE_LLC.search(txt):
        return "GREEN"
    if RE_IP.search(txt):
        return "AVOID"
    return "UNKNOWN"
