import urllib.request, json

def ema_calc(prices, span):
    if not prices:
        return 0
    k = 2/(span+1)
    e = prices[0]
    for p in prices[1:]:
        e = p*k + e*(1-k)
    return e

def calc_rsi(prices, period=14):
    if len(prices) < period+1:
        return 50
    gains = []
    losses = []
    for i in range(1, len(prices)):
        diff = prices[i]-prices[i-1]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    avg_gain = sum(gains[-period:])/period
    avg_loss = sum(losses[-period:])/period
    if avg_loss == 0:
        return 100
    rs = avg_gain/avg_loss
    return 100-(100/(1+rs))
def get_signal(symbol, tf):
    buy = 0
    sell = 0
    url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval={tf}&limit=250"
    try:
        with urllib.request.urlopen(url) as r:
            data = json.loads(r.read().decode())
    except Exception as e:
        return {'symbol': symbol, 'tf': tf, 'price': 0, 'buy': 0, 'sell': 0, 'score': 50, 'signal': 'ERROR', 'rsi': 50, 'ema': 0}
    closes = [float(x[4]) for x in data]
    highs = [float(x[2]) for x in data]
    lows = [float(x[3]) for x in data]
    volumes = [float(x[5]) for x in data]
    last = closes[-1]
    rsi = calc_rsi(closes, 14)
    ema50 = ema_calc(closes, 50)