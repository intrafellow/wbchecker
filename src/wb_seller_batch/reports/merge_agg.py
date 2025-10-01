from __future__ import annotations
from typing import Dict, List, Optional
import pandas as pd

from .helpers import (
    normalize_brand, pick, normalize_country, detect_legal_type,
    is_russia, top_category_from_flow, is_clothing_category
)

def canon_verdict(v: Optional[str]) -> Optional[str]:
    if not v: return None
    u = v.strip().upper()
    if u in {"GREEN","ACCEPT"}: return "GREEN"
    if u in {"AVOID","RED"}: return "AVOID"
    if u in {"MONITOR","YELLOW","UNKNOWN"}: return "UNKNOWN"
    return None

def merge_two_files(df1_all: pd.DataFrame, df2_all: pd.DataFrame) -> pd.DataFrame:
    df1 = df1_all.copy()
    df2 = df2_all.copy()
    for df in (df1, df2):
        df["brand_norm"] = df["brand"].apply(lambda s: normalize_brand(s) or "")
    key = ["brand_norm","nm_id","product_url"]
    merged = pd.merge(df1, df2, how="outer", on=key, suffixes=("_f1","_f2"))
    rows: List[Dict] = []
    for _, r in merged.iterrows():
        rows.append({
            "brand": pick(r.get("brand_f1"), r.get("brand_f2")),
            "nm_id": r["nm_id"],
            "product_url": pick(r.get("product_url_f1"), r.get("product_url_f2")),
            "seller_url": pick(r.get("seller_url_f1"), r.get("seller_url_f2")),
            "verdict": canon_verdict(pick(r.get("verdict_f1"), r.get("verdict_f2"))),
            "legal_excerpt": pick(r.get("legal_excerpt_f1"), r.get("legal_excerpt_f2")),
            "seller_legal": pick(r.get("seller_legal_f1"), r.get("seller_legal_f2")),
            "user_flow": pick(r.get("user_flow_f2"), r.get("user_flow_f1")),
            "country_of_origin": normalize_country(pick(r.get("country_of_origin_f2"), r.get("country_of_origin_f1"))),
        })
    out = pd.DataFrame(rows)
    out["brand_norm"] = out["brand"].apply(lambda s: (normalize_brand(s) or ""))
    return out

def aggregate_by_brand(details: pd.DataFrame, agent: pd.DataFrame,
                       unknown_ratio_monitoring: float, avoid_ratio_threshold: float) -> pd.DataFrame:
    from .helpers import detect_legal_type
    if "brand_norm" not in details.columns:
        details = details.copy()
        details["brand_norm"] = details["brand"].fillna("").astype(str).str.strip().str.lower()
    else:
        details = details.copy()
        details["brand_norm"] = details["brand_norm"].fillna("").astype(str)
    details = details[details["brand_norm"] != ""].copy()

    agent_small = agent[["brand_norm","bucket","confidence","green_count","avoid_count","unknown_count"]].copy() if not agent.empty else None
    if agent_small is not None:
        agent_small = agent_small.rename(columns={
            "bucket":"agent_bucket",
            "confidence":"agent_confidence",
            "green_count":"agent_green",
            "avoid_count":"agent_avoid",
            "unknown_count":"agent_unknown",
        })

    def agg(df: pd.DataFrame) -> Dict:
        total = len(df)
        greens = int((df["verdict"] == "GREEN").sum())
        avoids = int((df["verdict"] == "AVOID").sum())
        unknowns = int(total - greens - avoids)
        has_any_red = avoids > 0

        flows = [f for f in df["user_flow"].dropna().unique().tolist() if f]
        top_cat = top_category_from_flow(flows[0]) if flows else None
        clothing = any(is_clothing_category(f) for f in flows)

        country_series = df["country_of_origin"].dropna().astype(str).str.strip()
        countries = sorted(country_series.unique().tolist())
        country_counts = country_series.value_counts()
        dominant_country = country_counts.idxmax() if not country_counts.empty else None

        sellers_series = df["seller_legal"].dropna().astype(str).str.strip()
        freq: Dict[str,int] = {}
        for s in sellers_series:
            if s:
                freq[s] = freq.get(s,0)+1
        dominant_seller = max(freq, key=freq.get) if freq else None
        dominant_legal_type = detect_legal_type(dominant_seller)

        products = [p for p in df["product_url"].dropna().unique().tolist() if p]

        unknown_ratio = unknowns / total if total else 1.0
        avoids_ratio = avoids / total if total else 0.0

        auto_reason = None
        if clothing:
            auto_reason = "Категория «Одежда»."
        elif dominant_legal_type == "IP":
            auto_reason = "Доминирующее юрлицо — ИП."
        elif dominant_country and dominant_country.strip() and dominant_country.strip().lower() not in {"россия","рф","russia","russian federation","российская федерация"}:
            auto_reason = f"Доминирующая страна производства — {dominant_country} (не Россия)."

        agent_row = None
        agent_bucket = None
        if agent_small is not None and df.name in set(agent_small["brand_norm"]):
            agent_row = agent_small[agent_small["brand_norm"] == df.name].iloc[0]
            agent_bucket = agent_row["agent_bucket"]

        if auto_reason:
            bucket = "avoid"
        elif agent_bucket in {"green","monitoring","avoid"}:
            bucket = agent_bucket
        else:
            if avoids_ratio >= avoid_ratio_threshold:
                bucket = "avoid"
            elif has_any_red:
                bucket = "monitoring"
            elif unknown_ratio >= unknown_ratio_monitoring:
                bucket = "monitoring"
            elif greens == total and avoids == 0:
                bucket = "green"
            else:
                bucket = "monitoring"

        brand_display = (
            df["brand"].dropna().astype(str).str.strip().value_counts().idxmax()
            if not df["brand"].dropna().empty else "—"
        )

        out = {
            "brand": brand_display,
            "brand_norm": df.name,
            "total": total,
            "greens": greens,
            "avoids": avoids,
            "unknowns": unknowns,
            "unknown_ratio": round(unknown_ratio, 3),
            "has_any_red": has_any_red,
            "countries": countries,
            "dominant_country": dominant_country,
            "dominant_seller": dominant_seller,
            "dominant_legal_type": dominant_legal_type,
            "example_flows": flows[:5],
            "example_products": products[:5],
            "top_category": top_cat,
            "is_clothing": clothing,
            "bucket": bucket,
            "auto_avoid_reason": auto_reason,
            "agent_bucket": None, "agent_confidence": None, "agent_green": None, "agent_avoid": None, "agent_unknown": None,
        }
        if agent_row is not None:
            out.update({
                "agent_bucket": agent_row["agent_bucket"],
                "agent_confidence": agent_row["agent_confidence"],
                "agent_green": int(agent_row["agent_green"]),
                "agent_avoid": int(agent_row["agent_avoid"]),
                "agent_unknown": int(agent_row["agent_unknown"]),
            })
        return out

    grouped = details.groupby("brand_norm", dropna=False).apply(agg, include_groups=False).tolist()
    cols = [
        "brand","brand_norm","bucket","auto_avoid_reason","top_category","is_clothing",
        "total","greens","avoids","unknowns","unknown_ratio","has_any_red",
        "countries","dominant_country","dominant_seller","dominant_legal_type",
        "example_flows","example_products",
        "agent_bucket","agent_confidence","agent_green","agent_avoid","agent_unknown",
    ]
    return pd.DataFrame(grouped)[cols]
