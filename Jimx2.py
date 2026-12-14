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