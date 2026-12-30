"""Make about 150 negative comments, because the sample comments in file 1 are never negative.

We choose the posts and write the comments ourselves, so this data only SHOWS THE METHOD.
Run on a fresh database (files 1 and 2 only):  python tools/sample_data/make_negative_comments.py --port 3306
"""
import random
from datetime import datetime, timedelta

from common import connect, write_data

random.seed(42)
LAST_DAY = datetime(2026, 12, 16)
FIRST_COMMENT_ID, FIRST_VIEW_ID = 5001, 20001   # high numbers, so they do not mix with other rows

# Posts about food places, shopping and trips, where a bad experience makes sense
FOOD = [81, 104, 119, 159, 167, 204, 256, 278, 308, 323, 340, 391]
SHOPPING = [11, 111, 168, 183, 288, 325, 354]
TRAVEL = [19, 106, 133, 192, 273, 375]

COMMENTS = {
    "food": [
        "Too expensive for such a small plate", "Overpriced, I can cook this at home",
        "Not worth the money at all", "They raised the price again, too expensive now",
        "I waited 45 minutes for my food", "Very slow service when I went there",
        "Slow service, and they forgot my order", "We waited so long that we left",
        "The food was cold when it came", "It was too salty for me",
        "Tasteless, I was disappointed", "Bad quality, my stomach hurt after",
        "The staff were rude to us", "Rude staff, I will not go back",
        "It looks nothing like the photo"],
    "shopping": [
        "Overpriced for this material", "Too expensive, even on sale",
        "Not worth the money, buy another one", "I saw it cheaper, this is overpriced",
        "Mine ripped after two days", "Bad quality, the zip broke",
        "The colour faded after one wash", "Cheap material, very bad quality",
        "The colour is nothing like the photo", "Fake brand, be careful",
        "The size on the label is misleading", "The seller was rude to me",
        "I waited three weeks for mine"],
    "travel": [
        "Too expensive for tourists now", "The hotels there are overpriced",
        "Not worth the money in my opinion", "Too crowded, I could not enjoy it",
        "So crowded that we left early", "Too many people and too crowded",
        "It looks nothing like the photo", "The photos online are misleading",
        "The beach was dirty when I went", "The room was dirty and broken",
        "The tour guide was rude", "We waited two hours for the bus",
        "Slow service at every hotel"],
}
TOPIC = {post: topic for topic, posts in
         (("food", FOOD), ("shopping", SHOPPING), ("travel", TRAVEL)) for post in posts}

con = connect()
cur = con.cursor()
cur.execute("SELECT user_id, created_at FROM users ORDER BY user_id")
joined = dict(cur.fetchall())
cur.execute("SELECT post_id, user_id, created_at FROM posts ORDER BY post_id")
posts = {post: (author, created) for post, author, created in cur.fetchall()}
con.close()

rows = []   # (comment time, view time, user, post, text)
for post, topic in sorted(TOPIC.items()):
    author, created = posts[post]
    end = min(created + timedelta(days=14), LAST_DAY)
    people = [u for u in joined if u != author and joined[u] < created]
    texts = random.sample(COMMENTS[topic], min(random.randint(4, 8), len(people)))
    for user, text in zip(random.sample(people, len(texts)), texts):   # each user comments once
        when = created + timedelta(seconds=random.randint(1200, int((end - created).total_seconds())))
        seen = when - timedelta(seconds=random.randint(30, 900))   # the user sees the post first
        rows.append((when, seen, user, post, text))

rows.sort()
write_data("negative_comments", "comments",
           ["comment_id", "post_id", "user_id", "comment_text", "created_at"],
           [(i, post, user, text, when) for i, (when, _, user, post, text)
            in enumerate(rows, FIRST_COMMENT_ID)])
write_data("negative_comment_views", "post_views",
           ["view_id", "user_id", "post_id", "source", "viewed_at"],
           [(i, user, post, "feed", seen) for i, (_, seen, user, post, _)
            in enumerate(rows, FIRST_VIEW_ID)])
