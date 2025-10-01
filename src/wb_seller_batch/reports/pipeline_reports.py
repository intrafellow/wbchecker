from __future__ import annotations
import logging
from pathlib import Path
from typing import Dict
import pandas as pd
from tqdm.auto import tqdm

from .readers import read_all_details, read_all_agent_summary
from .merge_agg import merge_two_files, aggregate_by_brand
from .gemini_glue import init_gemini, probe_ru_site, enforce_site_rules, ask_summary, ask_invest
from .render_export import render_minto_md, export_buckets
from .helpers import BrandAgg, ensure_dir, _as_text

DEFAULT_UNKNOWN_RATIO_MONITORING = 0.4
DEFAULT_AVOID_RATIO_BUCKET = 0.5
DEFAULT_UNKNOWN_INVEST_THRESHOLD = 0.70
DEFAULT_AVOID_INVEST_THRESHOLD = 0.50

def normalize_invest_decision(x: str | None) -> str:
    if not x: return "hold"
    s = str(x).strip().lower()
    mapping = {
        "инвестировать": "invest", "вкладывать": "invest", "да": "invest",
        "держать": "hold", "подождать": "hold", "ожидать": "hold",
        "избегать": "avoid", "не инвестировать": "avoid", "нет": "avoid",
    }
    if s in {"invest","hold","avoid"}: return s
    return mapping.get(s, "hold")

def apply_hard_guards(brand: BrandAgg, decision: str) -> str:
    if brand.dominant_legal_type == "IP": return "avoid"
    if brand.dominant_country and str(brand.dominant_country).strip() and str(brand.dominant_country).strip().lower() not in {"россия","рф","russia","russian federation","российская федерация"}:
        return "avoid"
    return decision

def enforce_invest_consistency(brand: BrandAgg, invest_json: Dict,
                               unknown_invest_threshold: float, avoid_invest_threshold: float) -> Dict:
    unknown_ratio = (brand.unknowns / brand.total) if brand.total else 1.0
    avoids_ratio = (brand.avoids / brand.total) if brand.total else 0.0
    if brand.is_clothing or (brand.auto_avoid_reason and brand.bucket == "avoid"):
        hard = "avoid"
    elif avoids_ratio >= avoid_invest_threshold:
        hard = "avoid"
    elif unknown_ratio > unknown_invest_threshold:
        hard = "hold"
    else:
        hard = "invest"
    out = dict(invest_json or {})
    out["decision"] = hard
    pros = list(out.get("pros") or [])
    cons = list(out.get("cons") or [])
    reason = (brand.auto_avoid_reason or
              ("Доминирующее юрлицо — ИП." if brand.dominant_legal_type == "IP" else None) or
              (f"Доминирующая страна производства — {brand.dominant_country} (не Россия)." if brand.dominant_country and str(brand.dominant_country).strip().lower() not in {"россия","рф","russia","russian federation","российская федерация"} else None))
    if hard == "avoid" and reason:
        if all(reason.lower() not in c.lower() for c in cons):
            cons.append(f"Авто-правило: {reason}")
    country_line = (f"Доминирующая страна производства — {brand.dominant_country} (не Россия)."
                    if brand.dominant_country and str(brand.dominant_country).strip().lower() not in {"россия","рф","russia","russian federation","российская федерация"}
                    else None)
    cur_rat = (_as_text(out.get("rationale"))).strip()
    if country_line:
        if country_line.lower().rstrip(".") not in cur_rat.lower():
            cur_rat = (country_line + " " + cur_rat).strip() if cur_rat else country_line
        if all(country_line.lower() not in c.lower() for c in cons):
            cons.append(country_line)
    out["rationale"] = cur_rat or ("Высокий риск по правилам отбора." if hard=="avoid" else out.get("rationale",""))
    if hard == "hold":
        txt = f"Доля UNKNOWN {brand.unknowns}/{brand.total} (≈ {round(unknown_ratio*100,1)}%) > {int(unknown_invest_threshold*100)}% — пауза."
        if all(("unknown" not in c.lower()) and ("неизвест" not in c.lower()) and ("monitor" not in c.lower()) and ("монитор" not in c.lower()) for c in cons):
            cons.append(txt)
        if not out.get("rationale"):
            out["rationale"] = txt
    out["pros"] = pros
    out["cons"] = cons
    return out

def run_pipeline(
    file1: Path,
    file2: Path,
    out_dir: Path,
    unknown_ratio_monitoring: float = DEFAULT_UNKNOWN_RATIO_MONITORING,
    avoid_ratio_threshold: float = DEFAULT_AVOID_RATIO_BUCKET,
    xlsx_mode: str = "sorted_one_sheet",
    unknown_invest_threshold: float = DEFAULT_UNKNOWN_INVEST_THRESHOLD,
    avoid_invest_threshold: float = DEFAULT_AVOID_INVEST_THRESHOLD,
    opinion_mode: bool = False,
) -> None:
    ensure_dir(out_dir)
    reports_dir = out_dir / "reports"
    ensure_dir(reports_dir)

    logging.info("Reading ALL sheets (details) from file1...")
    df1 = read_all_details(file1, file_id=1)
    logging.info("Reading ALL sheets (details) from file2...")
    df2 = read_all_details(file2, file_id=2)

    logging.info("Reading ALL sheets (agent summary) from both files...")
    agent1 = read_all_agent_summary(file1, file_id=1)
    agent2 = read_all_agent_summary(file2, file_id=2)
    agent_all = pd.concat([agent1, agent2], ignore_index=True) if not agent1.empty or not agent2.empty else pd.DataFrame()

    logging.info("Merging details...")
    merged = merge_two_files(df1, df2)
    if "brand_norm" not in merged.columns:
        merged["brand_norm"] = merged["brand"].fillna("").astype(str).str.strip().str.lower()
    merged = merged[merged["brand_norm"] != ""].copy()

    logging.info("Aggregating by brand...")
    agg = aggregate_by_brand(merged, agent_all, unknown_ratio_monitoring, avoid_ratio_threshold)

    logging.info("Init Gemini...")
    model = init_gemini()

    for _, row in tqdm(agg.iterrows(), total=len(agg), desc="Generating reports"):
        brand_obj = BrandAgg(
            brand=row["brand"],
            total=int(row["total"]),
            greens=int(row["greens"]),
            avoids=int(row["avoids"]),
            unknowns=int(row["unknowns"]),
            has_any_red=bool(row["has_any_red"]),
            countries=list(row["countries"]),
            dominant_country=row["dominant_country"],
            dominant_seller=row["dominant_seller"],
            dominant_legal_type=row["dominant_legal_type"],
            example_flows=list(row["example_flows"]),
            example_products=list(row["example_products"]),
            top_category=row["top_category"],
            is_clothing=bool(row["is_clothing"]),
            bucket=row["bucket"],
            auto_avoid_reason=row["auto_avoid_reason"],
            agent_bucket=row["agent_bucket"],
            agent_confidence=row["agent_confidence"],
            agent_green=(None if pd.isna(row["agent_green"]) else int(row["agent_green"]) if row["agent_green"] is not None else None),
            agent_avoid=(None if pd.isna(row["agent_avoid"]) else int(row["agent_avoid"]) if row["agent_avoid"] is not None else None),
            agent_unknown=(None if pd.isna(row["agent_unknown"]) else int(row["agent_unknown"]) if row["agent_unknown"] is not None else None),
        )

        site_json = probe_ru_site(model, brand_obj)
        site_json = enforce_site_rules(site_json, brand_obj)

        summary_json = ask_summary(model, brand_obj, site_json)

        invest_json = ask_invest(model, brand_obj, site_json, opinion_mode=opinion_mode)
        if isinstance(invest_json, dict):
            invest_json["decision"] = normalize_invest_decision(invest_json.get("decision"))
            invest_json["decision"] = apply_hard_guards(brand_obj, invest_json["decision"])

        if not opinion_mode:
            invest_json = enforce_invest_consistency(
                brand_obj, invest_json,
                unknown_invest_threshold=unknown_invest_threshold,
                avoid_invest_threshold=avoid_invest_threshold,
            )
            invest_json["decision"] = apply_hard_guards(brand_obj, invest_json["decision"])
        else:
            invest_json["rationale"] = ( _as_text(invest_json.get("rationale")) or "" )

        md = render_minto_md(brand_obj, site_json, summary_json, invest_json, opinion_mode=opinion_mode)
        fname = f"{(brand_obj.brand or 'brand').strip().lower().replace(' ', '_')}.md"
        (reports_dir / fname).write_text(md, encoding="utf-8")

    export_buckets(agg, out_dir, xlsx_mode)
    logging.info("Done.")
