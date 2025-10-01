from __future__ import annotations
from pathlib import Path
from typing import Dict, List

import pandas as pd
from tqdm.auto import tqdm

from .prompts import MODEL_NAME
from .helpers import (
    safe_ratio, rus_legal_display, is_russia, _as_text,
    auto_avoid_tag, non_russia_country_phrase, prefix_invest_rationale, sanitize_pros_for_non_russia,
    BrandAgg
)

# Local copies (no circular imports)
def _auto_avoid_tag(brand: BrandAgg):
    if brand.auto_avoid_reason:
        return brand.auto_avoid_reason
    if brand.dominant_legal_type == "IP":
        return "Доминирующее юрлицо — ИП."
    if brand.dominant_country and not is_russia(brand.dominant_country):
        return f"Доминирующая страна производства — {brand.dominant_country} (не Россия)."
    return None

def render_minto_md(brand: BrandAgg, site: Dict, summary: Dict, invest: Dict, opinion_mode: bool) -> str:
    countries_line = ", ".join(brand.countries) if brand.countries else "—"
    flow_lines = "\n".join(f"- {x}" for x in brand.example_flows) if brand.example_flows else "- —"
    product_lines = "\n".join(f"- {x}" for x in brand.example_products) if brand.example_products else "- —"

    site_lik = site.get("ru_site_likelihood","неопределённо")
    site_type = site.get("site_type","неопределённо")
    site_comment = site.get("comment","—")
    ru_site_line = f"Оценка RU-сайта: {site_lik} · тип: {site_type} — {site_comment}"

    aa = _auto_avoid_tag(brand)

    top_line = _as_text(summary.get("top_line"))
    if not top_line:
        top_line = (
            f"{brand.brand}: корзина — **{brand.bucket}**, GREEN/AVOID/UNKNOWN: "
            f"{brand.greens}/{brand.avoids}/{brand.unknowns}; страны: {countries_line}."
        )
    if brand.bucket == "avoid" and aa and "Auto-AVOID" not in top_line:
        tl = top_line.lstrip()
        top_line = f"Auto-AVOID: {aa} " + (tl[0].upper() + tl[1:] if tl else "")

    short_answer = _as_text(summary.get("short_answer"))
    if not short_answer:
        short_answer = (
            f"Корзина: {brand.bucket}. "
            f"{('Auto-AVOID: ' + aa).rstrip('.') + '. ' if aa else ''}"
            f"Юрлицо: {rus_legal_display(brand.dominant_legal_type) if brand.dominant_legal_type else '—'}; "
            f"доминирующая страна: {brand.dominant_country or '—'}."
        )
    else:
        if aa and "auto-avoid" not in short_answer.lower():
            short_answer = (f"{('Auto-AVOID: ' + aa).rstrip('.')}. " + short_answer).strip()

    reasons = summary.get("reasons") or []
    if isinstance(reasons, dict):
        reasons = [reasons]
    norm_reasons = []
    for r in reasons:
        if isinstance(r, dict):
            norm_reasons.append({
                "title": r.get("title","нет данных"),
                "description": r.get("description","нет данных"),
                "sources": r.get("sources","нет данных"),
            })
        else:
            txt = _as_text(r)
            norm_reasons.append({"title": txt or "нет данных", "description": "нет данных", "sources": "нет данных"})
    while len(norm_reasons) < 2:
        norm_reasons.append({"title": "нет данных", "description": "нет данных", "sources": "нет данных"})
    reasons_md = "\n".join(
        f"{i}. {r.get('title','нет данных')}. {r.get('description','нет данных')} (Источники: {r.get('sources','нет данных')})"
        for i, r in enumerate(norm_reasons[:2], start=1)
    )

    invest_line = (invest.get("decision") or "hold")
    invest_rationale = _as_text(invest.get("rationale")) or "нет данных"
    pros_list = invest.get("pros") or []
    cons_list = invest.get("cons") or []
    if not pros_list: pros_list = ["нет данных"]
    if not cons_list: cons_list = ["нет данных"]

    pros_md = "\n".join(f"- {p}" for p in pros_list)
    cons_md = "\n".join(f"- {c}" for c in cons_list)

    agent_bl = (
        f"- Корзина агента: **{brand.agent_bucket or '—'}**; уверенность: {brand.agent_confidence or '—'}\n"
        f"- Счётчики агента: green {brand.agent_green if brand.agent_green is not None else '—'}, "
        f"avoid {brand.agent_avoid if brand.agent_avoid is not None else '—'}, "
        f"unknown {brand.agent_unknown if brand.agent_unknown is not None else '—'}"
    )

    footer_note = (
        f"*Модель: {MODEL_NAME}. Режим: opinion_mode — решение модели без жёсткой форсировки порогами. "
        f"Внешний поиск не использовался; ответы основаны только на данных из входных xlsx.*"
        if opinion_mode
        else f"*Модель: {MODEL_NAME}. Внешний поиск не использовался; ответы основаны только на данных из входных xlsx.*"
    )

    return f"""# Одностраничный отчёт — {brand.brand}
(бренд «{brand.brand}»)

## Категория и сайт
- Категория (верхний уровень): **{brand.top_category or '—'}**
- Юр. лицо (доминирующее): {brand.dominant_seller or '—'} ({rus_legal_display(brand.dominant_legal_type)})
- Доминирующая страна производства: {brand.dominant_country or '—'}
- {ru_site_line}

## Top-line
{top_line}

## Краткий ответ (уровень пирамиды)
{short_answer}

## 2 причины (MECE)
Оценка индустрии (важность бренда)
Индустрия: {(_as_text(summary.get('industry_line')) or 'нет данных')}
Важность бренда для потребителей: {(_as_text(summary.get('brand_importance_score')) or 'нет данных')}/10 — {(_as_text(summary.get('brand_importance_rationale')) or 'нет данных')}

{reasons_md}

## Сводка агента (brands_summary)
{agent_bl}

## Данные (основание)
- Страны производства: {countries_line}
- Примеры user-flow:
{flow_lines}

- Примеры карточек:
{product_lines}

### Метрики
- Всего карточек: {brand.total}
- GREEN: {brand.greens}
- AVOID: {brand.avoids}
- UNKNOWN: {brand.unknowns} (≈ {round(safe_ratio(brand.unknowns, brand.total)*100,1)}%)
- Есть хотя бы один AVOID: {"да" if brand.has_any_red else "нет"}

## Инвестировала бы нейронка?
**Решение:** {invest_line}
**Обоснование:** {invest_rationale}

**Плюсы:**
{pros_md}

**Минусы:**
{cons_md}

{footer_note}
"""

def export_buckets(agg_df: pd.DataFrame, out_dir: Path, mode: str) -> Path:
    out_path = out_dir / ("buckets_sorted.xlsx" if mode == "sorted_one_sheet" else "buckets_multi.xlsx")
    if mode == "sorted_one_sheet":
        df = agg_df.copy()
        order = {"green": 0, "monitoring": 1, "avoid": 2}
        df["__order"] = df["bucket"].map(order).fillna(1)
        df = df.sort_values(["__order", "brand"])
        cols = [
            "brand","bucket","auto_avoid_reason","top_category","is_clothing",
            "dominant_seller","dominant_legal_type","dominant_country",
            "has_any_red",
            "total","greens","avoids","unknowns","unknown_ratio",
            "countries",
            "agent_bucket","agent_confidence","agent_green","agent_avoid","agent_unknown",
        ]
        with pd.ExcelWriter(out_path, engine="openpyxl") as xw:
            df[cols].to_excel(xw, index=False, sheet_name="buckets")
    else:
        with pd.ExcelWriter(out_path, engine="openpyxl") as xw:
            for bucket in ["green","monitoring","avoid"]:
                dfb = agg_df[agg_df["bucket"] == bucket].copy().sort_values("brand")
                cols = [
                    "brand","auto_avoid_reason","top_category","is_clothing",
                    "dominant_seller","dominant_legal_type","dominant_country",
                    "has_any_red",
                    "total","greens","avoids","unknowns","unknown_ratio",
                    "countries",
                    "agent_bucket","agent_confidence","agent_green","agent_avoid","agent_unknown",
                ]
                dfb[cols].to_excel(xw, index=False, sheet_name=bucket)
    return out_path
