import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
from ta.volatility import BollingerBands
from ta.trend import EMAIndicator

# પેજ સેટઅપ
st.set_page_config(page_title="F&O Next-Day Hero-Zero Scanner", layout="wide")

st.title("📊 Next-Day Hero-Zero & Breakout Scanner (Sensex & F&O Stocks)")
st.markdown("""
**નોંધ:** આ ટૂલ એક્સપાયરીના 1 દિવસ અગાઉ (3:15 PM પછી) બજારના ડેટાનું વિશ્લેષણ કરીને 
સંભવિત **Volatility Squeeze** અને **Breakout** સેટઅપ શોધે છે. આ માત્ર શૈક્ષણિક હેતુ માટે છે.
""")

# સ્કેન કરવા માટેના સિમ્બોલ્સ (Sensex અને મુખ્ય F&O સ્ટોક્સ)
SYMBOLS = {
    "SENSEX": "^BSESN",
    "RELIANCE": "RELIANCE.NS",
    "HDFCBANK": "HDFCBANK.NS",
    "ICICIBANK": "ICICIBANK.NS",
    "INFY": "INFY.NS",
    "TCS": "TCS.NS",
    "SBIN": "SBIN.NS",
    "TATAMOTORS": "TATAMOTORS.NS",
    "BAJFINANCE": "BAJFINANCE.NS",
    "AXISBANK": "AXISBANK.NS"
}

def analyze_stock(name, ticker):
    try:
        # છેલ્લા 60 દિવસનો ડેટા ડાઉનલોડ કરો
        df = yf.download(ticker, period="60d", interval="1d", progress=False)
        if df.empty or len(df) < 25:
            return None
        
        # Multi-index columns હોય તો સરળ બનાવો
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)

        close = df['Close']
        high = df['High']
        low = df['Low']
        volume = df['Volume']

        # 1. Bollinger Bands (Volatility Squeeze માપવા માટે)
        bb = BollingerBands(close=close, window=20, window_dev=2)
        df['bb_width'] = (bb.bollinger_hband() - bb.bollinger_lband()) / bb.bollinger_mavg()
        
        # 2. 20 EMA (ટ્રેન્ડ નક્કી કરવા માટે)
        ema20 = EMAIndicator(close=close, window=20).ema_indicator()
        
        # 3. આજની રેન્જ (Daily Range %)
        df['daily_range'] = (high - low) / low * 100

        latest = df.iloc[-1]
        prev = df.iloc[-2]
        
        current_price = round(float(latest['Close']), 2)
        ema_val = round(float(ema20.iloc[-1]), 2)
        bb_w = float(latest['bb_width'])
        avg_bb_w = float(df['bb_width'].tail(20).mean())
        
        # Squeeze શરત: જો આજની Bollinger Band પહોળાઈ સરેરાશ કરતા ઓછી હોય (મોટી મૂવની તૈયારી)
        is_squeeze = bb_w < (avg_bb_w * 0.85)
        
        # સિગ્નલ લોજિક
        signal = "NO SETUP (રાહ જુઓ)"
        strike_hint = "-"
        reason = "સામાન્ય વોલેટિલિટી"

        if is_squeeze:
            if current_price > ema_val and current_price > float(prev['High']):
                signal = "🟢 POTENTIAL CALL (BUY CE)"
                strike_hint = f"ATM અથવા 1 Step OTM Call (~{round(current_price, -1)})"
                reason = "Volatility Squeeze + 20 EMA ઉપર બ્રેકઆઉટ"
            elif current_price < ema_val and current_price < float(prev['Low']):
                signal = "🔴 POTENTIAL PUT (BUY PE)"
                strike_hint = f"ATM અથવા 1 Step OTM Put (~{round(current_price, -1)})"
                reason = "Volatility Squeeze + 20 EMA નીચે બ્રેકડાઉન"
            else:
                signal = "🟡 WATCHLIST (બ્રેકઆઉટની નજીક)"
                strike_hint = "કાલે સવારે 9:30 પછી હાઈ/લો તૂટે ત્યારે"
                reason = "સાંકડી રેન્જ (Tight Squeeze) - કાલે મોટી મૂવ શક્ય"

        return {
            "Stock / Index": name,
            "Current Price": current_price,
            "20 EMA": ema_val,
            "Squeeze Status": "હા (Tight Range)" if is_squeeze else "ના",
            "Next-Day Signal": signal,
            "Suggested Strike Area": strike_hint,
            "Technical Reason": reason
        }
    except Exception as e:
        return None

# બટન અને સ્કેનિંગ પ્રક્રિયા
if st.button("🔍 Scan Market for Tomorrow's Setups"):
    with st.spinner("બજારનો ડેટા સ્કેન થઈ રહ્યો છે..."):
        results = []
        for name, ticker in SYMBOLS.items():
            res = analyze_stock(name, ticker)
            if res:
                results.append(res)
        
        if results:
            res_df = pd.DataFrame(results)
            st.subheader("📋 સ્કેનિંગ રિઝલ્ટ (1-Day Advance Setup)")
            st.dataframe(res_df, use_container_width=True)
        else:
            st.error("ડેટા મેળવવામાં ભૂલ આવી. ઇન્ટરનેટ કનેક્શન તપાસો.")

st.markdown("---")
st.subheader("🛡️ Hero-Zero ટ્રેડિંગ માટેના સુવર્ણ નિયમો:")
st.markdown("""
1. **મૂડીનું જોખમ (Position Sizing):** Hero-Zero ટ્રેડમાં તમારા કુલ કેપિટલના **1% થી 2% થી વધુ** ક્યારેય ન લગાવો, કારણ કે આમાં સ્ટોપ-લોસ હિટ થવાની કે પ્રીમિયમ શૂન્ય થવાની શક્યતા 70% હોય છે.
2. **સમય (Timing):** જો તમે 1 દિવસ પહેલા (3:25 PM પર) પોઝિશન લો છો, તો બીજા દિવસે સવારે 9:15 થી 10:15 ની વચ્ચે જો 50% થી 100% નફો દેખાય તો તરત બુક કરી લો.
3. **કન્ફર્મેશન:** `WATCHLIST` માં આવેલા સ્ટોક્સમાં આગળના દિવસે (1 દિવસ પહેલા) ટ્રેડ ન લેવો, પરંતુ બીજા દિવસે સવારે 15-મિનિટની કેન્ડલનો High કે Low તૂટે ત્યારબાદ જ એન્ટ્રી લેવી.
""")