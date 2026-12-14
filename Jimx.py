import os, urllib.request, json, asyncio, random
from datetime import datetime, timedelta
from threading import Thread
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
import pytz
TOKEN = os.environ.get("TOKEN")
REFERRAL_LINK = "https://affiliate.iqoption.net/redir/?aff=834495&aff_model=revenue&afftrack="
ADMIN_ID = 8614781262
verified_users = set()
pending_users = {}
auto_users = set()
LAST_AUTO_SIGNAL = None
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
    if not prices: return 0
    k = 2/(span+1)
    e = prices[0]
    for p in prices[1:]:
        e = p*k + e*(1-k)
    return e
def get_rsi(prices, period=14):
    gains=[]
    losses=[]
    for i in range(1, len(prices)):
        diff=prices[i]-prices[i-1]
        gains.append(max(diff,0))
        losses.append(max(-diff,0))
    if len(gains)<period: return 50
    avg_gain=sum(gains[-period:])/period
    avg_loss=sum(losses[-period:])/period
    if avg_loss==0: return 100
    rs=avg_gain/avg_loss
    return 100-(100/(1+rs))
def get_strength(count):
    if count >= 43: return 98
    if count >= 39: return 96
    if count >= 35: return 94
    if count >= 31: return 88
    if count >= 24: return 86
    return 0
def is_blocked():
    global BLOCK_UNTIL
    if BLOCK_UNTIL is None: return False
    if datetime.now(LAGOS) < BLOCK_UNTIL: return True
    BLOCK_UNTIL = None
    return False
def _analyze_inner(symbol):
    url="https://query1.finance.yahoo.com/v8/finance/chart/"+symbol+"?range=1d&interval=1m"
    req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    data=json.loads(urllib.request.urlopen(req, timeout=10).read())
    q=data["chart"]["result"][0]["indicators"]["quote"][0]
    closes=[c for c in q["close"] if c is not None]
    highs=[c for c in q["high"] if c is not None]
    lows=[c for c in q["low"] if c is not None]
    volumes=[c for c in q["volume"] if c is not None]
    if len(closes)<50: return None
    buy=0
    sell=0
    last=closes[-1]
    if ema_calc(closes,9)>ema_calc(closes,21): buy+=1
    else: sell+=1
    sma50=sum(closes[-50:])/50
    if last>sma50: buy+=1
    else: sell+=1
    rsi=get_rsi(closes,14)
    if 50<=rsi<=68: buy+=1
    elif 32<=rsi<50: sell+=1
    elif rsi>68: sell+=1
    else: buy+=1
    if ema_calc(closes,12)-ema_calc(closes,26)>0: buy+=1
    else: sell+=1
    lo=min(lows[-14:]); hi=max(highs[-14:])
    st=100*(last-lo)/(hi-lo) if hi!=lo else 50
    if st>50: buy+=1
    else: sell+=1
    wr=100*(hi-last)/(hi-lo) if hi!=lo else 50
    if wr<50: buy+=1
    else: sell+=1
    sma10=sum(closes[-10:])/10
    std10=(sum([(c-sma10)**2 for c in closes[-10:]])/10)**0.5
    if last<=sma10-2*std10: buy+=1
    elif last>=sma10+2*std10: sell+=1
    else:
        if last>sma10: buy+=1
        else: sell+=1
    cci=(last-sma10)/(0.015*std10) if std10!=0 else 0
    if cci<-100: buy+=1
    elif cci>100: sell+=1
    else:
        if last>sma10: buy+=1
        else: sell+=1
    if last>closes[-2]: buy+=1
    else: sell+=1
    vol_avg=sum(volumes[-10:])/10 if volumes else 0
    vol_now=volumes[-1] if volumes else 0
    if vol_now>vol_avg:
        if last>closes[-2]: buy+=1
        else: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    total_vol=sum(volumes) if volumes else 1
    vwap=sum([c*v for c,v in zip(closes,volumes)])/total_vol if total_vol else last
    if last>vwap: buy+=1
    else: sell+=1
    support=min(lows[-20:])
    if abs(last-support)/last*100<0.05: buy+=1
    else:
        if last>support: buy+=1
        else: sell+=1
    resistance=max(highs[-20:])
    if abs(last-resistance)/last*100<0.05: sell+=1
    else:
        if last<resistance: sell+=1
        else: buy+=1
    if last>closes[-14]: buy+=1
    else: sell+=1
    if last>min(lows[-5:]): buy+=1
    else: sell+=1
    if last>closes[-26]: buy+=1
    else: sell+=1
    roc=(last-closes[-12])/closes[-12]*100
    if roc>0: buy+=1
    else: sell+=1
    if vol_now>vol_avg and last>closes[-2]: buy+=1
    elif vol_now>vol_avg and last<closes[-2]: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    obv=0
    for i in range(1, min(10, len(closes))):
        if closes[-i]>closes[-i-1]: obv+=volumes[-i] if i<len(volumes) else 0
        else: obv-=volumes[-i] if i<len(volumes) else 0
    if obv>0: buy+=1
    else: sell+=1
    atr=sum([highs[i]-lows[i] for i in range(max(0,len(highs)-14),len(highs))])/14 if len(highs)>=14 else 0
    if atr>0 and last>closes[-2]: buy+=1
    elif atr>0 and last<closes[-2]: sell+=1
    else: buy+=1
    if last>=max(highs[-20:]): buy+=1
    elif last<=min(lows[-20:]): sell+=1
    else:
        if last>sum(closes[-20:])/20: buy+=1
        else: sell+=1
    if closes[-1]>closes[-2]>closes[-3]: buy+=1
    elif closes[-1]<closes[-2]<closes[-3]: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    if closes[-1]>closes[-2] and closes[-2]<closes[-3]: buy+=1
    elif closes[-1]<closes[-2] and closes[-2]>closes[-3]: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    if last>closes[-5]: buy+=1
    else: sell+=1
    avg20=sum(closes[-20:])/20
    if last>avg20: buy+=1
    else: sell+=1
    mid=(max(highs[-20:])+min(lows[-20:]))/2
    if last>mid: buy+=1
    else: sell+=1
    sma200=sum(closes[-200:])/200 if len(closes)>=200 else sma50
    if last>sma200: buy+=1
    else: sell+=1
    if ema_calc(closes,50)>ema_calc(closes,200): buy+=1
    else: sell+=1
    if rsi>50 and last>closes[-5]: buy+=1
    elif rsi<50 and last<closes[-5]: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    macd1=ema_calc(closes,12)-ema_calc(closes,26)
    macd2=ema_calc(closes,6)-ema_calc(closes,13)
    if macd1>0 and macd2>0: buy+=1
    elif macd1<0 and macd2<0: sell+=1
    else:
        if macd1>0: buy+=1
        else: sell+=1
    if st>50 and rsi>50: buy+=1
    elif st<50 and rsi<50: sell+=1
    else:
        if st>50: buy+=1
        else: sell+=1
    body=abs(closes[-1]-closes[-2])
    avg_body=sum([abs(closes[i]-closes[i-1]) for i in range(max(1,len(closes)-10),len(closes))])/10
    if body>avg_body and last>closes[-2]: buy+=1
    elif body>avg_body and last<closes[-2]: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    # --- 33 ADX ---
    tr_list=[]
    for i in range(max(1,len(closes)-15),len(closes)):
        tr_list.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
    atr14=sum(tr_list)/len(tr_list) if tr_list else 0
    plus_dm=0; minus_dm=0
    for i in range(max(1,len(closes)-14),len(closes)):
        up=highs[i]-highs[i-1]; dn=lows[i-1]-lows[i]
        if up>dn and up>0: plus_dm+=up
        if dn>up and dn>0: minus_dm+=dn
    if atr14!=0:
        plus_di=100*(plus_dm/14)/atr14; minus_di=100*(minus_dm/14)/atr14
        dx=100*abs(plus_di-minus_di)/(plus_di+minus_di) if (plus_di+minus_di)!=0 else 0
    else:
        plus_di=0; minus_di=0; dx=0
    adx=dx
    if adx>25 and plus_di>minus_di: buy+=1
    elif adx>25 and minus_di>plus_di: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    # --- 34 Parabolic SAR ---
    if closes[-1]>closes[-2]>closes[-3]:
        sar=min(lows[-3:])
        if last>sar: buy+=1
        else: sell+=1
    elif closes[-1]<closes[-2]<closes[-3]:
        sar=max(highs[-3:])
        if last<sar: sell+=1
        else: buy+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    # --- 35 Supertrend ---
    atr10=sum([highs[i]-lows[i] for i in range(max(0,len(highs)-10),len(highs))])/10 if len(highs)>=10 else atr
    hl2=(highs[-1]+lows[-1])/2
    upper=hl2+3*atr10; lower=hl2-3*atr10
    if last>lower and closes[-2]<=hl2: buy+=1
    elif last<upper and closes[-2]>=hl2: sell+=1
    else:
        if last>hl2: buy+=1
        else: sell+=1
    # --- 36 Ichimoku ---
    tenkan=(max(highs[-9:])+min(lows[-9:]))/2
    kijun=(max(highs[-26:])+min(lows[-26:]))/2
    senkou_a=(tenkan+kijun)/2
    senkou_b=(max(highs[-52:])+min(lows[-52:]))/2 if len(highs)>=52 else senkou_a
    cloud_top=max(senkou_a,senkou_b); cloud_bottom=min(senkou_a,senkou_b)
    if last>cloud_top and tenkan>kijun: buy+=1
    elif last<cloud_bottom and tenkan<kijun: sell+=1
    else:
        if last>cloud_top: buy+=1
        else: sell+=1
    # --- 37 Keltner ---
    ema20=ema_calc(closes,20)
    kelt_up=ema20+1.5*atr14; kelt_dn=ema20-1.5*atr14
    if last>kelt_up: sell+=1
    elif last<kelt_dn: buy+=1
    else:
        if last>ema20: buy+=1
        else: sell+=1
    # --- 38 MFI ---
    tp_list=[(highs[i]+lows[i]+closes[i])/3 for i in range(max(0,len(closes)-15),len(closes))]
    pos_flow=0; neg_flow=0
    for i in range(1,len(tp_list)):
        mf=tp_list[i]*(volumes[-len(tp_list)+i] if len(volumes)>=len(tp_list) else 0)
        if tp_list[i]>tp_list[i-1]: pos_flow+=mf
        else: neg_flow+=mf
    mfi=100-(100/(1+pos_flow/neg_flow)) if neg_flow!=0 else 100
    if mfi<20: buy+=1
    elif mfi>80: sell+=1
    else:
        if mfi>50: buy+=1
        else: sell+=1
    # --- 39 Heikin Ashi ---
    ha_close=(highs[-1]+lows[-1]+closes[-1]+closes[-2])/4 if len(closes)>=2 else last
    ha_open=(closes[-2]+closes[-1])/2 if len(closes)>=2 else last
    if ha_close>ha_open and closes[-1]>closes[-2]: buy+=1
    elif ha_close<ha_open and closes[-1]<closes[-2]: sell+=1
    else:
        if ha_close>ha_open: buy+=1
        else: sell+=1
    # --- 40 Bull/Bear Power ---
    ema13=ema_calc(closes,13)
    bull=highs[-1]-ema13; bear=lows[-1]-ema13
    if bull>0 and bear>0: buy+=1
    elif bull<0 and bear<0: sell+=1
    else:
        if bull>abs(bear): buy+=1
        else: sell+=1
    # --- 41 Pivot ---
    ph=max(highs[-20:]); pl=min(lows[-20:]); pc=closes[-20] if len(closes)>=20 else closes[0]
    pivot=(ph+pl+pc)/3
    if last>pivot: buy+=1
    else: sell+=1
    # --- 42 Fractals ---
    bull_frac=False; bear_frac=False
    if len(highs)>=5:
        if highs[-3]>highs[-5] and highs[-3]>highs[-4] and highs[-3]>highs[-2] and highs[-3]>highs[-1]: bear_frac=True
        if lows[-3]<lows[-5] and lows[-3]<lows[-4] and lows[-3]<lows[-2] and lows[-3]<lows[-1]: bull_frac=True
    if bull_frac: buy+=1
    elif bear_frac: sell+=1
    else:
        if last>closes[-2]: buy+=1
        else: sell+=1
    # --- 43 VWMA ---
    vwma_num=sum([closes[i]*volumes[i] for i in range(max(0,len(closes)-20),len(closes))])
    vwma_den=sum([volumes[i] for i in range(max(0,len(closes)-20),len(closes))])
    vwma=vwma_num/vwma_den if vwma_den!=0 else last
    if last>vwma: buy+=1
    else: sell+=1
    # --- 44 CMF ---
    mf_list=[]
    for i in range(max(0,len(closes)-20),len(closes)):
        rng=highs[i]-lows[i]
        mfm=((closes[i]-lows[i])-(highs[i]-closes[i]))/rng if rng!=0 else 0
        mf_list.append(mfm*volumes[i])
    cmf=sum(mf_list)/sum([volumes[i] for i in range(max(0,len(closes)-20),len(closes))]) if sum([volumes[i] for i in range(max(0,len(closes)-20),len(closes))])!=0 else 0
    if cmf>0: buy+=1
    else: sell+=1
    # --- 45 Stoch RSI ---
    rsi_list=[]
    for i in range(max(0,len(closes)-20),len(closes)):
        rsi_list.append(calc_rsi(closes[:i+1],14))
    min_rsi=min(rsi_list) if rsi_list else 0; max_rsi=max(rsi_list) if rsi_list else 1
    stoch_rsi=(rsi-min_rsi)/(max_rsi-min_rsi)*100 if max_rsi!=min_rsi else 50
    if stoch_rsi<20: buy+=1
    elif stoch_rsi>80: sell+=1
    else:
        if stoch_rsi>50: buy+=1
        else: sell+=1
    # --- 46 Aroon ---
    aroon_up=0; aroon_dn=0
    if len(highs)>=25:
        idx_high=highs[-25:].index(max(highs[-25:]))
        idx_low=lows[-25:].index(min(lows[-25:]))
        aroon_up=(idx_high+1)/25*100; aroon_dn=(idx_low+1)/25*100
    if aroon_up>aroon_dn: buy+=1
    else: sell+=1
    # --- 47 Ultimate Oscillator ---
    bp_list=[]; tr_list2=[]
    for i in range(max(1,len(closes)-8),len(closes)):
        bp_list.append(closes[i]-min(lows[i],closes[i-1]))
        tr_list2.append(max(highs[i]-lows[i], abs(highs[i]-closes[i-1]), abs(lows[i]-closes[i-1])))
    uo=sum(bp_list)/sum(tr_list2)*100 if sum(tr_list2)!=0 else 50
    if uo<30: buy+=1
    elif uo>70: sell+=1
    else:
        if uo>50: buy+=1
        else: sell+=1
    # --- 48 Z-Score ---
    mean20=sum(closes[-20:])/20
    std20=(sum([(c-mean20)**2 for c in closes[-20:]])/20)**0.5 if len(closes)>=20 else 1
    z=(last-mean20)/std20 if std20!=0 else 0
    if z<-2: buy+=1
    elif z>2: sell+=1
    else:
        if z>0: buy+=1
        else: sell+=1
    # ===== FINAL SCORE
# ===== RUN SCANNER =====
symbols=['BTCUSDT','ETHUSDT','SOLUSDT','BNBUSDT','XRPUSDT','DOGEUSDT','ADAUSDT','AVAXUSDT','LINKUSDT','MATICUSDT']
tfs=['1h','4h','1d']
results=[]
for s in symbols:
    for tf in tfs:
        try:
            d=get_signal(s,tf)
            results.append(d)
            print(f"{d['symbol']} {d['tf']} | Price {d['price']} | {d['signal']} | Score {d['score']}% | Buy {d['buy']} Sell {d['sell']} | RSI {d['rsi']}")
        except Exception as e:
            print(f"Error {s} {tf}: {e}")
print("\\n=== TOP BUYS ===")
for r in sorted(results, key=lambda x: x['score'], reverse=True)[:5]:
    print(f"{r['symbol']} {r['tf']} - {r['signal']} {r['score']}%")
print("\\n=== TOP SELLS ===")
for r in sorted(results, key=lambda x: x['score'])[:5]:
    print(f"{r['symbol']} {r['tf']} - {r['signal']} {r['score']}%")