import ccxt
import pandas as pd
import pandas_ta as ta
import requests

# ================= ตั้งค่าข้อมูลส่วนตัว (Binance.th) =================
BINANCE_TH_API_KEY = 'ใส่_API_KEY_จาก_Binance_TH'
BINANCE_TH_SECRET = 'ใส่_SECRET_KEY_จาก_Binance_TH'
TELEGRAM_TOKEN = 'ใส่_TELEGRAM_BOT_TOKEN'
CHAT_ID = 'ใส่_CHAT_ID'

# ใน Binance TH คู่เทรดส่วนใหญ่จะเป็น THB แต่ถ้ามี PAXGBTC ให้ใส่แบบนี้
SYMBOL = 'PAXG/BTC' 
TIMEFRAME = '1d'
# ===============================================================

# การตั้งค่าเชื่อมต่อสำหรับ Binance TH
exchange = ccxt.binance({
    'apiKey': BINANCE_TH_API_KEY,
    'secret': BINANCE_TH_SECRET,
    'hostname': 'binance.th',  # สำคัญมาก: เพื่อให้ชี้มาที่เซิร์ฟเวอร์ไทย
    'enableRateLimit': True,
    'options': {
        'adjustForTimeDifference': True, # ป้องกันปัญหา Error เรื่องเวลาไม่ตรงกัน
    }
})

def send_telegram(message):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": CHAT_ID, "text": message, "parse_mode": "Markdown"}
    requests.post(url, json=payload)

def get_signal():
    # 1. ดึงข้อมูลแท่งเทียน
    bars = exchange.fetch_ohlcv(SYMBOL, timeframe=TIMEFRAME, limit=100)
    df = pd.DataFrame(bars, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
    
    # 2. คำนวณ CDC Action Zone (EMA 12, 26)
    ema12 = ta.ema(df['close'], length=12)
    ema26 = ta.ema(df['close'], length=26)
    
    curr_e12, prev_e12 = ema12.iloc[-1], ema12.iloc[-2]
    curr_e26, prev_e26 = ema26.iloc[-1], ema26.iloc[-2]
    last_price = df['close'].iloc[-1]

    # 3. เช็คสัญญาณ
    # กรณีเพิ่งเขียววันแรก (ตัดขึ้น)
    if prev_e12 <= prev_e26 and curr_e12 > curr_e26:
        return "BUY", last_price
    # กรณีเพิ่งแดงวันแรก (ตัดลง)
    elif prev_e12 >= prev_e26 and curr_e12 < curr_e26:
        return "SELL", last_price
    else:
        return "HOLD", last_price

def trade():
    try:
        signal, price = get_signal()
        print(f"Current Signal: {signal} at Price: {price}")

        if signal == "BUY":
            # --- ส่วนของการซื้อ ---
            # เช็คยอดเงิน BTC ในกระเป๋าที่เหลืออยู่
            balance = exchange.fetch_balance()
            btc_balance = balance['BTC']['free']
            
            if btc_balance > 0.0001: # เช็คขั้นต่ำ
                # คำนวณจำนวน PAXG ที่จะซื้อได้ และปัดเศษให้ตรงตามกฎตลาด
                amount = btc_balance / price
                precision_amount = exchange.amount_to_precision(SYMBOL, amount)
                
                # สั่งซื้อราคาตลาด (Market Order)
                order = exchange.create_market_buy_order(SYMBOL, precision_amount)
                send_telegram(f"🟢 *CDC BUY SIGNAL (Binance TH)*\nPair: {SYMBOL}\nPrice: {price}\nOrder ID: {order['id']}")
            else:
                send_telegram(f"⚠️ สัญญาณซื้อ {SYMBOL} มาแต่ BTC ในกระเป๋าไม่พอ")

        elif signal == "SELL":
            # --- ส่วนของการขาย ---
            balance = exchange.fetch_balance()
            paxg_balance = balance['PAXG']['free']
            
            if paxg_balance > 0:
                precision_amount = exchange.amount_to_precision(SYMBOL, paxg_balance)
                order = exchange.create_market_sell_order(SYMBOL, precision_amount)
                send_telegram(f"🔴 *CDC SELL SIGNAL (Binance TH)*\nPair: {SYMBOL}\nPrice: {price}\nOrder ID: {order['id']}")
            else:
                send_telegram(f"⚠️ สัญญาณขาย {SYMBOL} มาแต่ไม่มีเหรียญในกระเป๋า")

    except Exception as e:
        print(f"Error: {e}")
        send_telegram(f"❌ *Trading Error:* {str(e)}")

if __name__ == '__main__':
    trade()
