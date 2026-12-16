from datetime import datetime
import pytz

LAGOS = pytz.timezone('Africa/Lagos')

# All times na LAGOS time
BIG_NEWS_TIMES = ["13:30", "19:00", "13:15", "12:00"]

def is_big_news_now():
    now = datetime.now(LAGOS)
    current = now.hour * 60 + now.minute
    for t in BIG_NEWS_TIMES:
        h, m = map(int, t.split(":"))
        news_time = h * 60 + m
        if abs(current - news_time) <= 30:
            return True, t
    return False, None