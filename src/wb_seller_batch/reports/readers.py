from __future__ import annotations
from typing import Dict, List, Optional
from pathlib import Path
import pandas as pd
from tqdm.auto import tqdm

from .helpers import clean_str, normalize_brand

TARGETS_DETAILS = [
    "brand","nm_id","product_url","seller_url","verdict",
    "legal_excerpt","seller_legal","user_flow","country_of_origin"
]
SYN_DETAILS = {
    "brand": {"brand","бренд","brand_name","tm","марка"},
    "nm_id": {"nm_id","nm","nmid","nm id","card_id","sku","wb_sku"},
    "product_url": {"product_url","url","card_url","ссылка","product link","wb_url"},
    "seller_url": {"seller_url","seller link","продавец ссылка","shop_url","store_url"},
    "verdict": {"verdict","bucket","корзина","решение","label"},
    "legal_excerpt": {"legal_excerpt","legal note","юридическое","комментарий юр","legal_comment"},
    "seller_legal": {"seller_legal","legal","юрлицо","ооо","ип","legal_name","company","registrant","org"},
    "user_flow": {"user_flow","flow","категория путь","категория","category_path","cat_path"},
    "country_of_origin": {"country_of_origin","country","страна","origin","made_in"},
}

TARGETS_AGENT = ["brand","bucket","confidence","green_count","avoid_count","unknown_count"]
SYN_AGENT = {
    "brand": {"brand","бренд","brand_name"},
    "bucket": {"bucket","корзина","agent_bucket","решение","status"},
    "confidence": {"confidence","уверенность","prob","score","conf"},
    "green_count": {"green_count","green","count_green","g"},
    "avoid_count": {"avoid_count","avoid","count_avoid","r","red"},
    "unknown_count": {"unknown_count","unknown","count_unknown","u","monitor","monitoring"},
}

def _normalize_cols(df: pd.DataFrame, mapping: Dict[str, set], targets: List[str]) -> pd.DataFrame:
    col_map: Dict[str, str] = {}
    for c in df.columns:
        lc = str(c).strip().lower()
        mapped = None
        for tgt, syns in mapping.items():
            if lc in syns:
                mapped = tgt; break
        col_map[c] = mapped or lc
    df = df.rename(columns=col_map)
    for t in targets:
        if t not in df.columns:
            df[t] = pd.NA
    for t in targets:
        df[t] = df[t].apply(lambda x: clean_str(x))
    return df[targets].copy()

def read_all_details(path: Path, file_id: int) -> pd.DataFrame:
    x = pd.read_excel(path, sheet_name=None, dtype=str)
    frames: List[pd.DataFrame] = []
    for sheet_name, raw in tqdm(x.items(), desc=f"Reading sheets file#{file_id} (details)", leave=False):
        if raw is None or raw.empty: continue
        df = _normalize_cols(raw, SYN_DETAILS, TARGETS_DETAILS)
        if "nm_id" in df.columns:
            df["nm_id"] = pd.to_numeric(df["nm_id"], errors="coerce").astype("Int64")
        df["__file_id"] = file_id
        df["__sheet"] = sheet_name
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=TARGETS_DETAILS + ["__file_id","__sheet"])
    return pd.concat(frames, ignore_index=True)

def read_all_agent_summary(path: Path, file_id: int) -> pd.DataFrame:
    x = pd.read_excel(path, sheet_name=None, dtype=str)
    frames: List[pd.DataFrame] = []
    for sheet_name, raw in tqdm(x.items(), desc=f"Reading sheets file#{file_id} (agent summary)", leave=False):
        if raw is None or raw.empty: continue
        df = _normalize_cols(raw, SYN_AGENT, TARGETS_AGENT)
        has_any = df[["bucket","confidence","green_count","avoid_count","unknown_count"]].notna().any(axis=None)
        if not has_any: continue
        df["brand_norm"] = df["brand"].apply(lambda s: normalize_brand(s) or "")
        for c in ["green_count","avoid_count","unknown_count"]:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0).astype(int)
        def _canon_bucket(s: Optional[str]) -> Optional[str]:
            if not s: return None
            u = s.strip().lower()
            if u in {"green","accept","принять","зеленая","зелёная"}: return "green"
            if u in {"avoid","red","избегать","красная","отклонить"}: return "avoid"
            if u in {"monitor","monitoring","unknown","желтая","жёлтая","наблюдение"}: return "monitoring"
            return None
        df["bucket"] = df["bucket"].apply(_canon_bucket)
        def _fmt_conf(v):
            if v is None or v == "": return None
            try:
                f = float(str(v).replace("%","").strip()); return f"{int(round(f))}%"
            except Exception:
                return str(v)
        df["confidence"] = df["confidence"].apply(_fmt_conf)
        df["__file_id"] = file_id
        df["__sheet"] = sheet_name
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=TARGETS_AGENT + ["brand_norm","__file_id","__sheet"])
    agg = (
        pd.concat(frames, ignore_index=True)
        .sort_index()
        .groupby("brand_norm")
        .agg({
            "brand": "last",
            "bucket": "last",
            "confidence": "last",
            "green_count": "max",
            "avoid_count": "max",
            "unknown_count": "max",
        })
        .reset_index()
    )
    return agg
