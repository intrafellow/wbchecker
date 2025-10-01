from __future__ import annotations
import os, json
from typing import Dict, Optional

from .prompts import MODEL_NAME, PROMPT_SITE_EN, PROMPT_INVEST_EN, PROMPT_SUMMARY_EN
from .helpers import is_russia, rus_legal_display, _as_text, BrandAgg, sanitize_pros_for_non_russia  # type: ignore

# local copies of helpers to avoid circular import for sanitize_pros
from .helpers import BrandAgg as _BrandAgg
from .helpers import is_russia as _is_russia
from .helpers import rus_legal_display as _rus_legal_display
from .helpers import _as_text as _as_text_local

try:
    import google.generativeai as genai  # type: ignore
except Exception:
    genai = None

def init_gemini() -> Optional[object]:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    if genai is None:
        raise RuntimeError("google-generativeai not installed. Run: poetry add --group ai google-generativeai")
    genai.configure(api_key=api_key)
    return genai.GenerativeModel(MODEL_NAME)

def call_gemini_json(model, prompt_en: str, payload: Dict) -> Dict:
    prompt = prompt_en.replace("{payload}", json.dumps(payload, ensure_ascii=False))
    resp = model.generate_content([prompt], generation_config={"response_mime_type": "application/json"})
    text = resp.text or "{}"
    try:
        return json.loads(text)
    except Exception:
        return {"error": "bad_json", "raw": text}

def probe_ru_site(model, brand_row: _BrandAgg) -> Dict:
    payload = {
        "_task": "site",
        "brand": brand_row.brand,
        "dominant_seller": brand_row.dominant_seller,
        "dominant_legal_type": brand_row.dominant_legal_type,
        "countries": brand_row.countries,
        "dominant_country": brand_row.dominant_country,
        "category": brand_row.top_category,
        "auto_avoid_reason": brand_row.auto_avoid_reason,
        "agent": {
            "bucket": brand_row.agent_bucket,
            "confidence": brand_row.agent_confidence,
            "counts": {"green": brand_row.agent_green, "avoid": brand_row.agent_avoid, "unknown": brand_row.agent_unknown}
        }
    }
    return call_gemini_json(model, PROMPT_SITE_EN, payload)

def enforce_site_rules(site_json: Dict, brand: _BrandAgg) -> Dict:
    out = dict(site_json or {})
    def norm(v, allowed):
        s = (v or "").strip().lower()
        mapping = {
            "official": "официальный",
            "distributor": "дистрибьюторский",
            "marketplace": "маркетплейс/витрина",
            "витрина": "маркетплейс/витрина",
            "likely": "вероятно есть",
            "unlikely": "вряд ли",
            "unknown": "неопределённо",
        }
        s = mapping.get(s, v or "")
        return s if s in allowed else None
    out["site_type"] = norm(out.get("site_type"),
                            {"официальный","дистрибьюторский","маркетплейс/витрина","неопределённо"}) or "неопределённо"
    out["ru_site_likelihood"] = norm(out.get("ru_site_likelihood"),
                                     {"вероятно есть","вряд ли","неопределённо"}) or "неопределённо"
    out["comment"] = (out.get("comment") or "—").strip()

    has_country = bool(brand.dominant_country and str(brand.dominant_country).strip())
    is_ru_country = has_country and _is_russia(brand.dominant_country)

    if has_country and not is_ru_country:
        out["site_type"] = "дистрибьюторский"
        out["ru_site_likelihood"] = "вероятно есть"
        out["comment"] = f"Иностранное производство ({brand.dominant_country}); в РФ обычно работает дистрибьютор."
        return out

    if is_ru_country and brand.dominant_legal_type == "LLC":
        out["site_type"] = "официальный"
        out["ru_site_likelihood"] = "вероятно есть"
        out["comment"] = "Российское ООО и русские карточки ⇒ официальный сайт вероятен."
        return out

    if brand.dominant_legal_type == "IP":
        out["site_type"] = "маркетплейс/витрина"
        out["ru_site_likelihood"] = "неопределённо"
        out["comment"] = "Доминирующее юрлицо — ИП; чаще витрина маркетплейса без отдельного официального сайта."
        return out

    return out

def ask_summary(model, brand_row: _BrandAgg, site_json: Dict) -> Dict:
    payload = {
        "_task": "summary",
        "brand": brand_row.brand,
        "dominant_seller": brand_row.dominant_seller,
        "dominant_legal_type": brand_row.dominant_legal_type,
        "bucket": brand_row.bucket,
        "metrics": {
            "total": brand_row.total,
            "greens": brand_row.greens,
            "avoids": brand_row.avoids,
            "unknowns": brand_row.unknowns,
            "unknown_ratio": brand_row.unknowns / brand_row.total if brand_row.total else 1.0,
        },
        "countries": brand_row.countries,
        "dominant_country": brand_row.dominant_country,
        "category": brand_row.top_category,
        "auto_avoid_reason": brand_row.auto_avoid_reason,
        "site": site_json,
        "agent": {
            "bucket": brand_row.agent_bucket,
            "confidence": brand_row.agent_confidence,
            "counts": {"green": brand_row.agent_green, "avoid": brand_row.agent_avoid, "unknown": brand_row.agent_unknown}
        },
        "examples": {
            "flows": brand_row.example_flows,
            "products": brand_row.example_products,
        }
    }
    return call_gemini_json(model, PROMPT_SUMMARY_EN, payload)

def ask_invest(model, brand_row: _BrandAgg, site_json: Dict, opinion_mode: bool) -> Dict:
    payload_bucket = None if opinion_mode else brand_row.bucket
    payload_auto_reason = None if opinion_mode else brand_row.auto_avoid_reason
    payload = {
        "_task": "invest",
        "brand": brand_row.brand,
        "dominant_seller": brand_row.dominant_seller,
        "dominant_legal_type": brand_row.dominant_legal_type,
        "bucket": payload_bucket,
        "category": brand_row.top_category,
        "metrics": {
            "total": brand_row.total,
            "greens": brand_row.greens,
            "avoids": brand_row.avoids,
            "unknowns": brand_row.unknowns,
        },
        "countries": brand_row.countries,
        "dominant_country": brand_row.dominant_country,
        "site": site_json,
        "agent": {
            "bucket": brand_row.agent_bucket,
            "confidence": brand_row.agent_confidence,
            "counts": {"green": brand_row.agent_green, "avoid": brand_row.agent_avoid, "unknown": brand_row.agent_unknown}
        },
        "policy": {"clothing_is_auto_avoid": brand_row.is_clothing},
        "hints": {"auto_avoid_reason": payload_auto_reason}
    }
    return call_gemini_json(model, PROMPT_INVEST_EN, payload)
