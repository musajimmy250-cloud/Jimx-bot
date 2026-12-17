from datetime import datetime, timedelta, timezone

BEAST_PAIRS = [
    "GBP/JPY", "GBP/AUD", "GBP/NZD", "GBP/CAD",
    "EUR/JPY", "AUD/JPY", "NZD/JPY",
    "USD/ZAR", "USD/TRY", "USD/MXN", "USD/BRL",
]

WILD_PAIRS = [
    "GBP/USD", "USD/JPY", "EUR/USD",
]

# Afternoon - US time beast pairs
USD_BEAST = [
    "USD/JPY", "GBP/USD", "EUR/USD",
    "USD/CAD", "AUD/USD", "NZD/USD", "USD/CHF",
]

# Evening - JPY pairs beast
JPY_BEAST = [
    "GBP/JPY", "EUR/JPY", "USD/JPY",
    "AUD/JPY", "NZD/JPY", "CAD/JPY",
]

def is_pair_blocked(pair, expiry_minutes=5):
    # TEMP OFF - to test if filter dey block all signals
    return False, None

    now = datetime.now(timezone.utc) + timedelta(hours=1)  # Lagos time
    current = now.hour * 60 + now.minute

    # Normalize pair name - make GBPJPY and GBP/JPY same
    p = pair.replace(" ", "").upper()
    if "/" not in p and len(p) == 6:
        p = p[:3] + "/" + p[3:]

    morning_start = 9 * 60
    morning_end = 11 * 60
    afternoon_start = 13 * 60
    afternoon_end = 14 * 60
    evening_start = 18 * 60 +