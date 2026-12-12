import os, urllib.request, json, asyncio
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
LAGOS = pytz.timezone('Africa/Lagos')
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
def get_rsi(prices, period=7):
    gains=[]; losses=[]
    for i in range(1, len(prices)):
        diff=prices[i]-prices[i-1]
        gains.append(max(diff,0)); losses.append(max(-diff,0))
    if len(gains)<period: return 50
    avg_gain=sum(gains[-period:])/period
    avg_loss=sum(losses[-period:])/period
    if avg_loss==0: return 100
    rs=avg_gain/avg_loss
    return 100-(100/(1+rs))
def get_strength(count):
    mapping = {2:80, 3:81, 4:82, 5:83, 6:84, 7:85, 8:86, 9:87, 10:88, 11:89, 12:90, 13:92, 14:95, 15:99}
    return mapping.get(count, 0)
def _analyze_inner(symbol):
    url="https://query1.finance.yahoo.com/v8/finance/chart/"+symbol+"?range=1d&interval=5m"
    req=urllib.request.Request(url, headers={"User-Agent":"Mozilla/5.0"})
    data=json.loads(urllib.request.urlopen(req, timeout=10).read())
    q=data["chart"]["result"][0]["indicators"]["quote"][0]
    closes=[c for c in q["close"] if c is not None]
    highs=[c for c in q["high"] if c is not None]
    lows=[c for c in q["low"] if c is not None]
    volumes=[c for c in q["volume"] if c is not None]
    if len(closes)<50: return None
    buy=0; sell=0
   