"""Make 20 sample deleted posts and their comments for the archive tables.

They go straight into the archive with high IDs, so no real post is deleted.
Run on a fresh database (files 1 and 2 only):  python tools/sample_data/make_archive.py --port 3306
"""
import random
from datetime import datetime, timedelta

from common import connect, write_data

random.seed(42)
FIRST_ID = 90001   # high numbers, so they do not mix with real posts and comments
FIRST_MONTH, LAST_DAY = datetime(2026, 7, 1), datetime(2026, 12, 16)

CONTENT = [
    "Selling my old phone, message me", "Bad day, do not ask", "Testing my new camera",
    "Who took my umbrella?", "Wrong photo, will post again", "Free tickets, comment to win",
    "I am so tired of exams", "Blurry sunset from the bus", "Looking for a roommate",
    "My honest opinion about this cafe", "Old haircut photo", "First draft of my poem",
    "Lost my keys near the market", "This game is broken", "Selling a used guitar",
    "Late night thoughts", "My lunch today", "Practice video, please ignore",
    "Is the internet slow for everyone?", "Giveaway ends tonight"]
COMMENTS = ["Is this real?", "Why did you post this?", "Haha, same here", "Not worth it",
            "Good luck", "Looks like spam", "Message sent", "I do not agree"]

con = connect()
cur = con.cursor()
cur.execute("SELECT user_id, created_at FROM users ORDER BY user_id")
joined = dict(cur.fetchall())
con.close()

deleted = []
for content in CONTENT:
    created = FIRST_MONTH + timedelta(seconds=random.randint(0, int((LAST_DAY - FIRST_MONTH).total_seconds())
                                                            - 40 * 86400))
    gone = created + timedelta(seconds=random.randint(3600, 40 * 86400))   # deleted within 40 days
    deleted.append((gone, created, content))
deleted.sort()

posts, comments = [], []
for number, (gone, created, content) in enumerate(deleted):
    post = FIRST_ID + number
    members = [u for u in joined if joined[u] < created]
    author, *others = random.sample(members, 5)
    texts = random.sample(COMMENTS, random.randint(0, 4))
    for user, text in zip(others, texts):
        when = created + timedelta(seconds=random.randint(60, int((gone - created).total_seconds()) - 60))
        comments.append((post, user, text, when, gone))
    engagement = len(texts) + random.randint(0, 6)   # comments + likes and shares
    views = round(engagement * random.uniform(2, 4)) + random.randint(3, 10)
    posts.append((number + 1, post, author, content, random.choice(["text", "photo", "video"]),
                  created, engagement, views, gone))

write_data("posts_archive", "posts_archive",
           ["archive_id", "post_id", "user_id", "content", "post_type", "created_at",
            "engagement", "views", "deleted_at"], posts)
write_data("comments_archive", "comments_archive",
           ["archive_id", "comment_id", "post_id", "user_id", "comment_text", "created_at", "deleted_at"],
           [(i + 1, FIRST_ID + i, *row) for i, row in enumerate(comments)])
