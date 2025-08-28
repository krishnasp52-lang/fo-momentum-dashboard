# app.py
# =============================
# Enhanced Live F&O Momentum Dashboard
# - Tracks F&O stocks with institutional-style buildup signals
# - Aligns with NIFTY50 and sector indices
# - Fetches near-month Futures data: LTP, % change, OI, OI change
# - Computes blended momentum score (Price % + OI % + Volume %)
# - Classifies signals: Long/Short Buildup, Short Covering, Long Unwinding
# - Sector indices panel to view market alignment
# - Auto-refresh enabled for intraday tracking
#
# Usage:
#   pip install streamlit pandas numpy requests plotly
#   streamlit run app.py

import time
import math
from datetime import datetime

import pandas as pd
import numpy as np
import requests
import streamlit as st

# ------------------ NSE session helpers ------------------
NSE_BASE = "https://www.nseindia.com"
HEADERS = {
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36",
    "accept": "*/*",
    "accept-language": "en-US,en;q=0.9",
    "cache-control": "no-cache",
    "pragma": "no-cache",
    "referer": "https://www.nseindia.com/",
}

@st.cache_data(ttl=60)
def nse_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(NSE_BASE, timeout=10)
    return s

def get_json(session, url, params=None, retries=3, sleep=0.6):
    for i in range(retries):
        try:
            r = session.get(url, params=params, timeout=10)
            if r.status_code == 200:
                return r.json()
        except Exception:
            pass
        time.sleep(sleep * (i + 1))
    raise RuntimeError(f"Failed to fetch {url}")

# ------------------ Data fetchers ------------------
@st.cache_data(ttl=120)
def fetch_nifty50_constituents():
    s = nse_session()
    url = f"{NSE_BASE}/api/equity-stockIndices"
    data = get_json(s, url, params={"index": "NIFTY 50"})
    rows = data.get("data", [])
    df = pd.DataFrame(rows)
    df = df[df["symbol"].notna()]
    symbols = sorted(df["symbol"].unique().tolist())
    return symbols, df[["symbol", "open", "dayHigh", "dayLow", "lastPrice", "pChange"]]

@st.cache_data(ttl=60)
def fetch_all_indices():
    s = nse_session()
    url = f"{NSE_BASE}/api/allIndices"
    data = get_json(s, url)
    df = pd.DataFrame(data.get("data", []))
    keep = [
        "NIFTY 50", "NIFTY BANK", "NIFTY IT", "NIFTY AUTO", "NIFTY FMCG",
        "NIFTY PHARMA", "NIFTY METAL", "NIFTY REALTY", "NIFTY ENERGY",
        "NIFTY OIL & GAS", "NIFTY HEALTHCARE INDEX", "NIFTY PSU BANK",
        "NIFTY PRIVATE BANK", "NIFTY CONSUMER DURABLES", "NIFTY MEDIA"
    ]
    df = df[df["indexName"].isin(keep)].copy()
    df.rename(columns={"indexName": "index", "percentChange": "pct"}, inplace=True)
    return df[["index", "last", "open", "high", "low", "pct"]].sort_values("index")

# ------------------ Futures snapshot ------------------
@st.cache_data(ttl=15)
def fetch_futures_snapshot(symbol: str):
    s = nse_session()
    url = f"{NSE_BASE}/api/quote-derivative"
    try:
        data = get_json(s, url, params={"symbol": symbol})
        records = data.get("stocks") or []
        futs = [rec for rec in records if rec.get("instrumentType") == "FUTSTK"]
        if futs:
            futs.sort(key=lambda x: x.get("expiryDate"))
            fut = futs[0]
            return {
                "symbol": symbol,
                "fut_ltp": fut.get("lastPrice"),
                "fut_chg_pct": fut.get("pChange"),
                "fut_oi": fut.get("openInterest"),
                "fut_oi_chg": fut.get("changeinOpenInterest"),
            }
    except Exception:
        pass
    return {"symbol": symbol, "fut_ltp": np.nan, "fut_chg_pct": np.nan, "fut_oi": np.nan, "fut_oi_chg": np.nan}

# ------------------ Classification ------------------
def classify_buildup(pct, oi_chg):
    if pd.isna(pct) or pd.isna(oi_chg):
        return "NA"
    if pct > 0 and oi_chg > 0:
        return "Long Buildup"
    if pct < 0 and oi_chg > 0:
        return "Short Buildup"
    if pct > 0 and oi_chg < 0:
        return "Short Covering"
    if pct < 0 and oi_chg < 0:
        return "Long Unwinding"
    return "Neutral"

def momentum_score(row, vol_pctile):
    comps = []
    for val in (row.get("fut_chg_pct"), row.get("fut_oi_chg")):
        if pd.isna(val):
            comps.append(0.0)
        else:
            comps.append(0.5 + 0.5 * math.tanh(float(val) / 5.0))
    comps.append(vol_pctile)
    return round(sum(comps), 3)

# ------------------ Streamlit UI ------------------
st.set_page_config(page_title="Live F&O Momentum (NSE)", layout="wide")
st.title("📊 Live F&O Momentum — Institutional Signals")
st.caption("Intraday Price + OI + Volume momentum aligned with NIFTY50 & sector indices.")

# Layout
left, right = st.columns([2, 3])
with left:
    try:
        idx_df = fetch_all_indices()
        st.subheader("Index Snapshot")
        st.dataframe(idx_df.set_index("index"), height=420)
        n50_chg = float(idx_df[idx_df["index"] == "NIFTY 50"]["pct"].iloc[0]) if (idx_df["index"] == "NIFTY 50").any() else np.nan
    except Exception:
        st.warning("Could not load indices.")
        n50_chg = np.nan

with right:
    st.subheader("Universe")
    universe_choice = st.radio("Select Universe", ["NIFTY50", "Custom"], horizontal=True)
    if universe_choice == "Custom":
        custom_txt = st.text_area("Enter symbols (comma separated):")
        symbols = [s.strip().upper() for s in custom_txt.split(",") if s.strip()]
        if not symbols:
            st.info("Using NIFTY50 until custom list provided.")
            symbols, _ = fetch_nifty50_constituents()
    else:
        symbols, _ = fetch_nifty50_constituents()

    st.write(f"Tracking **{len(symbols)}** symbols")

# Sidebar Controls
st.sidebar.header("Filters")
min_score = st.sidebar.slider("Min Momentum Score", 0.0, 3.0, 1.6, 0.1)
min_vol_pctile = st.sidebar.slider("Min Volume Percentile", 0.0, 1.0, 0.6, 0.05)
show_only = st.sidebar.multiselect("Signals", ["Long Buildup", "Short Buildup", "Short Covering", "Long Unwinding"], default=["Long Buildup", "Short Buildup"])
refresh_secs = st.sidebar.slider("Auto-refresh seconds", 5, 60, 15, 5)

# Fetch Data
rows = [fetch_futures_snapshot(sym) for sym in symbols]
raw = pd.DataFrame(rows)
raw["proxy_volume"] = raw["fut_oi"].astype(float)
vol_series = raw["proxy_volume"].astype(float)
raw["vol_pctile"] = vol_series.rank(pct=True).fillna(0.0)
raw["signal"] = [classify_buildup(p, o) for p, o in zip(raw["fut_chg_pct"].astype(float), raw["fut_oi_chg"].astype(float))]
raw["score"] = [momentum_score(row, vp) for row, vp in zip(raw.to_dict("records"), raw["vol_pctile"])]
raw["align_nifty50"] = np.where((~np.isnan(n50_chg)) & ((raw["fut_chg_pct"] >= 0) == (n50_chg >= 0)), True, False)

# Filtered
flt = raw[(raw["score"] >= min_score) & (raw["vol_pctile"] >= min_vol_pctile)]
if show_only:
    flt = flt[flt["signal"].isin(show_only)]

# Display Results
st.markdown("### 🔎 Strong Momentum Setups")
if flt.empty:
    st.info("No setups match filters. Adjust thresholds or wait for next refresh.")
else:
    show_cols = ["symbol", "signal", "score", "fut_ltp", "fut_chg_pct", "fut_oi", "fut_oi_chg", "vol_pctile", "align_nifty50"]
    st.dataframe(flt[show_cols].sort_values(["score", "vol_pctile"], ascending=False).reset_index(drop=True), use_container_width=True, height=480)

st.markdown("---")
st.markdown("#### Sector Indices Trend")
try:
    st.dataframe(fetch_all_indices().set_index("index"), height=420)
except Exception:
    st.warning("Could not refresh sector indices.")

# Auto-refresh
st.markdown(f"<script>setTimeout(function(){{window.location.reload();}}, {int(refresh_secs)*1000});</script>", unsafe_allow_html=True)
st.caption("Note: NSE endpoints can lag/limit. For broker-grade live data, integrate your broker API.")
