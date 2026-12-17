from datetime import datetime
import pytz

LAGOS = pytz.timezone('Africa/Lagos')

BEAST_PAIRS = [
    "GBP/JPY", "GBP/AUD", "GBP/NZD", "GBP/CAD",
    "EUR/JPY", "AUD/JPY", "NZD/JPY",
    "USD/ZAR", "USD/TRY", "USD/MXN", "USD/BRL"
]

WILD_PAIRS = [
    "GBP/USD", "USD/JPY", "EUR/USD"
]

def is_pair_blocked(pair, expiry_minutes=5):
    now = datetime.now(LAGOS)
    current = now.hour * 60 + now.minute
    morning_start = 9 * 60
    morning_end = 11 * 60
    pair = pair.upper().replace(" ", "").replace("/", "/")
    if morning_start <= current < morning_end:
        if pair in BEAST_PAIRS:
            return True, "Beast pair blocked for morning"
    if current < 10 * 60:
        if expiry_minutes <= 2:
            return True, "No Blitz / 2 min before 10am"
    if morning_start <= current < morning_end:
        if pair in WILD_PAIRS and expiry_minutes <= 2:
            return True, "No 2 min for wild pair in morning"
    return False, None