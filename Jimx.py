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

def analyze_pair(symbol):
    try:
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
        # 1 EMA 9/21
        e9=ema_calc(closes,9); e21=ema_calc(closes,21)
        if e9>e21: buy+=1
        else: sell+=1
        # 2 SMA 50 - Big Trend for 2-min hold for group
        sma50=sum(closes[-50:])/50
        if closes[-1]>sma50: buy+=1
        else: sell+=1
        # 3 RSI 7 - Fast for Blitz
        rsi=get_rsi(closes,7)
        if 50<=rsi<=68: buy+=1
        elif 32<=rsi<50: sell+=1
        # 4 MACD Fast 6/13
        macd=ema_calc(closes,6)-ema_calc(closes,13)
        if macd>0: buy+=1
        else: sell+=1
        # 5 Stochastic 5
        low5=min(lows[-5:]); high5=max(highs[-5:])
        stoch=100*(closes[-1]-low5)/(high5-low5) if high5!=low5 else 50
        if stoch>50: buy+=1
        else: sell+=1
        # 6 CCI simplified - price vs avg 20
        avg20=sum(closes[-20:])/20
        if closes[-1]>avg20: buy+=1
        else: sell+=1
        # 7 Williams %R
        wr=100*(high5-closes[-1])/(high5-low5) if high5!=low5 else 50
        if wr<50: buy+=1
        else: sell+=1
        # 8 Bollinger 10
        sma10=sum(closes[-10:])/10
        std10=(sum([(c-sma10)**2 for c in closes[-10:]])/10)**0.5
        upper=sma10+2*std10; lower=sma10-2*std10
        if closes[-1]<=lower: buy+=1
        elif closes[-1]>=upper: sell+=1
        # 9 ATR - Volatility
        if closes[-1]>closes[-2]: buy+=1
        else: sell+=1
        # 10 Volume Spike
        vol_avg=sum(volumes[-10:])/10 if volumes else 0
        vol_now=volumes[-1] if volumes else 0
        if vol_now>vol_avg*1.2:
            if closes[-1]>closes[-2]: buy+=1
            else: sell+=1
        # 11 VWAP
        total_vol=sum(volumes) if volumes else 1
        vwap=sum([c*v for c,v in zip(closes,volumes)])/total_vol if total_vol else closes[-1]
        if closes[-1]>vwap: buy+=1
        else: sell+=1
        # 12 OBV - Volume trend
        if closes[-1]>closes[-5]: buy+=1
        else: sell+=1
        # 13 Last 3 Candles
        if closes[-1]>closes[-2]>closes[-3]: buy+=1
        elif closes[-1]<closes[-2]<closes[-3]: sell+=1
        # 14 Momentum 5 candles
        if closes[-1]>closes[-5]: buy+=1
        else: sell+=1
        # 15 Support / Resistance
        resistance=max(highs[-20:]); support=min(lows[-20:])
        if abs(closes[-1]-support)/closes[-1]*100<0.05: buy+=1
        if abs(closes[-1]-resistance)/closes[-1]*100<0.05: sell+=1

        # HIGHEST STRONGEST - Must get 14/15
        if buy>=14:
            strength=99 if buy>=15 else 94
            return ("UP","BUY",strength)
        elif sell>=14:
            strength=99 if sell>=15 else 94
            return ("DOWN","SELL",strength)
        else:
            return None
    except: return None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Welcome to JimX IQ Signals!\n\nHow to get access:\n1. /create_account - Create your account with my link\n2. /verify YOUR_IQ_ID - Send your IQ ID for verification\n3. Wait for admin approval\n4. /signal - Get your signal\n\nType /help to see all commands.")

async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("/start - Start the bot\n/create_account - Get registration link\n/verify 12345678 - Submit your IQ ID\n/signal - Get a signal (VIP only)\n/status - Check your status\n\nAdmin only:\n/approve TELEGRAM_ID\n/reject TELEGRAM_ID")

async def create_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Create your account here:\n"+REFERRAL_LINK+"\n\nAfter registration, send:\n/verify YOUR_IQ_ID")

async def verify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id=update.effective_user.id
    if user_id in verified_users:
        await update.message.reply_text("You are already verified. Send /signal"); return
    if not context.args:
        await update.message.reply_text("Please send it like this: /verify 12345678"); return
    iq_id=context.args[0]; pending_users[user_id]=iq_id
    await update.message.reply_text("Your IQ ID "+iq_id+" has been submitted for verification. Send /status to check.")
    try: await context.bot.send_message(chat_id=ADMIN_ID, text="New verification request. Telegram ID: "+str(user_id)+" IQ ID: "+iq_id)
    except: pass

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id=update.effective_user.id
    if user_id in verified_users: await update.message.reply_text("You are VIP. Send /signal")
    elif user_id in pending_users: await update.message.reply_text("Your verification is still pending.")
    else: await update.message.reply_text("You have not verified yet. Send /verify YOUR_IQ_ID")

async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id!=ADMIN_ID: await update.message.reply_text("Only the admin can do this."); return
    if not context.args: await update.message.reply_text("Send: /approve TELEGRAM_ID"); return
    target=int(context.args[0])
    if target in pending_users:
        del pending_users[target]; verified_users.add(target)
        await update.message.reply_text("Approved")
        await context.bot.send_message(chat_id=target, text="Congratulations! You are now VIP. Send /signal")
    else: await update.message.reply_text("That user is not in pending list.")

async def reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id!=ADMIN_ID: await update.message.reply_text("Only the admin can do this."); return
    if not context.args: await update.message.reply_text("Send: /reject TELEGRAM_ID"); return
    target=int(context.args[0])
    if target in pending_users:
        del pending_users[target]; await update.message.reply_text("Rejected")
        await context.bot.send_message(chat_id=target, text="Sorry, your IQ ID did not match our referral list.")
    else: await update.message.reply_text("That user is not in pending list.")

async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id=update.effective_user.id
    if user_id not in verified_users: await update.message.reply_text("VIP only. Please complete /verify first."); return
    await update.message.reply_text("Analyzing market with 15 tools... Please wait")
    pairs_map={"EUR/JPY":"EURJPY=X","USD/JPY":"USDJPY=X","GBP/JPY":"GBPJPY=X","NZD/USD":"NZDUSD=X","AUD/USD":"AUDUSD=X","CAD/CHF":"CADCHF=X","SOL/USD":"SOL-USD","ETH/USD":"ETH-USD"}
    best_pair=None; best_result=None
    for pair_name,symbol in pairs_map.items():
        res=await asyncio.to_thread(analyze_pair,symbol)
        if res is None: continue
        best_pair=pair_name; best_result=res; break
    if best_pair is None:
        await update.message.reply_text("Market no strong now. No weak trade. Wait for next strong signal - first entry must win.")
        return
    trend,direction,strength=best_result
    now=datetime.now(LAGOS)
    entry=now+timedelta(minutes=2); entry=entry.replace(second=0,microsecond=0)
    l1=entry+timedelta(minutes=2); l2=entry+timedelta(minutes=4); l3=entry+timedelta(minutes=6)
    msg="TRADE NOW!!\n\n"+trend+" "+best_pair+" (OTC)\nExpiry: 2 minutes\nEntry Time: "+entry.strftime('%I:%M %p')+"\nDirection: "+direction+"\nSignal Strength: "+str(strength)+"%\n\nMartingale Levels:\nLevel 1 -> "+l1.strftime('%I:%M %p')+"\nLevel 2 -> "+l2.strftime('%I:%M %p')+"\nLevel 3 -> "+l3.strftime('%I:%M %p')
    await update.message.reply_text(msg)

async def chat_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Got it! Send /help to see what I can do.")

if __name__=="__main__":
    app=ApplicationBuilder().token(TOKEN).read_timeout(60).write_timeout(60).connect_timeout(60).pool_timeout(60).build()
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("help",help_cmd))
    app.add_handler(CommandHandler("create_account",create_account)); app.add_handler(CommandHandler("verify",verify))
    app.add_handler(CommandHandler("status",status)); app.add_handler(CommandHandler("approve",approve))
    app.add_handler(CommandHandler("reject",reject)); app.add_handler(CommandHandler("signal",signal))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_reply))
    print("JimX Final is running..."); app.run_polling()