"""src/products.py"""
from __future__ import annotations
from typing import Optional
import pandas as pd

def price_distribution(master,role_map):
    price_col=role_map.get("price")
    if not price_col or price_col not in master.columns: return None
    s=pd.to_numeric(master[price_col],errors="coerce").dropna()
    return s.to_frame("price") if not s.empty else None

def category_monthly_trend(master,role_map):
    cat_col=role_map.get("category")
    if not cat_col or cat_col not in master.columns: return None
    if "_date" not in master.columns or "_value" not in master.columns: return None
    df=master.dropna(subset=[cat_col,"_date","_value"]).copy()
    df["month"]=df["_date"].dt.to_period("M").dt.to_timestamp()
    return df.groupby([cat_col,"month"])["_value"].sum().reset_index().rename(columns={cat_col:"category","_value":"revenue"})
