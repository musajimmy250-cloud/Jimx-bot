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
    if count >= 43:
        return 98
    if count >= 39:
        return 96
    if count >= 35:
        return 94
    if count >= 31:
        return 88
    if count >= 24:
        return 86
    return 0
def is_blocked():
    global BLOCK_UNTIL
    if BLOCK_UNTIL is None:
        return False
    if datetime.now(LAGOS) < BLOCK_UNTIL:
        return True
    BLOCK_UNTIL = None
    return False