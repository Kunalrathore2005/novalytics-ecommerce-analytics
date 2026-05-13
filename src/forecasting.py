"""src/forecasting.py — timeout-safe forecasting with full fallback chain."""
from __future__ import annotations
import logging, warnings
from concurrent.futures import ThreadPoolExecutor, TimeoutError as _FuturesTimeout
from typing import List, Optional, Tuple
import numpy as np
import pandas as pd

logging.getLogger("prophet").setLevel(logging.ERROR)
logging.getLogger("cmdstanpy").setLevel(logging.ERROR)
warnings.filterwarnings("ignore")

_PROPHET_TIMEOUT: int = 45
_PROPHET_MAX_ROWS: int = 730


def _cap_series(ts: pd.DataFrame) -> pd.DataFrame:
    return ts.tail(_PROPHET_MAX_ROWS).reset_index(drop=True) if len(ts) > _PROPHET_MAX_ROWS else ts


def _prepare(ts: pd.DataFrame) -> Optional[pd.DataFrame]:
    if ts is None or ts.empty: return None
    if "date" not in ts.columns or "revenue" not in ts.columns: return None
    df = ts[["date","revenue"]].copy()
    df["date"]    = pd.to_datetime(df["date"], errors="coerce")
    df["revenue"] = pd.to_numeric(df["revenue"], errors="coerce")
    df = df.dropna().sort_values("date").reset_index(drop=True)
    df = df.groupby("date", as_index=False)["revenue"].sum()
    return df if len(df) >= 4 else None


def _result_df(dates, yhat, yhat_lower, yhat_upper) -> pd.DataFrame:
    return pd.DataFrame({"ds":dates,"yhat":yhat.clip(min=0),"yhat_lower":yhat_lower.clip(min=0),"yhat_upper":yhat_upper.clip(min=0)})


def _prophet_worker(df_p, periods, yearly):
    from prophet import Prophet
    m = Prophet(daily_seasonality=False, weekly_seasonality=True, yearly_seasonality=yearly, uncertainty_samples=50)
    m.fit(df_p, iter=300)
    future = m.make_future_dataframe(periods=periods)
    fc = m.predict(future)
    return fc[["ds","yhat","yhat_lower","yhat_upper"]]


def _try_prophet(df, periods) -> Tuple[Optional[pd.DataFrame], str]:
    try:
        import prophet
    except ImportError:
        return None, "Prophet not installed."
    df_c = _cap_series(df)
    if len(df_c) < 10: return None, "Not enough data for Prophet."
    df_p = df_c.rename(columns={"date":"ds","revenue":"y"})
    yearly = len(df_c) >= 300
    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(_prophet_worker, df_p, periods, yearly)
            try:
                return fut.result(timeout=_PROPHET_TIMEOUT), "prophet"
            except _FuturesTimeout:
                fut.cancel()
                return None, f"Prophet timed out after {_PROPHET_TIMEOUT}s."
            except Exception as e:
                return None, f"Prophet error: {e}"
    except Exception as e:
        return None, f"Prophet setup error: {e}"


def _try_xgboost(df, periods) -> Tuple[Optional[pd.DataFrame], str]:
    try:
        from xgboost import XGBRegressor
    except ImportError:
        return None, "XGBoost not installed."
    if len(df) < 10: return None, "Not enough data for XGBoost."
    try:
        df = df.copy()
        df["t"]     = (df["date"]-df["date"].min()).dt.days.astype(int)
        df["dow"]   = df["date"].dt.dayofweek
        df["month"] = df["date"].dt.month
        df["week"]  = df["date"].dt.isocalendar().week.astype(int)
        feat_cols   = ["t","dow","month","week"]
        model = XGBRegressor(n_estimators=150, max_depth=4, learning_rate=0.08, verbosity=0, n_jobs=1)
        model.fit(df[feat_cols].values, df["revenue"].values)
        last_date    = df["date"].max()
        future_dates = pd.date_range(last_date+pd.Timedelta(days=1), periods=periods, freq="D")
        base = int(df["t"].max())+1
        fd   = pd.DataFrame({"t":base+np.arange(periods,dtype=int),"dow":future_dates.dayofweek,"month":future_dates.month,"week":future_dates.isocalendar().week.astype(int).values})
        preds = model.predict(fd[feat_cols].values).astype(float)
        band  = np.abs(preds)*0.18
        return _result_df(future_dates, preds, preds-band, preds+band), "xgboost"
    except Exception as e:
        return None, f"XGBoost error: {e}"


def _try_linear(df, periods) -> Tuple[Optional[pd.DataFrame], str]:
    if len(df) < 4: return None, "Not enough data for linear trend."
    try:
        t      = (df["date"]-df["date"].min()).dt.days.values.astype(float)
        y      = df["revenue"].values.astype(float)
        coeffs = np.polyfit(t, y, 1)
        std_err = float(np.std(y-np.polyval(coeffs,t)))
        last_date    = df["date"].max()
        future_dates = pd.date_range(last_date+pd.Timedelta(days=1), periods=periods, freq="D")
        future_t     = float(t.max())+1.0+np.arange(periods,dtype=float)
        preds        = np.polyval(coeffs, future_t)
        return _result_df(future_dates, preds, preds-1.5*std_err, preds+1.5*std_err), "linear_trend"
    except Exception as e:
        return None, f"Linear trend error: {e}"


def forecast_revenue(ts: pd.DataFrame, periods: int = 30, method: str = "auto") -> Tuple[Optional[pd.DataFrame], str, str]:
    df = _prepare(ts)
    if df is None: return None, "none", "No usable time-series data."
    errors: List[str] = []
    if method in ("auto","prophet"):
        fc, msg = _try_prophet(df, periods)
        if fc is not None: return fc, "prophet", ""
        errors.append(msg)
        if method == "prophet":
            fc, msg = _try_linear(df, periods)
            return (fc,"linear_trend",f"Prophet unavailable. Showing linear trend.") if fc else (None,"none",msg)
    if method in ("auto","xgboost"):
        fc, msg = _try_xgboost(df, periods)
        if fc is not None: return fc, "xgboost", "; ".join(errors) if errors else ""
        errors.append(msg)
        if method == "xgboost":
            fc, msg = _try_linear(df, periods)
            return (fc,"linear_trend","XGBoost unavailable. Showing linear trend.") if fc else (None,"none",msg)
    fc, msg = _try_linear(df, periods)
    if fc is not None: return fc, "linear_trend", "; ".join(errors)
    errors.append(msg)
    return None, "none", " | ".join(errors)


def mom_growth(ts: pd.DataFrame) -> Optional[float]:
    try:
        if ts is None or ts.empty: return None
        m = ts.copy()
        m["date"]  = pd.to_datetime(m["date"], errors="coerce")
        m = m.dropna(subset=["date","revenue"])
        m["month"] = m["date"].dt.to_period("M")
        monthly    = m.groupby("month")["revenue"].sum().sort_index()
        if len(monthly) < 2: return None
        prev, curr = float(monthly.iloc[-2]), float(monthly.iloc[-1])
        return None if prev == 0 else (curr-prev)/prev*100
    except Exception:
        return None
