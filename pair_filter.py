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
    now = datetime.now(timezone.utc) + timedelta(hours=1)  # Lagos time
    current = now.hour * 60 + now.minute

    # Normalize pair name - make GBPJPY and GBP/JPY same
    p = pair.replace(" ", "").upper()
    if "/" not in p and len(p) == 6:
        p = p[:3] + "/" + p[3:]

    morning_start = 9 * 60
    morning_end = 11 * 60
    afternoon_start = 13 * 60  # 13:00
    afternoon_end = 15 * 60    # 15:00
    evening_start = 18 * 60 + 30  # 18:30
    evening_end = 20 * 60         # 20:00

    # --- MORNING 9:00 - 11:00 - London open, GBP beast ---
    if morning_start <= current < morning_end:
        if p in BEAST_PAIRS:
            return True, "Beast pair blocked for morning (9-11am)"
        if current < 10 * 60 and expiry_minutes <= 2:
            return True, "No Blitz / 2 min before 10am"
        if p in WILD_PAIRS and expiry_minutes <= 2:
            return True, "No 2 min for wild pair in morning"

    # --- AFTERNOON 13:00 - 15:00 - US news time, USD beast ---
    # This covers your 13:15 and 13:30 news
    if afternoon_start <= current < afternoon_end:
        if p in USD_BEAST:
            return True, "USD pair blocked for afternoon US time (1-3pm)"
        if p in BEAST_PAIRS and expiry_minutes <= 2:
            return True, "No 2 min for beast pair in afternoon"

    # --- EVENING 18:30 - 20:00 - US close, JPY beast ---
    # This covers your 19:00 news
    if evening_start <= current < evening_end:
        if p in JPY_BEAST:
            return True, "JPY pair blocked for evening (6:30-8pm)"
        if p in BEAST_PAIRS and expiry_minutes <= 2:
            return True, "No 2 min for beast pair in evening"

    return False, None