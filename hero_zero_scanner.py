import math
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf
from ta.trend import EMAIndicator
from ta.volatility import BollingerBands

st.set_page_config(page_title="F&O Next-Day Hero-Zero & Hedging Scanner", layout="wide")

st.title("📊 Next-Day Hero-Zero, Option Selling & F&O Scanner")
st.markdown("""
**નોંધ:** આ ટૂલ ટેકનિકલ ડેટા (Bollinger Band Squeeze, 20 EMA, અને Previous High/Low) તથા તમારા 
**Capital, Risk %, અને Lot Size** મુજબ **Option Buy**, **Option Sell/Hedge**, અને **Futures** ની વિગતો બતાવે છે. 
આ માત્ર શૈક્ષણિક/એનાલિસિસ હેતુ માટે છે; Option Selling માં Margin અને Hedge ના નિયમો ખાસ તપાસવા.
""")

# --- SIDEBAR: CAPITAL, RISK % & LOT SIZE SETTINGS ---
st.sidebar.header("💼 Risk & Lot Size Calculator")
capital = st.sidebar.number_input("કુલ મૂડી (Total Capital ₹)", min_value=5000, max_value=100000000, value=100000, step=5000)
risk_pct = st.sidebar.slider("પ્રતિ ટ્રેડ મહત્તમ જોખમ (Risk %)", min_value=0.5, max_value=10.0, value=2.0, step=0.5)
hero_zero_premium = st.sidebar.number_input("Option Buy પ્રીમિયમ (₹)", min_value=1.0, max_value=500.0, value=20.0, step=1.0)
spread_risk_pts = st.sidebar.number_input("Option Sell/Hedge અંદાજિત જોખમ Points", min_value=1.0, max_value=1000.0, value=40.0, step=5.0)
fut_sl_points = st.sidebar.number_input("Futures માટે SL Points", min_value=1.0, max_value=2000.0, value=50.0, step=5.0)

max_risk_amt = round(capital * (risk_pct / 100.0), 2)
st.sidebar.success(f"**મહત્તમ રિસ્ક રકમ (1 ટ્રેડ):** ₹{max_risk_amt:,.2f}")

st.sidebar.markdown("---")
st.sidebar.subheader("📦 Lot Size (જરૂર મુજબ બદલી શકાય)")

DEFAULT_SYMBOLS = {
    "SENSEX": {"ticker": "^BSESN", "step": 100, "lot": 20},
    "RELIANCE": {"ticker": "RELIANCE.NS", "step": 20, "lot": 250},
    "HDFCBANK": {"ticker": "HDFCBANK.NS", "step": 10, "lot": 550},
    "ICICIBANK": {"ticker": "ICICIBANK.NS", "step": 20, "lot": 700},
    "INFY": {"ticker": "INFY.NS", "step": 20, "lot": 400},
    "TCS": {"ticker": "TCS.NS", "step": 20, "lot": 175},
    "SBIN": {"ticker": "SBIN.NS", "step": 10, "lot": 750},
    "TATAMOTORS": {"ticker": "TATAMOTORS.NS", "step": 10, "lot": 550},
    "BAJFINANCE": {"ticker": "BAJFINANCE.NS", "step": 20, "lot": 125},
    "AXISBANK": {"ticker": "AXISBANK.NS", "step": 10, "lot": 625},
}

SYMBOLS = {}
for name, info in DEFAULT_SYMBOLS.items():
    custom_lot = st.sidebar.number_input(
        f"{name} Lot Size", min_value=1, max_value=10000, value=info["lot"], step=1, key=f"lot_{name}"
    )
    SYMBOLS[name] = {"ticker": info["ticker"], "step": info["step"], "lot": custom_lot}

def round_to_strike(price, step):
    return int(round(price / step) * step)

def calc_lots(max_risk, risk_per_unit, lot_size):
    risk_per_lot = risk_per_unit * lot_size
    if risk_per_lot <= 0:
        return 0, 0, 0.0
    lots = int(math.floor(max_risk / risk_per_lot))
    qty = lots * lot_size
    used_risk = round(lots * risk_per_lot, 2)
    return lots, qty, used_risk

def analyze_stock(name, info, max_risk, opt_prem, spread_pts, fut_pts):
    ticker = info["ticker"]
    step = info["step"]
    lot_size = info["lot"]
    try:
        df = yf.download(ticker, period="60d", interval="1d", progress=False)
        if df.empty or len(df) < 25:
            return None

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        close = df["Close"]

        bb = BollingerBands(close=close, window=20, window_dev=2)
        df["bb_width"] = (bb.bollinger_hband() - bb.bollinger_lband()) / bb.bollinger_mavg()
        ema20 = EMAIndicator(close=close, window=20).ema_indicator()

        latest = df.iloc[-1]
        prev = df.iloc[-2]

        current_price = round(float(latest["Close"]), 2)
        ema_val = round(float(ema20.iloc[-1]), 2)
        prev_high = round(float(prev["High"]), 2)
        prev_low = round(float(prev["Low"]), 2)

        bb_w = float(latest["bb_width"])
        avg_bb_w = float(df["bb_width"].tail(20).mean())
        is_squeeze = bb_w < (avg_bb_w * 0.90)

        atm_strike = round_to_strike(current_price, step)
        otm1_ce = atm_strike + step
        otm2_ce = atm_strike + (2 * step)
        otm1_pe = atm_strike - step
        otm2_pe = atm_strike - (2 * step)

        buy_lots, buy_qty, buy_risk = calc_lots(max_risk, opt_prem, lot_size)
        sell_lots, sell_qty, sell_risk = calc_lots(max_risk, spread_pts, lot_size)
        fut_lots, fut_qty, fut_risk = calc_lots(max_risk, fut_pts, lot_size)

        if current_price > ema_val and (current_price > prev_high or is_squeeze):
            signal = "🟢 BULLISH SETUP"
            option_buy = f"BUY {atm_strike} CE / {otm1_ce} CE | {buy_lots} Lots ({buy_qty}) | Risk ₹{buy_risk}"
            option_sell_hedge = f"SELL {otm1_pe} PE + BUY {otm2_pe} PE | {sell_lots} Lots ({sell_qty}) | Risk ₹{sell_risk}"
            future_detail = f"FUT BUY @ ~{current_price} | {fut_lots} Lots ({fut_qty}) | Risk ₹{fut_risk}"
            sl_val = round(min(ema_val, prev_low), 2)
            tgt_val = round(current_price + (current_price - sl_val) * 1.5, 2)
            sl_target = f"Spot SL: {sl_val} | Tgt: {tgt_val}"

        elif current_price < ema_val and (current_price < prev_low or is_squeeze):
            signal = "🔴 BEARISH SETUP"
            option_buy = f"BUY {atm_strike} PE / {otm1_pe} PE | {buy_lots} Lots ({buy_qty}) | Risk ₹{buy_risk}"
            option_sell_hedge = f"SELL {otm1_ce} CE + BUY {otm2_ce} CE | {sell_lots} Lots ({sell_qty}) | Risk ₹{sell_risk}"
            future_detail = f"FUT SELL @ ~{current_price} | {fut_lots} Lots ({fut_qty}) | Risk ₹{fut_risk}"
            sl_val = round(max(ema_val, prev_high), 2)
            tgt_val = round(current_price - (sl_val - current_price) * 1.5, 2)
            sl_target = f"Spot SL: {sl_val} | Tgt: {tgt_val}"

        else:
            signal = "🟡 WATCHLIST / RANGE"
            option_buy = f">{prev_high}: BUY {otm1_ce} CE | <{prev_low}: BUY {otm1_pe} PE (Max {buy_lots} Lots)"
            option_sell_hedge = f"Range Hedge: SELL {otm1_ce} CE & {otm1_pe} PE (Hedge: BUY {otm2_ce} CE & {otm2_pe} PE) | Max {sell_lots} Lots"
            future_detail = f">{prev_high}: FUT BUY | <{prev_low}: FUT SELL (Max {fut_lots} Lots)"
            sl_target = f"High: {prev_high} / Low: {prev_low}"

        return {
            "Stock / Index": name,
            "CMP": current_price,
            "Lot Size": lot_size,
            "20 EMA": ema_val,
            "Squeeze": "હા" if is_squeeze else "ના",
            "Signal": signal,
            "Option Buy & Lots": option_buy,
            "Option Sell/Hedge & Lots": option_sell_hedge,
            "Future & Lots": future_detail,
            "Spot SL & Target": sl_target,
        }
    except Exception:
        return None

if st.button("🔍 Scan Market for Tomorrow's Setups"):
    with st.spinner("બજારનો ડેટા અને Lot ગણતરી તૈયાર થઈ રહી છે..."):
        results = []
        for name, info in SYMBOLS.items():
            res = analyze_stock(name, info, max_risk_amt, hero_zero_premium, spread_risk_pts, fut_sl_points)
            if res:
                results.append(res)

        if results:
            res_df = pd.DataFrame(results)
            st.subheader("📋 સ્કેનિંગ રિઝલ્ટ (Option Buy, Option Sell/Hedge, Future & Lots)")
            st.dataframe(res_df, use_container_width=True)
        else:
            st.error("ડેટા મેળવવામાં ભૂલ આવી. થોડીવાર પછી પ્રયત્ન કરો.")
        import requests
        import streamlit as st
            try:
    ip_info = requests.get("https://api.ipify.org?format=json", timeout=5).json()
    st.caption(f"Current Server Outbound IPv4: {ip_info.get('ip')}")
except Exception:
    st.caption("IPv4 મેળવી શકાયું નથી")
