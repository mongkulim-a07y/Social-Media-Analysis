"""Make the sample rows of post_views. The fixed seed gives the same rows every time.

Run on a fresh database (files 1 and 2 only):  python tools/sample_data/make_views.py --port 3306
"""
import random
from datetime import datetime, timedelta

from common import connect, write_data

random.seed(42)
LAST_DAY = datetime(2026, 12, 16)   # just after the newest interaction in the sample data

con = connect()
cur = con.cursor()


def fetch(sql):
    cur.execute(sql)
    return cur.fetchall()


joined = dict(fetch("SELECT user_id, created_at FROM users ORDER BY user_id"))
posts = fetch("SELECT post_id, user_id, created_at FROM posts ORDER BY post_id")
follows = set(fetch("SELECT follower_id, followee_id FROM follows"))
tagged = {row[0] for row in fetch("SELECT DISTINCT post_id FROM post_hashtags")}
first_share = dict(fetch("SELECT post_id, MIN(created_at) FROM shares GROUP BY post_id"))
engagement = dict(fetch("SELECT post_id, COUNT(*) FROM interactions GROUP BY post_id"))
first_action = {}   # post_id -> {user_id: time of the user's first like, comment or share}
for post, user, when in fetch("""SELECT post_id, user_id, MIN(created_at) FROM interactions
                                 GROUP BY post_id, user_id ORDER BY post_id, user_id"""):
    first_action.setdefault(post, {})[user] = when
con.close()


def pick_time(start, end):
    """A random time after start and before end."""
    return start + timedelta(seconds=random.randint(1, max(1, int((end - start).total_seconds()) - 1)))


def pick_source(user, author, post, when):
    """Followers mostly see a post in their feed. Other users find it in other ways."""
    weights = {"feed": 70 if (user, author) in follows else 35, "profile": 20}
    if post in tagged:
        weights["hashtag"] = 25
    if post in first_share and when > first_share[post]:   # only after somebody shared it
        weights["share"] = 15
    return random.choices(list(weights), list(weights.values()))[0]


views = []
for post, author, created in posts:
    actions = first_action.get(post, {})
    seen = []
    # 1. A view before the first interaction of each user (at most 2 days before it)
    for user, when in actions.items():
        start = max(created, joined[user], when - timedelta(days=2))
        seen.append((user, pick_time(start, when)))
    # 2. Extra views, so there are always more views than interactions
    total = round(engagement.get(post, 0) * random.uniform(1.5, 3.3)) + random.randint(3, 10)
    end = min(created + timedelta(days=30), LAST_DAY)
    members = [u for u in joined if joined[u] < end]
    only_viewers = [u for u in members if u not in actions]
    while len(seen) < total:
        # most extra views are by users who only look, some are repeat views
        user = random.choice(only_viewers if only_viewers and random.random() < 0.8 else members)
        seen.append((user, pick_time(max(created, joined[user]), end)))
    views += [(when, user, post, pick_source(user, author, post, when)) for user, when in seen]

views.sort()
write_data("post_views", "post_views", ["view_id", "user_id", "post_id", "source", "viewed_at"],
           [(i, user, post, source, when) for i, (when, user, post, source) in enumerate(views, 1)])
