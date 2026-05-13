"""src/customers.py"""
from __future__ import annotations
from typing import Dict, Optional, Tuple
import numpy as np, pandas as pd

def compute_rfm_scores(rfm):
    df=rfm.copy()
    try:
        df["R_score"]=pd.qcut(df["recency"],q=4,labels=[4,3,2,1],duplicates="drop")
        df["F_score"]=pd.qcut(df["frequency"].rank(method="first"),q=4,labels=[1,2,3,4],duplicates="drop")
        df["M_score"]=pd.qcut(df["monetary"].rank(method="first"),q=4,labels=[1,2,3,4],duplicates="drop")
    except: df["R_score"]=df["F_score"]=df["M_score"]=2
    for c in ["R_score","F_score","M_score"]: df[c]=pd.to_numeric(df[c],errors="coerce").fillna(2)
    df["rfm_score"]=df["R_score"].astype(float)+df["F_score"].astype(float)+df["M_score"].astype(float)
    return df

def _auto_name(labeled,k):
    centroids=labeled.groupby("cluster")[["R_score","F_score","M_score"]].mean()
    lm={}
    for cl,row in centroids.iterrows():
        r,f,m=row["R_score"],row["F_score"],row["M_score"]
        if r>=3.5 and f>=3.5 and m>=3.5: n="🏆 Champions"
        elif r>=3 and m>=3: n="💎 Loyal VIPs"
        elif r>=3 and f<2:  n="🆕 New / Promising"
        elif r<2 and f>=3:  n="😴 At-Risk Loyals"
        elif r<2 and f<2 and m<2: n="💀 Lost Customers"
        elif m>=3 and f<2:  n="💸 Big Spenders"
        elif (r+f+m)/3>=3:  n="⭐ Potential Loyalists"
        else:               n="😐 Needs Attention"
        lm[int(cl)]=n
    return lm

def segment_customers(rfm,k=4):
    if rfm is None or rfm.empty: return None,"No RFM data."
    try:
        from sklearn.cluster import KMeans
        from sklearn.preprocessing import StandardScaler
        df=compute_rfm_scores(rfm)
        X=StandardScaler().fit_transform(df[["R_score","F_score","M_score"]].fillna(2).values.astype(float))
        n=min(k,len(df))
        km=KMeans(n_clusters=n,random_state=42,n_init=10)
        df["cluster"]=km.fit_predict(X)
        df["segment"]=df["cluster"].map(_auto_name(df,n))
        return df,""
    except Exception as e: return None,str(e)

def cohort_retention(master,cust_col):
    if "_date" not in master.columns or cust_col not in master.columns: return None
    try:
        df=master[[cust_col,"_date"]].dropna().copy()
        df["order_month"]=df["_date"].dt.to_period("M")
        df["cohort"]=df.groupby(cust_col)["order_month"].transform("min")
        cd=(df.groupby(["cohort","order_month"]).agg(customers=(cust_col,"nunique")).reset_index())
        cd["period_number"]=cd["order_month"].astype(int)-cd["cohort"].astype(int)
        pivot=cd.pivot_table(index="cohort",columns="period_number",values="customers")
        return pivot.divide(pivot[0],axis=0)*100
    except: return None
