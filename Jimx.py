import os, urllib.request, json, asyncio, random
from news_filter import is_big_news_now
from datetime import datetime, timedelta
from threading import Thread
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
import pytz
TOKEN = os.environ.get("TOKEN")
TWELVE_KEY = os.environ.get("TWELVE_KEY")
IQ_EMAIL = os.environ.get("IQ_EMAIL")
IQ_PASSWORD = os.environ.get("IQ_PASSWORD")
IQ_API = None
LAST_IQ_OK = False
web_app = Flask(__name__)

@web_app.route("/")
def home():
    return "Jimx Bot is alive"

def keep_alive():
    port = int(os.environ.get("PORT", 10000))
    web_app.run(host="0.0.0.0", port=port)

def get_iq_api():
    global IQ_API
    if IQ_API is not None:
        return IQ_API
    try:
        from iqoptionapi.stable_api import IQ_Option
        api = IQ_Option(IQ_EMAIL, IQ_PASSWORD)
        ok, reason = api.connect()
        if not ok:
            print("IQ login failed:", reason)
            return None
        api.change_balance("PRACTICE")
        IQ_API = api
        print("IQ login ok")
        return IQ_API
    except Exception as e:
        print("IQ login error:", e)
        return None
LAST_OTC = False
def fetch_otc_candles(symbol):
    try:
        base = symbol.replace("=X", "").replace("-", "")
        if base in ["SOLUSD", "ETHUSD"]:
            return None
        api = get_iq_api()
        if not api:
            return None
        candles = api.get_candles(base + "-OTC", 300, 200, int(datetime.now().timestamp()))
        if not candles or len(candles) < 60:
            print("OTC no candle:", base)
            return None
        last_time = candles[-1].get("to", candles[-1].get("from", 0))
        if datetime.now().timestamp() - last_time > 900:
            print("OTC stale:", base)
            return None
        opens = [c["open"] for c in candles]
        closes = [c["close"] for c in candles]
        highs = [c["max"] for c in candles]
        lows = [c["min"] for c in candles]
        volumes = [c.get("volume", 0) or 0 for c in candles]
        print("OTC MODE:", base, len(candles), "candles")
        return opens, closes, highs, lows, volumes
    except Exception as e:
        print("OTC fetch error:", symbol, e)
        return None

REFERRAL_LINK = "https://affiliate.iqoption.net/redir/?aff=834495&aff_model=revenue&afftrack="
ADMIN_ID = 8614781262
verified_users = set()
pending_users = {}
auto_users = set()
LAST_PAIR = None
LAGOS = pytz.timezone('Africa/Lagos')
LOSS_STREAK = 0
BLOCK_UNTIL = None
app_web = Flask(__name__)
@app_web.route('/')
def home():
    return "JimX is running!"
def run_web():
    port = int(os.environ.get("PORT", 10000))
    app_web.run(host="0.0.0.0", port=port)
Thread(target=run_web, daemon=True).start()
def ema_calc(prices, span):
    if not prices:
        return 0
    k = 2/(span+1)
    e = prices[0]
    for p in prices[1:]:
        e = p*k + e*(1-k)
    return e
def get_rsi(prices, period=14):
    gains = []
    losses = []
    for i in range(1, len(prices)):
        diff = prices[i]-prices[i-1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    if len(gains) < period:
        return 50
    avg_gain = sum(gains[-period:])/period
    avg_loss = sum(losses[-period:])/period
    if avg_loss == 0:
        return 100
    rs = avg_gain/avg_loss
    return 100-(100/(1+rs))
def get_strength(count):
    if count >= 44:
        return 98
    elif count >= 42:
        return 96
    elif count >= 41:
        return 92
    else:
        return 0
def is_blocked():
    global BLOCK_UNTIL
    if BLOCK_UNTIL is None:
        return False
    if datetime.now(LAGOS) < BLOCK_UNTIL:
        return True
    BLOCK_UNTIL = None
    return False
def confirm_td(symbol, closes):
    try:
        clean = symbol.replace("=X", "").replace("-USD", "").replace("^", "")
        td_symbol = clean[:3] + "/" + clean[3:] if len(clean) == 6 and clean.isalpha() else clean
        url = f"https://api.twelvedata.com/time_series?symbol={td_symbol}&interval=5min&outputsize=10&apikey={TWELVE_KEY}"
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        td_data = json.loads(urllib.request.urlopen(req, timeout=10).read())
        if "values" not in td_data:
            raise Exception(td_data.get("message", "No TD data"))
        td_closes = [float(x["close"]) for x in reversed(td_data["values"])]
        td_ok = (closes[-1] > closes[-5]) == (td_closes[-1] > td_closes[-5])
        print("TD_CONFIRM", symbol, td_ok, flush=True)
    except Exception as e:
        print("TD_FAIL", symbol, e, flush=True)
        td_ok = False
    globals()["LAST_TD_OK"] = td_ok
    return td_ok

def _analyze_inner(symbol):
    
    url = "https://query1.finance.yahoo.com/v8/finance/chart/"+symbol+"?range=1d&interval=5m"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    data = json.loads(urllib.request.urlopen(req, timeout=10).read())
    q = data["chart"]["result"][0]["indicators"]["quote"][0]
    closes = [c for c in q["close"] if c is not None]
    highs = [c for c in q["high"] if c is not None]
    lows = [c for c in q["low"] if c is not None]
    volumes = [c for c in q["volume"] if c is not None]
    opens = [c for c in q["open"] if c is not None]
    ts = data["chart"]["result"][0].get("timestamp") or []
    if len(closes) < 50 or (ts and datetime.now().timestamp() - ts[-1] > 900):
        otc = fetch_otc_candles(symbol)
        if otc:
            opens, closes, highs, lows, volumes = otc
            print("OTC MODE:", symbol, flush=True)
                # 2nd source: TwelveData confirmation
    td_ok = False
    if False:
        clean = symbol.replace("=X", "").replace("-USD", "USD").replace("^", "")
        td_symbol = clean[:3] + "/" + clean[3:] if len(clean) == 6 and clean.isalpha() else clean
        td_url = f"https://api.twelvedata.com/time_series?symbol={td_symbol}&interval=5min&outputsize=10&apikey={TWELVE_KEY}"
        td_data = json.loads(urllib.request.urlopen(td_url, timeout=10).read())
        if "values" not in td_data:
            raise Exception(td_data.get("message", "No TD data"))
        td_closes = [float(x["close"]) for x in reversed(td_data["values"])]
        td_ok = (closes[-1] > closes[-5]) == (td_closes[-1] > td_closes[-5])
        print("TD_OK", symbol, td_symbol, td_ok)
    else:
        pass
        td_ok = False
    globals()["LAST_TD_OK"] = td_ok
    iq_ok = False
    try:
        api = get_iq_api() if not globals().get("IQ_TRIED") or IQ_API else None
        globals()["IQ_TRIED"] = True
        if api:
            base_symbol = symbol.replace("=X", "").replace("/", "").replace("^", "").replace("-", "")
            iq_candles = None
            for iq_symbol in [base_symbol, base_symbol + "-OTC"]:
                iq_candles = api.get_candles(iq_symbol, 60, 2, api.get_server_timestamp())
                if iq_candles and len(iq_candles) >= 2:
                    print("IQ_OK", iq_symbol)
                    if (closes[-1] > closes[-2]) == (iq_candles[-1]["close"] > iq_candles[-2]["close"]):
                        iq_ok = True
                        break
            if iq_candles and len(iq_candles) >= 2 and not iq_ok:
                globals()["LAST_IQ_OK"] = iq_ok
                
    except Exception as e:
        print("IQ check error:", e)
    globals()["LAST_IQ_OK"] = iq_ok
    if len(closes) < 50:
        return None
    buy = 0
    sell = 0
    last = closes[-1]
    if ema_calc(closes, 9) > ema_calc(closes, 21):
        buy += 1
    else:
        sell += 1
    sma50 = sum(closes[-50:])/50
    if last > sma50:
        buy += 1
    else:
        sell += 1
    rsi = get_rsi(closes, 14)
    if 50 <= rsi <= 68:
        buy += 1
    elif 32 <= rsi < 50:
        sell += 1
    elif rsi > 68:
        sell += 1
    else:
        buy += 1
    if ema_calc(closes, 12)-ema_calc(closes, 26) > 0:
        buy += 1
    else:
        sell += 1
    lo = min(lows[-14:])
    hi = max(highs[-14:])
    st = 100*(last-lo)/(hi-lo) if hi != lo else 50
    if st > 50:
        buy += 1
    else:
        sell += 1
    wr = 100*(hi-last)/(hi-lo) if hi != lo else 50
    if wr < 50:
        buy += 1
    else:
        sell += 1
    sma10 = sum(closes[-10:])/10
    std10 = (sum([(c-sma10)**2 for c in closes[-10:]])/10)**0.5
    if last <= sma10-2*std10:
        buy += 1
    elif last >= sma10+2*std10:
        sell += 1
    else:
        if last > sma10:
            buy += 1
        else:
            sell += 1
    cci = (last-sma10)/(0.015*std10) if std10 != 0 else 0
    if cci < -100:
        buy += 1
    elif cci > 100:
        sell += 1
    else:
        if last > sma10:
            buy += 1
        else:
            sell += 1
    if last > closes[-2]:
        buy += 1
    else:
        sell += 1
    vol_avg = sum(volumes[-10:])/10 if volumes else 0
    vol_now = volumes[-1] if volumes else 0
    if vol_now > vol_avg:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1

    total_vol = sum(volumes) if volumes else 1
    vwap = sum([c*v for c, v in zip(closes, volumes)])/total_vol if total_vol else last
    if last > vwap:
        buy += 1
    else:
        sell += 1
    support = min(lows[-20:])
    if abs(last-support)/last*100 < 0.05:
        buy += 1
    else:
        if last > support:
            buy += 1
        else:
            sell += 1
    resistance = max(highs[-20:])
    if abs(last-resistance)/last*100 < 0.05:
        sell += 1
    else:
        if last < resistance:
            sell += 1
        else:
            buy += 1
    if last > closes[-14]:
        buy += 1
    else:
        sell += 1
    if last > min(lows[-5:]):
        buy += 1
    else:
        sell += 1
    if last > closes[-26]:
        buy += 1
    else:
        sell += 1
    roc = (last-closes[-12])/closes[-12]*100
    if roc > 0:
        buy += 1
    else:
        sell += 1
    if vol_now > vol_avg and last > closes[-2]:
        buy += 1
    elif vol_now > vol_avg and last < closes[-2]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    obv = 0
    for i in range(1, min(10, len(closes))):
        if closes[-i] > closes[-i-1]:
            obv += volumes[-i] if i < len(volumes) else 0
        else:
            obv -= volumes[-i] if i < len(volumes) else 0
    if obv > 0:
        buy += 1
    else:
        sell += 1
    atr = sum([highs[i]-lows[i] for i in range(max(0, len(highs)-14), len(highs))])/14 if len(highs) >= 14 else 0
    if atr > 0 and last > closes[-2]:
        buy += 1
    elif atr > 0 and last < closes[-2]:
        sell += 1
    else:
        buy += 1
    if last >= max(highs[-20:]):
        buy += 1
    elif last <= min(lows[-20:]):
        sell += 1
    else:
        if last > sum(closes[-20:])/20:
            buy += 1
        else:
            sell += 1
    if closes[-1] > closes[-2] > closes[-3]:
        buy += 1
    elif closes[-1] < closes[-2] < closes[-3]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1

    if closes[-1] > closes[-2] and closes[-2] < closes[-3]:
        buy += 1
    elif closes[-1] < closes[-2] and closes[-2] > closes[-3]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    if last > closes[-5]:
        buy += 1
    else:
        sell += 1
    avg20 = sum(closes[-20:])/20
    if last > avg20:
        buy += 1
    else:
        sell += 1
    mid = (max(highs[-20:])+min(lows[-20:]))/2
    if last > mid:
        buy += 1
    else:
        sell += 1
    sma200 = sum(closes[-200:])/200 if len(closes) >= 200 else sma50
    if last > sma200:
        buy += 1
    else:
        sell += 1
    if ema_calc(closes, 50) > ema_calc(closes, 200):
        buy += 1
    else:
        sell += 1
    if rsi > 50 and last > closes[-5]:
        buy += 1
    elif rsi < 50 and last < closes[-5]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    macd1 = ema_calc(closes, 12)-ema_calc(closes, 26)
    macd2 = ema_calc(closes, 6)-ema_calc(closes, 13)
    if macd1 > 0 and macd2 > 0:
        buy += 1
    elif macd1 < 0 and macd2 < 0:
        sell += 1
    else:
        if macd1 > 0:
            buy += 1
        else:
            sell += 1
    if st > 50 and rsi > 50:
        buy += 1
    elif st < 50 and rsi < 50:
        sell += 1
    else:
        if st > 50:
            buy += 1
        else:
            sell += 1
    body = abs(closes[-1]-closes[-2])
    avg_body = sum([abs(closes[i]-closes[i-1]) for i in range(max(1, len(closes)-10), len(closes))])/10
    if body > avg_body and last > closes[-2]:
        buy += 1
    elif body > avg_body and last < closes[-2]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1

    tr_list = []
    for i in range(max(1, len(closes)-15), len(closes)):
        tr_list.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
    atr14 = sum(tr_list)/len(tr_list) if tr_list else 0
    plus_dm = 0
    minus_dm = 0
    for i in range(max(1, len(closes)-14), len(closes)):
        up = highs[i]-highs[i-1]
        dn = lows[i-1]-lows[i]
        if up > dn and up > 0:
            plus_dm += up
        if dn > up and dn > 0:
            minus_dm += dn
    if atr14 != 0:
        plus_di = 100*(plus_dm/14)/atr14
        minus_di = 100*(minus_dm/14)/atr14
        dx = 100*abs(plus_di-minus_di)/(plus_di+minus_di) if (plus_di+minus_di) != 0 else 0
    else:
        plus_di = 0
        minus_di = 0
        dx = 0
    adx = dx
    if adx > 30 and plus_di > minus_di:
        buy += 1
    elif adx > 30 and minus_di > plus_di:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    if closes[-1] > closes[-2] > closes[-3]:
        sar = min(lows[-3:])
        if last > sar:
            buy += 1
        else:
            sell += 1
    elif closes[-1] < closes[-2] < closes[-3]:
        sar = max(highs[-3:])
        if last < sar:
            sell += 1
        else:
            buy += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    atr10 = sum([highs[i]-lows[i] for i in range(max(0, len(highs)-10), len(highs))])/10 if len(highs) >= 10 else atr
    hl2 = (highs[-1]+lows[-1])/2
    upper = hl2+3*atr10
    lower = hl2-3*atr10
    if last > lower and closes[-2] <= hl2:
        buy += 1
    elif last < upper and closes[-2] >= hl2:
        sell += 1
    else:
        if last > hl2:
            buy += 1
        else:
            sell += 1

    tenkan = (max(highs[-9:])+min(lows[-9:]))/2
    kijun = (max(highs[-26:])+min(lows[-26:]))/2
    senkou_a = (tenkan+kijun)/2
    senkou_b = (max(highs[-52:])+min(lows[-52:]))/2 if len(highs) >= 52 else senkou_a
    cloud_top = max(senkou_a, senkou_b)
    cloud_bottom = min(senkou_a, senkou_b)
    if last > cloud_top and tenkan > kijun:
        buy += 1
    elif last < cloud_bottom and tenkan < kijun:
        sell += 1
    else:
        if last > cloud_top:
            buy += 1
        else:
            sell += 1
    ema20 = ema_calc(closes, 20)
    kelt_up = ema20+1.5*atr14
    kelt_dn = ema20-1.5*atr14
    if last > kelt_up:
        sell += 1
    elif last < kelt_dn:
        buy += 1
    else:
        if last > ema20:
            buy += 1
        else:
            sell += 1
    tp_list = [(highs[i]+lows[i]+closes[i])/3 for i in range(max(0, len(closes)-15), len(closes))]
    pos_flow = 0
    neg_flow = 0
    for i in range(1, len(tp_list)):
         vol=volumes[-len(tp_list)+i] if      len(volumes)>= len(tp_list) else 0
         mf = tp_list[i] * vol

    ema13 = ema_calc(closes, 13)
    bull = highs[-1]-ema13
    bear = lows[-1]-ema13
    if bull > 0 and bear > 0:
        buy += 1
    elif bull < 0 and bear < 0:
        sell += 1
    else:
        if bull > abs(bear):
            buy += 1
        else:
            sell += 1
    ph = max(highs[-20:])
    pl = min(lows[-20:])
    pc = closes[-20] if len(closes) >= 20 else closes[0]
    pivot = (ph+pl+pc)/3
    if last > pivot:
        buy += 1
    else:
        sell += 1
    fib_hi = max(highs[-20:])
    fib_lo = min(lows[-20:])
    fib618 = fib_hi-0.618*(fib_hi-fib_lo)
    if last > fib618:
        buy += 1
    else:
        sell += 1
    last_hi_idx = 0
    last_lo_idx = 0
    for i in range(max(0, len(highs)-14), len(highs)):
        if highs[i] == max(highs[-14:]):
            last_hi_idx = i
        if lows[i] == min(lows[-14:]):
            last_lo_idx = i
    aroon_up = ((14-(len(highs)-1-last_hi_idx))/14)*100
    aroon_dn = ((14-(len(lows)-1-last_lo_idx))/14)*100
    if aroon_up > 70 and aroon_up > aroon_dn:
        buy += 1
    elif aroon_dn > 70 and aroon_dn > aroon_up:
        sell += 1
    else:
        if aroon_up > aroon_dn:
            buy += 1
        else:
            sell += 1
    cmf_num = 0
    cmf_den = 0
    for i in range(max(0, len(closes)-20), len(closes)):
        rng = highs[i]-lows[i] if highs[i] != lows[i] else 1
        mfm = ((closes[i]-lows[i])-(highs[i]-closes[i]))/rng
        cmf_num += mfm*(volumes[i] if i < len(volumes) else 0)
        cmf_den += volumes[i] if i < len(volumes) else 0
    cmf = cmf_num/cmf_den if cmf_den != 0 else 0
    if cmf > 0:
        buy += 1
    else:
        sell += 1

    ad_val = 0
    for i in range(max(0, len(closes)-10), len(closes)):
        rng = highs[i]-lows[i] if highs[i] != lows[i] else 1
        clv = ((closes[i]-lows[i])-(highs[i]-closes[i]))/rng
        ad_val += clv*(volumes[i] if i < len(volumes) else 0)
    if ad_val > 0:
        buy += 1
    else:
        sell += 1
    if len(highs) >= 5:
        if highs[-3] > highs[-4] and highs[-3] > highs[-2] and highs[-3] > highs[-5] and highs[-3] > highs[-1]:
            sell += 1
        elif lows[-3] < lows[-4] and lows[-3] < lows[-2] and lows[-3] < lows[-5] and lows[-3] < lows[-1]:
            buy += 1
        else:
            if last > closes[-2]:
                buy += 1
            else:
                sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    swing_hi = max(highs[-10:])
    swing_lo = min(lows[-10:])
    if last > swing_hi:
        buy += 1
    elif last < swing_lo:
        sell += 1
    else:
        if last > (swing_hi+swing_lo)/2:
            buy += 1
        else:
            sell += 1
    up_sum = 0
    dn_sum = 0
    for i in range(max(1, len(closes)-14), len(closes)):
        d = closes[i]-closes[i-1]
        if d > 0:
            up_sum += d
        else:
            dn_sum += -d
    cmo = 100*(up_sum-dn_sum)/(up_sum+dn_sum) if (up_sum+dn_sum) != 0 else 0
    if cmo > 0:
        buy += 1
    else:
        sell += 1
    print("SCORE", symbol, buy, sell, adx, vol_now, vol_avg, flush=True)
    if adx < 30:
        return None
    if vol_now > 0 and vol_now < vol_avg:
        return None
    if last != 0 and (atr/last*100) > 0.35:
        return None
    max_count = max(buy, sell)
    strength = get_strength(max_count)
    if strength < 92:
        return None
    if opens and len(opens) >= 1:
        o = opens[-1]
        h = highs[-1]
        l = lows[-1]
        c = closes[-1]
        rng = h-l if h != l else 0
        if rng > 0:
            upper_wick = h-max(o, c)
            lower_wick = min(o, c)-l
            if max(upper_wick, lower_wick)/rng > 0.6:
                return None
        if buy >= 41 or sell >= 41:
            confirm_td(symbol, closes)
    if buy >= 41 and buy >= sell:
        return ("UP", "BUY", strength)
    elif sell >= 41 and sell > buy:
        return ("DOWN", "SELL", strength)
    else:
        return None

def analyze_pair(symbol):
    try:
        return _analyze_inner(symbol)
    except:
        return None
def build_signal_msg(pair_name, trend, direction, strength):
    now = datetime.now(LAGOS)
    entry = now+timedelta(minutes=2)
    entry = entry.replace(second=0, microsecond=0)
    l1 = entry+timedelta(minutes=2)
    l2 = entry+timedelta(minutes=4)
    l3 = entry+timedelta(minutes=6)
    direction_display = "BUY" if direction == "BUY" else "SELL"
    if strength >= 98:
        advice = "Trade Advice: BIG (Level 1-3) - Filtered"
    elif strength >= 96:
        advice = "Trade Advice: HIGH (Level 1-2) - Filtered"
    else:
        advice = "Trade Advice: NORMAL (Level 1-2) - Filtered"
    msg = "JIMX PREMIUM SIGNAL\n\n"+trend+" "+pair_name+" (Blitz - Live / OTC)\nExpiry: 2 Minutes\nEntry Time: "+entry.strftime('%I:%M %p')+"\nDirection: "+direction_display+"\nSignal Strength: "+str(strength)+"%\n"+advice+"\n\nMartingale Levels:\nLevel 1 -> "+l1.strftime('%I:%M %p')+"\nLevel 2 -> "+l2.strftime('%I:%M %p')+"\nLevel 3 -> "+l3.strftime('%I:%M %p')
       
    globals()["LAST_TD_OK"], globals()["LAST_IQ_OK"] = globals().get("SIGNAL_OK", {}).get(pair_name, (globals().get("LAST_TD_OK"), globals().get("LAST_IQ_OK")))
    return msg + "\n" + ("✅✅✅" if globals().get("LAST_TD_OK") and globals().get("LAST_IQ_OK") else "✅✅" if globals().get("LAST_TD_OK") or globals().get("LAST_IQ_OK") else "✅")
async def find_strong_signal():
    global LAST_PAIR
    is_news, _ = is_big_news_now()
    if is_news:
        return None
    pairs_map = {"EUR/JPY": "EURJPY=X", "USD/JPY": "USDJPY=X", "GBP/JPY": "GBPJPY=X", "NZD/USD": "NZDUSD=X", "AUD/USD": "AUDUSD=X", "CAD/CHF": "CADCHF=X", "SOL/USD": "SOL-USD", "ETH/USD": "ETH-USD", "EUR/USD": "EURUSD=X", "GBP/USD": "GBPUSD=X","USD/CAD": "USDCAD=X", "EUR/GBP": "EURGBP=X"}
    items = list(pairs_map.items())
    random.shuffle(items)
    results = []
    for pair_name, symbol in items:
        print("SCAN", pair_name, symbol, flush=True)
        res = await asyncio.to_thread(analyze_pair, symbol)
        print("RESULT", pair_name, res, flush=True)
        if res is None:
            continue
        results.append((pair_name, res))
        globals().setdefault("SIGNAL_OK", {})[pair_name] = (globals().get("LAST_TD_OK", False), globals().get("LAST_IQ_OK", False))
    if not results:
        return None
    results.sort(key=lambda x: x[1][2], reverse=True)
    for pair_name, res in results:
        if pair_name != LAST_PAIR:
            LAST_PAIR = pair_name
            return pair_name, res
    LAST_PAIR = results[0][0]
    return results[0]

async def auto_loop(app):
    await asyncio.sleep(10)
    while True:
        try:
            if len(auto_users) > 0:
                if is_blocked():
                    await asyncio.sleep(60)
                    continue
                found = await find_strong_signal()
                if found:
                    pair_name, (trend, direction, strength) = found
                    msg = build_signal_msg(pair_name, trend, direction, strength)
                    for uid in list(auto_users):
                        try:
                            await app.bot.send_message(chat_id=uid, text="AUTOMATIC SIGNAL:\n\n"+msg)
                        except:
                            pass
                    await asyncio.sleep(300)
                else:
                    await asyncio.sleep(300)
            else:
                await asyncio.sleep(30)
                except Exception as e:
            print("auto_loop error:", e)
            await asyncio.sleep(60)
                    
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Welcome to JimX IQ Signals!\n\nHow to get access:\n1. /create_account - Create your account using my link\n2. /verify YOUR_IQ_ID - Submit your IQ ID for verification\n3. Wait for admin approval\n4. /signal - Receive your signal\n5. /auto - Turn automatic signals ON/OFF\n\nNew: /win - Reset loss streak\n/loss - Record a loss (2 losses = 30min block)\n\nType /help to see all commands.")
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("/start - Start the bot\n/create_account - Get your registration link\n/verify 12345678 - Submit your IQ ID\n/signal - Get a signal (VIP only - 88%+ only)\n/auto - Turn automatic signals ON/OFF (VIP only)\n/status - Check your status\n/win - You won, reset loss streak\n/loss - You lost, record loss\n\nAdmin only:\n/approve TELEGRAM_ID\n/reject TELEGRAM_ID")
async def create_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Create your account here:\n"+REFERRAL_LINK+"\n\nAfter registration, please send:\n/verify YOUR_IQ_ID")

async def verify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id in verified_users:
        await update.message.reply_text("You are already verified. Please send /signal")
        return
    if not context.args:
        await update.message.reply_text("Please send it like this: /verify 12345678")
        return
    iq_id = context.args[0]
    pending_users[user_id] = iq_id
    await update.message.reply_text("Your IQ ID "+iq_id+" has been submitted for verification. Please send /status to check your status.")
    try:
        await context.bot.send_message(chat_id=ADMIN_ID, text="New verification request. Telegram ID: "+str(user_id)+" IQ ID: "+iq_id)
    except:
        pass
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    auto_txt = "ON" if user_id in auto_users else "OFF"
    if user_id in verified_users:
        await update.message.reply_text("You are a VIP member. Automatic signals: "+auto_txt+"\nLoss streak: "+str(LOSS_STREAK)+"\nFilters: ON - Only 88%+ signals\nPlease send /signal or /auto")
    elif user_id in pending_users:
        await update.message.reply_text("Your verification is still pending. Please wait for approval.")
    else:
        await update.message.reply_text("You have not verified yet. Please send /verify YOUR_IQ_ID")
async def win_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global LOSS_STREAK, BLOCK_UNTIL
    LOSS_STREAK = 0
    BLOCK_UNTIL = None
    await update.message.reply_text("Nice! Loss streak reset to 0. You are good to continue. Remember: trade only 88%+ signals.")
async def loss_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    global LOSS_STREAK, BLOCK_UNTIL
    LOSS_STREAK += 1
    if LOSS_STREAK >= 2:
        BLOCK_UNTIL = datetime.now(LAGOS)+timedelta(minutes=30)
        await update.message.reply_text("2 losses in a row. I don block signals for 30 minutes make you rest. No trade now. After 30 mins, block go clear. Send /win if you win to reset.")
    else:
        await update.message.reply_text("Recorded: Loss streak = "+str(LOSS_STREAK)+"/2. One more loss and I go block signals for 30 mins. Take small break, trade only 88%+ next time.")

async def auto_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id != ADMIN_ID and user_id not in verified_users:
        await update.message.reply_text("Automatic signals are for VIP members only. Please complete your verification first by sending /verify.")
        return
    if user_id in auto_users:
        auto_users.remove(user_id)
        await update.message.reply_text("Automatic signals are now OFF for you.")
    else:
        auto_users.add(user_id)
        await update.message.reply_text("Automatic signals are now ON for you.")
async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Only the admin can perform this action.")
        return
    if not context.args:
        await update.message.reply_text("Please send: /approve TELEGRAM_ID")
        return
    target = int(context.args[0])
    if target in pending_users:
        del pending_users[target]
        verified_users.add(target)
        await update.message.reply_text("Approved successfully.")
        await context.bot.send_message(chat_id=target, text="Congratulations! You are now a VIP member. Please send /signal to receive a signal, or /auto to turn ON automatic signals.")
    else:
        await update.message.reply_text("That user is not on the pending list.")
async def reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("Only the admin can perform this action.")
        return
    if not context.args:
        await update.message.reply_text("Please send: /reject TELEGRAM_ID")
        return
    target = int(context.args[0])
    if target in pending_users:
        del pending_users[target]
        await update.message.reply_text("Rejected.")
        await context.bot.send_message(chat_id=target, text="Sorry, your IQ ID did not match our referral list. Please register using the correct link and try again.")
    else:
        await update.message.reply_text("That user is not on the pending list.")
async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if user_id not in verified_users:
        await update.message.reply_text("This feature is for VIP members only. Please complete your verification first by sending /verify.")
        return
    if is_blocked():
        await update.message.reply_text("You are on 30 minutes rest because of 2 losses in a row. No signal now. Rest, no revenge trade. Send /win to reset if you don rest.")
        return
    await update.message.reply_text("Analyzing Blitz market with 48 tools + 7 filters...\nPlease wait. Only 88%+ signals go pass.")
    found = await find_strong_signal()
    if found is None:
        next_check = datetime.now(LAGOS)+timedelta(minutes=5)
        await update.message.reply_text("Market Analysis Complete.\n\nNo signal passed the 7 filters.\nThis na protection, no be error. Better no trade than lose.\n\nNext automatic check: "+next_check.strftime('%I:%M %p'))
        return
    pair_name, (trend, direction, strength) = found
    msg = build_signal_msg(pair_name, trend, direction, strength)
    await update.message.reply_text(msg+"\n\nAfter trade, send /win or /loss make I track am for you.")
async def chat_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Thank you! Please send /help to see what I can do for you.")
async def on_startup(app):
    asyncio.create_task(auto_loop(app))
if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).read_timeout(60).write_timeout(60).connect_timeout(60).pool_timeout(60).post_init(on_startup).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_cmd))
    app.add_handler(CommandHandler("create_account", create_account))
    app.add_handler(CommandHandler("verify", verify))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("auto", auto_cmd))
    app.add_handler(CommandHandler("approve", approve))
    app.add_handler(CommandHandler("reject", reject))
    app.add_handler(CommandHandler("signal", signal))
app.add_handler(CommandHandler("win", win_cmd))
app.add_handler(CommandHandler("loss", loss_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_reply))
Thread(target=keep_alive, daemon=True).start()

print("JimX Final 48+7 is running...")
app.run_polling()