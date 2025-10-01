from __future__ import annotations
import re
RE_BROWSER_CHECK = re.compile(r"Проверка\\s+браузера", re.I)
RE_RUSSIA = re.compile(r"росси", re.I)
