from __future__ import annotations
import re

RE_IP = re.compile(r"\b(ИП|индивидуальный\s+предприниматель)\b", re.IGNORECASE)
RE_LLC = re.compile(r"\b(ООО|общество\s+с\s+ограниченной\s+ответственностью)\b", re.IGNORECASE)
RE_BROWSER_CHECK = re.compile(r"Проверка\s+браузера", re.IGNORECASE)
RE_ABS_SELLER_URL = re.compile(r"https://www\.wildberries\.ru/seller/\d+", re.IGNORECASE)
RE_REL_SELLER_URL = re.compile(r'href="(/seller/\d+)"', re.IGNORECASE)
