import os, urllib.request, json, asyncio
from datetime import datetime, timedelta
from threading import Thread
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.environ.get("TOKEN")
REFERRAL_LINK = "https://affiliate.iqoption.net/redir/?aff=834495&aff_model=revenue&afftrack="
ADMIN_ID = 8614781262
verified_users = set()
pending_users = {}

app_web = Flask(__name__)
@app_web.route('/')
def home():
    return "JimX is running!"
def run_web():
    port = int(os.environ.get("PORT", 10000))
    app_web.run(host="0.0.0.0", port=port)
Thread(target=run_web, daemon=True).start()

def get_rsi(prices, period=14):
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
        closes=data["chart"]["result"][0]["indicators"]["quote"][0]["close"]
        closes=[c for c in closes if c is not None]
        if len(closes)<20: return None,50
        rsi=get_rsi(closes)
        sma_short=sum(closes[-5:])/5; sma_long=sum(closes[-20:])/20
        return (sma_short,sma_long),rsi
    except: return None,50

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
    await update.message.reply_text("Analyzing market... Please wait")
    pairs_map={"EUR/JPY":"EURJPY=X","USD/JPY":"USDJPY=X","GBP/JPY":"GBPJPY=X","NZD/USD":"NZDUSD=X","AUD/USD":"AUDUSD=X","CAD/CHF":"CADCHF=X","SOL/USD":"SOL-USD","ETH/USD":"ETH-USD"}
    best_pair=None; best_rsi=50; best_smas=None; best_score=-1
    for pair_name,symbol in pairs_map.items():
        smas,rsi=await asyncio.to_thread(analyze_pair,symbol)
        if smas is None: continue
        score=abs(50-rsi)
        if score>best_score: best_score=score; best_pair=pair_name; best_rsi=rsi; best_smas=smas
    if best_pair is None: await update.message.reply_text("Market data is not available right now. Try again in 1 minute."); return
    sma_short,sma_long=best_smas; rsi=best_rsi
    if rsi<35: direction="BUY"; trend="UP"
    elif rsi>65: direction="SELL"; trend="DOWN"
    elif sma_short>sma_long: direction="BUY"; trend="UP"
    else: direction="SELL"; trend="DOWN"
    strength=int(77+min(22,best_score*0.7))
    now=datetime.now(); entry=now+timedelta(minutes=2); entry=entry.replace(second=0,microsecond=0)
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
