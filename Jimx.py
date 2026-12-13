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
    if count >= 29: return 98
    if count == 28: return 96
    if count >= 26: return 94
    if count >= 21: return 88
    if count >= 16: return 86
    return 0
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
    if buy>=16 and buy>=sell:
        return ("UP", "BUY", get_strength(buy))
    elif sell>=16 and sell>buy:
        return ("DOWN", "SELL", get_strength(sell))
    else:
        return None
def analyze_pair(symbol):
    try: return _analyze_inner(symbol)
    except: return None
def build_signal_msg(pair_name, trend, direction, strength):
    now=datetime.now(LAGOS)
    entry=now+timedelta(minutes=2)
    entry=entry.replace(second=0,microsecond=0)
    l1=entry+timedelta(minutes=2)
    l2=entry+timedelta(minutes=4)
    l3=entry+timedelta(minutes=6)
    if direction=="BUY":
        direction_display="🟩 BUY"
    else:
        direction_display="🟥 SELL"
    if strength>=98:
        advice="Trade Advice: BIG (Level 1-3)"
    elif strength>=96:
        advice="Trade Advice: HIGH (Level 1-2)"
    elif strength>=94:
        advice="Trade Advice: NORMAL (Level 1-2)"
    elif strength>=88:
        advice="Trade Advice: AVERAGE (Level 1)"
    else:
        advice="Trade Advice: SMALL (Entry)"
    msg="📊 JIMX PREMIUM SIGNAL\n\n"+trend+" "+pair_name+" (Blitz - Live / OTC)\nExpiry: 2 Minutes\nEntry Time: "+entry.strftime('%I:%M %p')+"\nDirection: "+direction_display+"\nSignal Strength: "+str(strength)+"%\n"+advice+"\n\nMartingale Levels:\nLevel 1 -> "+l1.strftime('%I:%M %p')+"\nLevel 2 -> "+l2.strftime('%I:%M %p')+"\nLevel 3 -> "+l3.strftime('%I:%M %p')
    return msg
async def find_strong_signal():
    global LAST_PAIR
    pairs_map={"EUR/JPY":"EURJPY=X","USD/JPY":"USDJPY=X","GBP/JPY":"GBPJPY=X","NZD/USD":"NZDUSD=X","AUD/USD":"AUDUSD=X","CAD/CHF":"CADCHF=X","SOL/USD":"SOL-USD","ETH/USD":"ETH-USD"}
    items=list(pairs_map.items())
    random.shuffle(items)
    results=[]
    for pair_name,symbol in items:
        res=await asyncio.to_thread(analyze_pair,symbol)
        if res is None: continue
        results.append((pair_name, res))
    if not results: return None
    results.sort(key=lambda x: x[1][2], reverse=True)
    for pair_name, res in results:
        if pair_name != LAST_PAIR:
            LAST_PAIR = pair_name
            return pair_name, res
    LAST_PAIR = results[0][0]
    return results[0]
async def auto_loop(app):
    global LAST_AUTO_SIGNAL
    await asyncio.sleep(10)
    while True:
        try:
            if len(auto_users)>0:
                found=await find_strong_signal()
                if found:
                    pair_name, (trend,direction,strength) = found
                    msg=build_signal_msg(pair_name, trend, direction, strength)
                    for uid in list(auto_users):
                        try: await app.bot.send_message(chat_id=uid, text="🔔 AUTOMATIC SIGNAL - A strong signal has been found:\n\n"+msg)
                        except: pass
                    LAST_AUTO_SIGNAL=datetime.now(LAGOS)
                    await asyncio.sleep(300)
                else: await asyncio.sleep(300)
            else: await asyncio.sleep(30)
        except: await asyncio.sleep(60)
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Welcome to JimX IQ Signals!\n\nHow to get access:\n1. /create_account - Create your account using my link\n2. /verify YOUR_IQ_ID - Submit your IQ ID for verification\n3. Wait for admin approval\n4. /signal - Receive your signal\n5. /auto - Turn automatic signals ON/OFF\n\nType /help to see all commands.")
async def help_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("/start - Start the bot\n/create_account - Get your registration link\n/verify 12345678 - Submit your IQ ID\n/signal - Get a signal (VIP only)\n/auto - Turn automatic signals ON/OFF (VIP only)\n/status - Check your status\n\nAdmin only:\n/approve TELEGRAM_ID\n/reject TELEGRAM_ID")
async def create_account(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Create your account here:\n"+REFERRAL_LINK+"\n\nAfter registration, please send:\n/verify YOUR_IQ_ID")
async def verify(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id=update.effective_user.id
    if user_id in verified_users: await update.message.reply_text("You are already verified. Please send /signal"); return
    if not context.args: await update.message.reply_text("Please send it like this: /verify 12345678"); return
    iq_id=context.args[0]; pending_users[user_id]=iq_id
    await update.message.reply_text("Your IQ ID "+iq_id+" has been submitted for verification. Please send /status to check your status.")
    try: await context.bot.send_message(chat_id=ADMIN_ID, text="New verification request. Telegram ID: "+str(user_id)+" IQ ID: "+iq_id)
    except: pass
async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id=update.effective_user.id
    auto_txt="ON" if user_id in auto_users else "OFF"
    if user_id in verified_users: await update.message.reply_text("You are a VIP member. Automatic signals: "+auto_txt+"\nPlease send /signal or /auto")
    elif user_id in pending_users: await update.message.reply_text("Your verification is still pending. Please wait for approval.")
    else: await update.message.reply_text("You have not verified yet. Please send /verify YOUR_IQ_ID")
async def auto_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id=update.effective_user.id
    if user_id!=ADMIN_ID and user_id not in verified_users: await update.message.reply_text("Automatic signals are for VIP members only. Please complete your verification first by sending /verify."); return
    if user_id in auto_users:
        auto_users.remove(user_id)
        await update.message.reply_text("Automatic signals are now OFF for you.\nYou can send /signal to request a signal manually, or send /auto again to turn automatic signals back ON.")
    else:
        auto_users.add(user_id)
        await update.message.reply_text("Automatic signals are now ON for you.\n\nI will check the market every 5 minutes and send you a signal automatically when a strong signal is found.\nYou do not need to request a signal manually.\nTo turn it OFF, send /auto again.")
async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id!=ADMIN_ID: await update.message.reply_text("Only the admin can perform this action."); return
    if not context.args: await update.message.reply_text("Please send: /approve TELEGRAM_ID"); return
    target=int(context.args[0])
    if target in pending_users:
        del pending_users[target]; verified_users.add(target)
        await update.message.reply_text("Approved successfully.")
        await context.bot.send_message(chat_id=target, text="Congratulations! You are now a VIP member. Please send /signal to receive a signal, or /auto to turn ON automatic signals.")
    else: await update.message.reply_text("That user is not on the pending list.")
async def reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id!=ADMIN_ID: await update.message.reply_text("Only the admin can perform this action."); return
    if not context.args: await update.message.reply_text("Please send: /reject TELEGRAM_ID"); return
    target=int(context.args[0])
    if target in pending_users:
        del pending_users[target]; await update.message.reply_text("Rejected.")
        await context.bot.send_message(chat_id=target, text="Sorry, your IQ ID did not match our referral list. Please register using the correct link and try again.")
    else: await update.message.reply_text("That user is not on the pending list.")
async def signal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id=update.effective_user.id
    if user_id not in verified_users: await update.message.reply_text("This feature is for VIP members only. Please complete your verification first by sending /verify."); return
    await update.message.reply_text("Analyzing Blitz market with 32 tools...\nPlease wait.")
    found=await find_strong_signal()
    if found is None:
        next_check=datetime.now(LAGOS)+timedelta(minutes=5)
        await update.message.reply_text("Market Analysis Complete.\n\nThe market is currently not strong enough for a high-probability trade.\nPlease wait for the next strong signal.\n\nNext automatic check: "+next_check.strftime('%I:%M %p')+"\nIf your automatic signals are ON, I will notify you automatically when a strong signal is ready. Send /auto to turn it ON.")
        return
    pair_name,(trend,direction,strength)=found
    msg=build_signal_msg(pair_name, trend, direction, strength)
    await update.message.reply_text(msg)
async def chat_reply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Thank you! Please send /help to see what I can do for you.")
async def on_startup(app):
    asyncio.create_task(auto_loop(app))
if __name__=="__main__":
    app=ApplicationBuilder().token(TOKEN).read_timeout(60).write_timeout(60).connect_timeout(60).pool_timeout(60).post_init(on_startup).build()
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("help",help_cmd))
    app.add_handler(CommandHandler("create_account",create_account)); app.add_handler(CommandHandler("verify",verify))
    app.add_handler(CommandHandler("status",status)); app.add_handler(CommandHandler("auto",auto_cmd))
    app.add_handler(CommandHandler("approve",approve)); app.add_handler(CommandHandler("reject",reject))
    app.add_handler(CommandHandler("signal",signal))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, chat_reply))
    print("JimX Final is running..."); app.run_polling()