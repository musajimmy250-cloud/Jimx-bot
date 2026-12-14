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
    url = f"https://data-api.binance.vision/api/v3/klines?symbol={symbol}&interval={tf}&limit=250"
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
    # 1 RSI
    if rsi < 30:
        buy += 1
    elif rsi > 70:
        sell += 1
    else:
        if rsi > 50:
            buy += 1
        else:
            sell += 1
    # 2 EMA50
    if last > ema50:
        buy += 1
    else:
        sell += 1
    # 3 SMA20
    sma20 = sum(closes[-20:]) / 20
    if last > sma20:
        buy += 1
    else:
        sell += 1
    # 4 MACD
    macd = ema_calc(closes, 12) - ema_calc(closes, 26)
    if macd > 0:
        buy += 1
    else:
        sell += 1
    # 5 Bollinger
    sma_b = sum(closes[-20:]) / 20
    std = (sum([(c - sma_b) ** 2 for c in closes[-20:]]) / 20) ** 0.5
    upper = sma_b + 2 * std
    lower = sma_b - 2 * std
    if last < lower:
        buy += 1
    elif last > upper:
        sell += 1
    else:
        if last > sma_b:
            buy += 1
        else:
            sell += 1
    # 6 Stochastic
    low14 = min(lows[-14:])
    high14 = max(highs[-14:])
    st = (last - low14) / (high14 - low14) * 100 if high14 != low14 else 50
    if st < 20:
        buy += 1
    elif st > 80:
        sell += 1
    else:
        if st > 50:
            buy += 1
        else:
            sell += 1
    # 7 CCI
    tp = (highs[-1] + lows[-1] + last) / 3
    mean_tp = sum([(highs[i] + lows[i] + closes[i]) / 3 for i in range(-20, 0)]) / 20
    mean_dev = sum([abs((highs[i] + lows[i] + closes[i]) / 3 - mean_tp) for i in range(-20, 0)]) / 20
    cci = (tp - mean_tp) / (0.015 * mean_dev) if mean_dev != 0 else 0
    if cci < -100:
        buy += 1
    elif cci > 100:
        sell += 1
    else:
        if cci > 0:
            buy += 1
        else:
            sell += 1
    # 8 Williams %R
    wr = (high14 - last) / (high14 - low14) * -100 if high14 != low14 else -50
    if wr < -80:
        buy += 1
    elif wr > -20:
        sell += 1
    else:
        if wr < -50:
            buy += 1
        else:
            sell += 1
    # 9 EMA12 vs EMA26
    if ema_calc(closes, 12) > ema_calc(closes, 26):
        buy += 1
    else:
        sell += 1
    # 10 SMA10 vs SMA50
    sma10 = sum(closes[-10:]) / 10
    sma50 = sum(closes[-50:]) / 50
    if sma10 > sma50:
        buy += 1
    else:
        sell += 1
    # 11 Price vs last 5
    if last > closes[-5]:
        buy += 1
    else:
        sell += 1
    # 12 Price vs last 10
    if last > closes[-10]:
        buy += 1
    else:
        sell += 1
    # 13 Momentum 10
    mom = last - closes[-10]
    if mom > 0:
        buy += 1
    else:
        sell += 1
    # 14 ROC 12
    roc = (last - closes[-12]) / closes[-12] * 100
    if roc > 0:
        buy += 1
    else:
        sell += 1
    # 15 Volume up + price up
    vol_avg = sum(volumes[-10:]) / 10 if volumes else 0
    vol_now = volumes[-1] if volumes else 0
    if vol_now > vol_avg and last > closes[-2]:
        buy += 1
    elif vol_now > vol_avg and last < closes[-2]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    # 16 VWAP
    total_vol = sum(volumes) if volumes else 1
    vwap = sum([c * v for c, v in zip(closes, volumes)]) / total_vol if total_vol else last
    if last > vwap:
        buy += 1
    else:
        sell += 1
    # 17 Support
    support = min(lows[-20:])
    if last > support:
        buy += 1
    else:
        sell += 1
    # 18 Resistance
    resistance = max(highs[-20:])
    if last < resistance:
        sell += 1
    else:
        buy += 1
    # 19 Trend 3 candles
    if closes[-1] > closes[-2] > closes[-3]:
        buy += 1
    elif closes[-1] < closes[-2] < closes[-3]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    # 20 Last vs 26
    if last > closes[-26]:
        buy += 1
    else:
        sell += 1
    # 21 OBV
    obv = 0
    for i in range(1, min(10, len(closes))):
        if closes[-i] > closes[-i - 1]:
            obv += volumes[-i] if i < len(volumes) else 0
        else:
            obv -= volumes[-i] if i < len(volumes) else 0
    if obv > 0:
        buy += 1
    else:
        sell += 1
    # 22 Donchian
    if last >= max(highs[-20:]):
        buy += 1
    elif last <= min(lows[-20:]):
        sell += 1
    else:
        if last > sum(closes[-20:]) / 20:
            buy += 1
        else:
            sell += 1
    # 23 Avg 20
    avg20 = sum(closes[-20:]) / 20
    if last > avg20:
        buy += 1
    else:
        sell += 1
    # 24 Mid 20
    mid = (max(highs[-20:]) + min(lows[-20:])) / 2
    if last > mid:
        buy += 1
    else:
        sell += 1
    # 25 SMA200
    sma200 = sum(closes[-200:]) / 200 if len(closes) >= 200 else sma50
    if last > sma200:
        buy += 1
    else:
        sell += 1
    # 26 EMA50 vs EMA200
    if ema_calc(closes, 50) > ema_calc(closes, 200):
        buy += 1
    else:
        sell += 1
    # 27 RSI + Price
    if rsi > 50 and last > closes[-5]:
        buy += 1
    elif rsi < 50 and last < closes[-5]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    # 28 MACD double
    macd1 = ema_calc(closes, 12) - ema_calc(closes, 26)
    macd2 = ema_calc(closes, 6) - ema_calc(closes, 13)
    if macd1 > 0 and macd2 > 0:
        buy += 1
    elif macd1 < 0 and macd2 < 0:
        sell += 1
    else:
        if macd1 > 0:
            buy += 1
        else:
            sell += 1
    # 29 Stoch + RSI
    if st > 50 and rsi > 50:
        buy += 1
    elif st < 50 and rsi < 50:
        sell += 1
    else:
        if st > 50:
            buy += 1
        else:
            sell += 1
    # 30 Body size
    body = abs(closes[-1] - closes[-2])
    avg_body = sum([abs(closes[i] - closes[i - 1]) for i in range(max(1, len(closes) - 10), len(closes))]) / 10
    if body > avg_body and last > closes[-2]:
        buy += 1
    elif body > avg_body and last < closes[-2]:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    # 31 Price vs 14
    if last > closes[-14]:
        buy += 1
    else:
        sell += 1
    # 32 Price vs low 5
    if last > min(lows[-5:]):
        buy += 1
    else:
        sell += 1
    # 33 ADX
    tr_list = []
    for i in range(max(1, len(closes) - 15), len(closes)):
        tr_list.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1])))
    atr14 = sum(tr_list) / len(tr_list) if tr_list else 0
    plus_dm = 0
    minus_dm = 0
    for i in range(max(1, len(closes) - 14), len(closes)):
        up = highs[i] - highs[i - 1]
        dn = lows[i - 1] - lows[i]
        if up > dn and up > 0:
            plus_dm += up
        if dn > up and dn > 0:
            minus_dm += dn
    if atr14 != 0:
        plus_di = 100 * (plus_dm / 14) / atr14
        minus_di = 100 * (minus_dm / 14) / atr14
        dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di) if (plus_di + minus_di) != 0 else 0
    else:
        plus_di = 0
        minus_di = 0
        dx = 0
    adx = dx
    if adx > 25 and plus_di > minus_di:
        buy += 1
    elif adx > 25 and minus_di > plus_di:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    # 34 Parabolic SAR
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
    # 35 Supertrend
    atr10 = sum([highs[i] - lows[i] for i in range(max(0, len(highs) - 10), len(highs))]) / 10 if len(highs) >= 10 else 0
    hl2 = (highs[-1] + lows[-1]) / 2
    upper_st = hl2 + 3 * atr10
    lower_st = hl2 - 3 * atr10
    if last > lower_st and closes[-2] <= hl2:
        buy += 1
    elif last < upper_st and closes[-2] >= hl2:
        sell += 1
    else:
        if last > hl2:
            buy += 1
        else:
            sell += 1
    # 36 Ichimoku
    tenkan = (max(highs[-9:]) + min(lows[-9:])) / 2
    kijun = (max(highs[-26:]) + min(lows[-26:])) / 2
    senkou_a = (tenkan + kijun) / 2
    senkou_b = (max(highs[-52:]) + min(lows[-52:])) / 2 if len(highs) >= 52 else senkou_a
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
    # 37 Keltner
    ema20 = ema_calc(closes, 20)
    kelt_up = ema20 + 1.5 * atr14
    kelt_dn = ema20 - 1.5 * atr14
    if last > kelt_up:
        sell += 1
    elif last < kelt_dn:
        buy += 1
    else:
        if last > ema20:
            buy += 1
        else:
            sell += 1
    # 38 MFI
    tp_list = [(highs[i] + lows[i] + closes[i]) / 3 for i in range(max(0, len(closes) - 15), len(closes))]
    pos_flow = 0
    neg_flow = 0
    for i in range(1, len(tp_list)):
        mf = tp_list[i] * (volumes[-len(tp_list) + i] if len(volumes) >= len(tp_list) else 0)
        if tp_list[i] > tp_list[i - 1]:
            pos_flow += mf
        else:
            neg_flow += mf
    mfi = 100 - (100 / (1 + pos_flow / neg_flow)) if neg_flow != 0 else 100
    if mfi < 20:
        buy += 1
    elif mfi > 80:
        sell += 1
    else:
        if mfi > 50:
            buy += 1
        else:
            sell += 1
    # 39 Heikin Ashi
    ha_close = (highs[-1] + lows[-1] + closes[-1] + closes[-2]) / 4 if len(closes) >= 2 else last
    ha_open = (closes[-2] + closes[-1]) / 2 if len(closes) >= 2 else last
    if ha_close > ha_open and closes[-1] > closes[-2]:
        buy += 1
    elif ha_close < ha_open and closes[-1] < closes[-2]:
        sell += 1
    else:
        if ha_close > ha_open:
            buy += 1
        else:
            sell += 1
    # 40 Bull/Bear
    ema13 = ema_calc(closes, 13)
    bull = highs[-1] - ema13
    bear = lows[-1] - ema13
    if bull > 0 and bear > 0:
        buy += 1
    elif bull < 0 and bear < 0:
        sell += 1
    else:
        if bull > abs(bear):
            buy += 1
        else:
            sell += 1
    # 41 Pivot
    ph = max(highs[-20:])
    pl = min(lows[-20:])
    pc = closes[-20] if len(closes) >= 20 else closes[0]
    pivot = (ph + pl + pc) / 3
    if last > pivot:
        buy += 1
    else:
        sell += 1
    # 42 Fractals
    bull_frac = False
    bear_frac = False
    if len(highs) >= 5:
        if highs[-3] > highs[-5] and highs[-3] > highs[-4] and highs[-3] > highs[-2] and highs[-3] > highs[-1]:
            bear_frac = True
        if lows[-3] < lows[-5] and lows[-3] < lows[-4] and lows[-3] < lows[-2] and lows[-3] < lows[-1]:
            bull_frac = True
    if bull_frac:
        buy += 1
    elif bear_frac:
        sell += 1
    else:
        if last > closes[-2]:
            buy += 1
        else:
            sell += 1
    # 43 VWMA
    vwma_num = sum([closes[i] * volumes[i] for i in range(max(0, len(closes) - 20), len(closes))])
    vwma_den = sum([volumes[i] for i in range(max(0, len(closes) - 20), len(closes))])
    vwma = vwma_num / vwma_den if vwma_den != 0 else last
    if last > vwma:
        buy += 1
    else:
        sell += 1
    # 44 CMF
    mf_list = []
    for i in range(max(0, len(closes) - 20), len(closes)):
        rng = highs[i] - lows[i]
        mfm = ((closes[i] - lows[i]) - (highs[i] - closes[i])) / rng if rng != 0 else 0
        mf_list.append(mfm * volumes[i])
    vol20 = sum([volumes[i] for i in range(max(0, len(closes) - 20), len(closes))])
    cmf = sum(mf_list) / vol20 if vol20 != 0 else 0
    if cmf > 0:
        buy += 1
    else:
        sell += 1
    # 45 Stoch RSI
    rsi_list = []
    for i in range(max(0, len(closes) - 20), len(closes)):
        rsi_list.append(calc_rsi(closes[:i + 1], 14))
    min_rsi = min(rsi_list) if rsi_list else 0
    max_rsi = max(rsi_list) if rsi_list else 1
    stoch_rsi = (rsi - min_rsi) / (max_rsi - min_rsi) * 100 if max_rsi != min_rsi else 50
    if stoch_rsi < 20:
        buy += 1
    elif stoch_rsi > 80:
        sell += 1
    else:
        if stoch_rsi > 50:
            buy += 1
        else:
            sell += 1
    # 46 Aroon
    aroon_up = 0
    aroon_dn = 0
    if len(highs) >= 25:
        idx_high = highs[-25:].index(max(highs[-25:]))
        idx_low = lows[-25:].index(min(lows[-25:]))
        aroon_up = (idx_high + 1) / 25 * 100
        aroon_dn = (idx_low + 1) / 25 * 100
    if aroon_up > aroon_dn:
        buy += 1
    else:
        sell += 1
    # 47 Ultimate Oscillator
    bp_list = []
    tr_list2 = []
    for i in range(max(1, len(closes) - 8), len(closes)):
        bp_list.append(closes[i] - min(lows[i], closes[i - 1]))
        tr_list2.append(max(highs[i] - lows[i], abs(highs[i] - closes[i - 1]), abs(lows[i] - closes[i - 1])))
    uo = sum(bp_list) / sum(tr_list2) * 100 if sum(tr_list2) != 0 else 50
    if uo < 30:
        buy += 1
    elif uo > 70:
        sell += 1
    else:
        if uo > 50:
            buy += 1
        else:
            sell += 1
    # 48 Z-Score
    mean20 = sum(closes[-20:]) / 20
    std20 = (sum([(c - mean20) ** 2 for c in closes[-20:]]) / 20) ** 0.5 if len(closes) >= 20 else 1
    z = (last - mean20) / std20 if std20 != 0 else 0
    if z < -2:
        buy += 1
    elif z > 2:
        sell += 1
    else:
        if z > 0:
            buy += 1
        else:
            sell += 1
    # FINAL SCORE
    total = buy + sell
    score = buy / total * 100 if total else 50
    if score >= 65:
        sig = 'STRONG BUY'
    elif score >= 55:
        sig = 'BUY'
    elif score <= 35:
        sig = 'STRONG SELL'
    elif score <= 45:
        sig = 'SELL'
    else:
        sig = 'NEUTRAL'
    return {'symbol': symbol, 'tf': tf, 'price': round(last, 4), 'buy': buy, 'sell': sell, 'score': round(score, 1), 'signal': sig, 'rsi': round(rsi, 1), 'ema': round(ema50, 2)}
symbols = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'BNBUSDT', 'XRPUSDT', 'DOGEUSDT', 'ADAUSDT', 'AVAXUSDT', 'LINKUSDT', 'MATICUSDT']
tfs = ['1h', '4h', '1d']
results = []
for s in symbols:
    for tf in tfs:
        try:
            d = get_signal(s, tf)
            results.append(d)
            print(f"{d['symbol']} {d['tf']} | Price {d['price']} | {d['signal']} | Score {d['score']}% | Buy {d['buy']} Sell {d['sell']} | RSI {d['rsi']}")
        except Exception as e:
            print(f"Error {s} {tf}: {e}")
print("\n=== TOP BUYS ===")
for r in sorted(results, key=lambda x: x['score'], reverse=True)[:5]:
    print(f"{r['symbol']} {r['tf']} - {r['signal']} {r['score']}%")
print("\n=== TOP SELLS ===")
for r in sorted(results, key=lambda x: x['score'])[:5]:
    print(f"{r['symbol']} {r['tf']} - {r['signal']} {r['score']}%")