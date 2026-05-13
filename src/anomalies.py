"""src/anomalies.py"""
from __future__ import annotations
from typing import Optional
import numpy as np, pandas as pd

def detect_value_anomalies(master,contamination=0.05):
    if "_value" not in master.columns: return None
    sub=master.dropna(subset=["_value"]).copy()
    if len(sub)<20: return None
    mean=float(sub["_value"].mean()); std=float(sub["_value"].std())
    sub["_zscore"]=(sub["_value"]-mean)/(std+1e-9)
    try:
        from sklearn.ensemble import IsolationForest
        features=sub[["_value"]].values
        if "_quantity" in sub.columns:
            q=pd.to_numeric(sub["_quantity"],errors="coerce").fillna(1).values
            features=np.column_stack([features,q])
        iso=IsolationForest(contamination=contamination,random_state=42)
        sub["_anomaly"]=(iso.fit_predict(features)==-1)|(sub["_zscore"].abs()>3)
    except: sub["_anomaly"]=sub["_zscore"].abs()>3
    return sub

def detect_frequency_anomalies(master,role_map):
    if "_date" not in master.columns: return None
    try:
        daily=(master.dropna(subset=["_date"]).groupby(master["_date"].dt.date).size().reset_index().rename(columns={"_date":"date",0:"order_count"}))
        if len(daily)<10: return None
        mean=float(daily["order_count"].mean()); std=float(daily["order_count"].std())
        daily["_zscore"]=(daily["order_count"]-mean)/(std+1e-9)
        daily["_anomaly"]=daily["_zscore"].abs()>2.5
        return daily
    except: return None

def anomaly_summary(df):
    if df is None or "_anomaly" not in df.columns: return {}
    total=len(df); flagged=int(df["_anomaly"].sum()); pct=flagged/total*100 if total>0 else 0
    s={"total_records":total,"anomalies_found":flagged,"anomaly_rate_pct":round(pct,2)}
    if "_value" in df.columns:
        av=df.loc[df["_anomaly"],"_value"]
        if not av.empty: s["avg_anomaly_value"]=round(float(av.mean()),2); s["max_anomaly_value"]=round(float(av.max()),2)
    return s
