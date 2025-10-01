from __future__ import annotations
import re
from .patterns import RE_LLC, RE_IP

def extract_legal_name(txt: str) -> str:
    if not txt:
        return ""
    lines = [l.strip(" -—:;\t") for l in txt.splitlines() if l.strip()]
    for line in lines:
        if RE_LLC.search(line) or RE_IP.search(line):
            if re.fullmatch(r"(?i)(?:ооо|общество\s+с\s+ограниченной\s+ответственностью|ип|индивидуальный\s+предприниматель)\.?", line):
                break
            return line[:200]
    m = re.search(
        r"(.{0,80}(?:ООО|Общество\s+с\s+ограниченной\s+ответственностью|ИП|Индивидуальный\s+предприниматель).{0,80})",
        txt,
        re.IGNORECASE | re.DOTALL,
    )
    if m:
        return " ".join(m.group(1).split())[:200]
    return (lines[0][:200] if lines else "")
