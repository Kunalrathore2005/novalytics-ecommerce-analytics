"""src/column_detector.py — auto-detection engine."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple
import numpy as np
import pandas as pd
from rapidfuzz import fuzz

ROLE_KEYWORDS: Dict[str, List[str]] = {
    "order_id":      ["order_id","orderid","order_number","orderno","invoice_id","invoiceno","transaction_id","txn_id","sale_id","receipt_id","booking_id","ref_id","reference"],
    "customer_id":   ["customer_id","customerid","customer_no","user_id","userid","buyer_id","client_id","account_id","shopper_id","member_id"],
    "order_date":    ["order_date","orderdate","purchase_date","created_at","order_timestamp","sale_date","transaction_date","invoice_date","date","datetime","timestamp","time","order_time"],
    "product_id":    ["product_id","productid","prod_id","sku","item_id","itemid","article_id","barcode","asin","upc","gtin","listing_id"],
    "product_name":  ["product_name","productname","item_name","title","description","product_title","item_title","name","product_desc"],
    "category":      ["category","cat","department","dept","product_category","item_category","segment","product_type","type","genre","class","product_class","subcategory"],
    "price":         ["price","unit_price","unitprice","item_price","cost","sale_price","selling_price","list_price","retail_price","amount","subtotal","line_total"],
    "quantity":      ["quantity","qty","count","num_items","item_count","units","pieces","volume","order_quantity"],
    "payment_value": ["payment_value","revenue","total","total_amount","grand_total","order_total","payment_amount","invoice_total","net_total","sales_amount","income","turnover","gmv"],
    "review_score":  ["review_score","rating","stars","score","feedback_score","review_rating","satisfaction","nps","csat","star_rating"],
    "review_text":   ["review_text","review","comment","feedback","remarks","notes","customer_review","review_comment","testimonial","opinion"],
    "city":          ["city","town","municipality","locality"],
    "state":         ["state","province","region","county"],
    "country":       ["country","nation","country_code","geo"],
    "payment_type":  ["payment_type","payment_method","pay_method","method","payment_mode","pay_type","tender"],
    "status":        ["status","order_status","fulfillment_status","shipment_status","delivery_status"],
}

FUZZY_THRESHOLD = 65
CONF_HIGH   = "High"
CONF_MEDIUM = "Medium"
CONF_LOW    = "Low"


@dataclass
class RoleDetection:
    role: str; column: str; confidence: str; score: float; reason: str
    examples: List[Any] = field(default_factory=list)


class ColumnRoleDetector:
    def __init__(self, df: pd.DataFrame):
        self.df = df
        self._col_stats: Dict[str, Dict] = {}
        self._precompute_stats()

    def _precompute_stats(self) -> None:
        for col in self.df.columns:
            try:
                s = self.df[col].dropna()
            except Exception:
                self._col_stats[col] = {}; continue
            n = len(s)
            if n == 0:
                self._col_stats[col] = {}; continue
            stat: Dict[str, Any] = {"n": n, "dtype": str(self.df[col].dtype), "nunique": s.nunique(), "nunique_ratio": s.nunique()/max(n,1), "null_ratio": self.df[col].isna().mean()}
            if pd.api.types.is_numeric_dtype(s):
                try:
                    stat.update({"is_numeric":True,"mean":float(s.mean()),"std":float(s.std()),"min":float(s.min()),"max":float(s.max()),"skew":float(s.skew()) if len(s)>2 else 0.0,"pct_integer":float((s==s.round()).mean()),"pct_under_1000":float((s<1000).mean()),"pct_under_100":float((s<100).mean())})
                except Exception:
                    stat["is_numeric"] = True
            else:
                stat["is_numeric"] = False
            if s.dtype == object:
                try: stat["avg_str_len"] = float(s.astype(str).str.len().mean())
                except: stat["avg_str_len"] = 0.0
                try:
                    parsed = pd.to_datetime(s.head(200), errors="coerce")
                    stat["datetime_parse_rate"] = float(parsed.notna().mean())
                except: stat["datetime_parse_rate"] = 0.0
            self._col_stats[col] = stat

    def _fuzzy_score(self, col_name: str, role: str) -> Tuple[float, str]:
        cleaned = re.sub(r"[^a-z0-9 ]"," ",col_name.lower()).strip()
        best, kw = 0.0, ""
        for k in ROLE_KEYWORDS[role]:
            s = fuzz.token_set_ratio(cleaned, k)/100.0
            if s > best: best, kw = s, k
        return best, kw

    def _heuristic_score(self, col: str, role: str) -> float:
        stat = self._col_stats.get(col, {})
        if not stat: return 0.0
        is_num = stat.get("is_numeric", False)
        nur = stat.get("nunique_ratio", 0)
        skew = stat.get("skew", 0)
        if role == "order_id":    return min(nur*0.8+(0.1 if stat.get("avg_str_len",0)>5 else 0),1.0)
        if role == "customer_id": return min((1-nur)*0.3+nur*0.5,1.0)
        if role == "order_date":  return stat.get("datetime_parse_rate",0)
        if role == "product_id":  return min(nur*0.6+(0.2 if not is_num else 0),1.0)
        if role == "category":
            if not is_num and nur<0.1: return 0.8
            if not is_num and nur<0.3: return 0.4
            return 0.0
        if role == "price":
            if not is_num: return 0.0
            s=0.3
            if stat.get("mean",0)>5 and stat.get("pct_under_1000",1)>0.7: s+=0.4
            if skew>0: s+=0.2
            return min(s,1.0)
        if role == "quantity":
            if not is_num: return 0.0
            s=0.0
            if stat.get("pct_integer",0)>0.9: s+=0.4
            if stat.get("pct_under_100",0)>0.9: s+=0.4
            if stat.get("mean",0)<50: s+=0.2
            return min(s,1.0)
        if role == "payment_value":
            if not is_num: return 0.0
            s=0.2
            if stat.get("mean",0)>10: s+=0.3
            if skew>0.5: s+=0.2
            if stat.get("max",0)>100: s+=0.2
            return min(s,1.0)
        if role == "review_score":
            if is_num:
                mn,mx = stat.get("min",0),stat.get("max",0)
                if 1<=mn and mx<=10: return 0.8
                if mn>=0 and mx<=5:  return 0.7
            return 0.0
        if role == "review_text":
            al = stat.get("avg_str_len",0)
            if al>40: return 0.8
            if al>20: return 0.5
            return 0.0
        if role in ("city","state","country"): return 0.5 if not is_num and nur<0.4 else 0.0
        if role in ("payment_type","status"):  return 0.7 if not is_num and nur<0.05 else 0.0
        if role == "product_name":
            al = stat.get("avg_str_len",0)
            return 0.5 if not is_num and al>10 and nur>0.05 else 0.0
        return 0.0

    def _combined_score(self, col: str, role: str) -> Tuple[float, str, str]:
        fuzz_score, best_kw = self._fuzzy_score(col, role)
        heur_score = self._heuristic_score(col, role)
        combined = fuzz_score*0.6 + heur_score*0.4
        reasons = []
        if fuzz_score >= FUZZY_THRESHOLD/100: reasons.append(f"name matches '{best_kw}' ({fuzz_score:.0%})")
        if heur_score > 0.4: reasons.append(f"data pattern matches ({heur_score:.0%})")
        if combined >= 0.70:   confidence = CONF_HIGH
        elif combined >= 0.45: confidence = CONF_MEDIUM
        else:                  confidence = CONF_LOW
        return combined, confidence, "; ".join(reasons) if reasons else "low signal"

    def detect(self) -> Dict[str, RoleDetection]:
        candidates = []
        for role in ROLE_KEYWORDS:
            for col in self.df.columns:
                score, conf, reason = self._combined_score(col, role)
                candidates.append((score, role, col, conf, reason))
        candidates.sort(reverse=True)
        assigned_cols: set = set(); assigned_roles: set = set(); final: Dict[str, RoleDetection] = {}
        for score, role, col, conf, reason in candidates:
            if role in assigned_roles or col in assigned_cols or score < 0.30: continue
            examples = [str(e) for e in self.df[col].dropna().head(3).tolist()]
            final[role] = RoleDetection(role=role, column=col, confidence=conf, score=score, reason=reason, examples=examples)
            assigned_roles.add(role); assigned_cols.add(col)
        return final

    def detect_all_scores(self) -> pd.DataFrame:
        rows = []
        for role in ROLE_KEYWORDS:
            for col in self.df.columns:
                fs, bk = self._fuzzy_score(col, role)
                hs = self._heuristic_score(col, role)
                rows.append({"role":role,"column":col,"fuzzy_score":round(fs,3),"best_keyword":bk,"heuristic_score":round(hs,3),"combined_score":round(fs*0.6+hs*0.4,3)})
        return pd.DataFrame(rows).sort_values(["role","combined_score"],ascending=[True,False])

    def to_summary_df(self, detections: Dict[str, RoleDetection]) -> pd.DataFrame:
        rows = []
        for role, det in detections.items():
            rows.append({"Role":role,"Column":det.column,"Confidence":det.confidence,"Score":f"{det.score:.2f}","Reason":det.reason,"Examples":", ".join(det.examples[:3]),"DType":self._col_stats.get(det.column,{}).get("dtype","?")})
        return pd.DataFrame(rows)
