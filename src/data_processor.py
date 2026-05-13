"""src/data_processor.py — normalised analytical views from role mapping."""
from __future__ import annotations
from typing import Dict, Optional
import pandas as pd

RoleMap = Dict[str, str]
FREQ_ALIAS_MAP = {"M":"ME","W":"W-SUN","Q":"QE","Y":"YE","A":"YE"}

def _normalize_freq(freq: str) -> str:
    return FREQ_ALIAS_MAP.get(freq.upper(), freq)

def coerce_datetime(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, errors="coerce")

def coerce_numeric(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce")

def build_master(df: pd.DataFrame, role_map: RoleMap) -> pd.DataFrame:
    out = df.copy()
    date_col = role_map.get("order_date")
    if date_col and date_col in df.columns:
        out["_date"] = coerce_datetime(df[date_col])
    value_col = role_map.get("payment_value") or role_map.get("price")
    if value_col and value_col in df.columns:
        out["_value"] = coerce_numeric(df[value_col])
    qty_col = role_map.get("quantity")
    if qty_col and qty_col in df.columns:
        out["_quantity"] = coerce_numeric(df[qty_col])
    return out

def revenue_timeseries(master: pd.DataFrame, freq: str = "D") -> Optional[pd.DataFrame]:
    if "_date" not in master.columns or "_value" not in master.columns:
        return None
    freq = _normalize_freq(freq)
    ts = (master.dropna(subset=["_date","_value"]).set_index("_date")["_value"].resample(freq).sum().reset_index().rename(columns={"_date":"date","_value":"revenue"}))
    return ts if not ts.empty else None

def build_rfm(master: pd.DataFrame, role_map: RoleMap) -> Optional[pd.DataFrame]:
    cust_col = role_map.get("customer_id")
    if not cust_col or cust_col not in master.columns: return None
    if "_date" not in master.columns or "_value" not in master.columns: return None
    sub = master.dropna(subset=[cust_col,"_date","_value"])
    if sub.empty: return None
    snapshot = sub["_date"].max() + pd.Timedelta(days=1)
    rfm = (sub.groupby(cust_col).agg(recency=("_date",lambda x:(snapshot-x.max()).days),frequency=("_date","count"),monetary=("_value","sum")).reset_index().rename(columns={cust_col:"customer_id"}))
    return rfm

def build_product_agg(master: pd.DataFrame, role_map: RoleMap) -> Optional[pd.DataFrame]:
    prod_col = role_map.get("product_id") or role_map.get("product_name")
    if not prod_col or prod_col not in master.columns: return None
    if "_value" not in master.columns: return None
    agg: Dict = {"_value":"sum"}
    if "_quantity" in master.columns: agg["_quantity"]="sum"
    score_col = role_map.get("review_score")
    if score_col and score_col in master.columns: agg[score_col]="mean"
    prod = (master.dropna(subset=[prod_col,"_value"]).groupby(prod_col).agg(agg).reset_index().rename(columns={prod_col:"product","_value":"revenue"}).sort_values("revenue",ascending=False).reset_index(drop=True))
    if "_quantity" in prod.columns: prod = prod.rename(columns={"_quantity":"quantity"})
    prod["cum_pct"] = prod["revenue"].cumsum()/prod["revenue"].sum()
    prod["abc"] = pd.cut(prod["cum_pct"],bins=[-0.001,0.8,0.95,1.001],labels=["A","B","C"])
    cat_col = role_map.get("category")
    if cat_col and cat_col in master.columns:
        cat_map = master.groupby(prod_col)[cat_col].agg(lambda x: x.value_counts().index[0] if len(x)>0 else None)
        prod = prod.merge(cat_map.rename("category"),left_on="product",right_index=True,how="left")
    return prod

def compute_kpis(master: pd.DataFrame, role_map: RoleMap) -> Dict:
    kpis: Dict = {}
    if "_value" in master.columns:
        kpis["total_revenue"]   = float(master["_value"].sum())
        kpis["avg_order_value"] = float(master["_value"].mean())
    order_col = role_map.get("order_id")
    kpis["total_orders"] = int(master[order_col].nunique()) if order_col and order_col in master.columns else len(master)
    cust_col = role_map.get("customer_id")
    if cust_col and cust_col in master.columns: kpis["total_customers"] = int(master[cust_col].nunique())
    prod_col = role_map.get("product_id") or role_map.get("product_name")
    if prod_col and prod_col in master.columns: kpis["total_products"] = int(master[prod_col].nunique())
    if "_date" in master.columns:
        kpis["date_min"] = master["_date"].min()
        kpis["date_max"] = master["_date"].max()
    return kpis

def category_breakdown(master: pd.DataFrame, role_map: RoleMap) -> Optional[pd.DataFrame]:
    cat_col = role_map.get("category")
    if not cat_col or cat_col not in master.columns: return None
    if "_value" not in master.columns: return None
    cb = (master.dropna(subset=[cat_col,"_value"]).groupby(cat_col)["_value"].agg(["sum","count"]).reset_index().rename(columns={"sum":"revenue","count":"orders",cat_col:"category"}).sort_values("revenue",ascending=False))
    cb["revenue_pct"] = cb["revenue"]/cb["revenue"].sum()*100
    return cb

def filter_by_date(master: pd.DataFrame, start=None, end=None) -> pd.DataFrame:
    if "_date" not in master.columns: return master
    m = master.copy()
    if start: m = m[m["_date"].dt.date >= start]
    if end:   m = m[m["_date"].dt.date <= end]
    return m
