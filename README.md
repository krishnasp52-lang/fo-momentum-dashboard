# 📊 Live F&O Momentum Dashboard — NSE

This dashboard tracks **F&O stocks with institutional-style momentum signals**.  
It aligns price, OI, and volume with **NIFTY50** and major sector indices.

## 🚀 Quick Deploy

Click below to deploy instantly on **Streamlit Cloud**:

[![Deploy to Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://share.streamlit.io/deploy?repo=YOUR_GITHUB_USERNAME/fo-momentum-dashboard)

👉 Replace `YOUR_GITHUB_USERNAME` with your GitHub username after uploading this repo.

## ⚡ Features
- Live F&O futures snapshot (Price, %Change, OI, OI Change)
- Signals: Long Buildup, Short Buildup, Short Covering, Long Unwinding
- Sector index alignment with NIFTY50
- Momentum score combining price + OI + volume percentile
- Auto-refresh for intraday tracking

## 🛠 Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```
