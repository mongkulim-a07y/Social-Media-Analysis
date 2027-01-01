"""Automatic tests. Run them after every change:

    python tests/test_app.py

They need no internet and no API key. Tests that change data undo it right away (ROLLBACK),
so your databases stay the same. If MySQL is not running, the database tests are skipped.
"""
import logging
import sys
import unittest
import warnings
from pathlib import Path
from unittest.mock import patch

import mysql.connector
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "app"), str(ROOT / "tools")]
logging.disable(logging.WARNING)   # Streamlit warns when it runs without a browser
from get_youtube import clean_name, find_video_id, list_videos, to_seconds   # noqa: E402
from label_topics import read_topics   # noqa: E402
from real import channel_growth, compare_groups, title_words   # noqa: E402
from sentiment_words import label_with_words   # noqa: E402
from streamlit.testing.v1 import AppTest   # noqa: E402

SAMPLE, YOUTUBE = "social_media", "social_media_real"


def connect(database, user="viewer", password="viewer123"):
    """Open a database, or skip the test if it is not there."""
    try:
        return mysql.connector.connect(host="localhost", database=database, user=user, password=password)
    except mysql.connector.Error as e:
        raise unittest.SkipTest(f"cannot open {database}: {e.msg}") from None


class TestSmallFunctions(unittest.TestCase):
    """These need no database."""

    def test_video_links(self):
        for link in ("https://www.youtube.com/watch?v=UnDR35Gy6xQ&t=10s", "https://youtu.be/UnDR35Gy6xQ?si=a",
                     "https://www.youtube.com/shorts/UnDR35Gy6xQ"):
            self.assertEqual(find_video_id(link), "UnDR35Gy6xQ")
        self.assertIsNone(find_video_id("https://www.youtube.com/@UnseenWhispers/videos"))

    def test_channel_names(self):
        for text in ("Name", "@Name", "https://www.youtube.com/@Name/videos"):
            self.assertEqual(clean_name(text), "@Name")

    def test_video_length(self):
        self.assertEqual(to_seconds("PT45S"), 45)
        self.assertEqual(to_seconds("PT1H2M3S"), 3723)
        self.assertEqual(to_seconds("P0D"), 0)

    def test_date_range(self):
        """A fake YouTube list with 2 pages, from new to old. 31 Dec 18:00 UTC is already 1 January in Cambodia."""
        def page(token, **days):
            items = [{"contentDetails": {"videoId": v, "videoPublishedAt": f"{d}T18:00:00Z"}} for v, d in days.items()]
            return {"items": items, **({"nextPageToken": token} if token else {})}

        pages = [page("2", a="2026-12-31", b="2026-12-30", c="2026-12-10"), page("", d="2026-12-05", e="2026-11-01")]
        for dates, limit, expected in ((("2026-12-06", "2026-12-31"), 9, (["b", "c", "d"], False)),
                                       (("2026-12-06", "2026-12-31"), 2, (["b", "c"], True)),
                                       ((None, None), 9, (["a", "b", "c", "d", "e"], False)),
                                       (("2027-01-02", None), 9, ([], False))):
            with self.subTest(dates=dates, limit=limit), patch("get_youtube.ask", side_effect=pages):
                self.assertEqual(list_videos("key", "list", limit, *dates), expected)

    def test_word_lists(self):
        self.assertEqual(label_with_words("I love this video")[0], "positive")
        self.assertEqual(label_with_words("This is boring")[0], "negative")
        self.assertEqual(label_with_words("Where is this?")[0], "neutral")

    def test_not_good(self):
        """"not" before a good word makes the comment negative."""
        for text in ("This is not good", "Not a very good video", "I don't love it", "I don\u2019t love it",
                     "it isnt funny"):
            self.assertEqual(label_with_words(text), ("negative", "dislike"), text)
        for text in ("I can't wait", "Not only good but perfect", "Why not? Great video", "Isn't it beautiful"):
            self.assertEqual(label_with_words(text)[0], "positive", text)

    def test_title_words(self):
        self.assertEqual(title_words("The BEST food (2024) - ម្ហូបខ្មែរ"), {"best", "food", "ម្ហូបខ្មែរ"})

    def test_channel_growth(self):
        """From 100 to 130 subscribers in 10 days. The channel that hides its subscribers is left out."""
        df = pd.DataFrame({"channel": ["A", "A", "A", "B"], "subscribers": [130, 100, 110, None],
                           "saved_on": pd.to_datetime(["2026-01-11", "2026-01-01", "2026-01-05", "2026-01-01"])})
        rows = channel_growth(df, "subscribers").to_dict("records")
        self.assertEqual(len(rows), 1)
        self.assertEqual([rows[0][c] for c in ("days", "gained", "gained_percent", "gained_per_day")], [10, 30, 30, 3])

    def test_compare_groups(self):
        """Channel 1 has 20% negative comments and channel 2 has 50%. "vs usual" compares inside each channel."""
        df = pd.DataFrame({"post_id": [1, 2, 3], "user_id": [1, 1, 2], "positive": [5, 0, 5],
                           "negative": [0, 4, 5], "comments": [10, 10, 10], "group_name": ["A", "B", "B"]})
        a, b = compare_groups(df).to_dict("records")
        self.assertEqual((a["videos"], a["negative_percent"], a["negative_vs_usual"]), (1, 0, -20))
        self.assertEqual((b["videos"], b["negative_percent"], b["negative_vs_usual"]), (2, 45, 10))   # usual: 35
        self.assertEqual((a["positive_percent"], a["positive_vs_usual"]), (50, 25))

    def test_read_topics(self):
        """Gemini can answer in any order, but every title needs a topic."""
        answers = [{"id": 1, "topic": "game  Tips"}, {"id": 0, "topic": "News"}]
        self.assertEqual(read_topics(answers, 2), ["News", "Game tips"])
        with self.assertRaises(ValueError):
            read_topics(answers, 3)

    def test_full_project_file(self):
        """5_Full_Project.sql must have the same text as files 1-4."""
        full = (ROOT / "sql" / "5_Full_Project.sql").read_text(encoding="utf-8")
        for name in ("1_DDL", "2_View_Procedure_Function_Trigger", "3_DQL", "4_DML"):
            text = (ROOT / "sql" / f"{name}.sql").read_text(encoding="utf-8").strip()
            self.assertTrue(text in full, f"{name}.sql was changed, but 5_Full_Project.sql was not")


class TestSampleDatabase(unittest.TestCase):
    """The views, functions, procedure, triggers and accounts of the sample database."""

    def setUp(self):
        self.con = connect(SAMPLE)
        self.addCleanup(self.con.close)

    def value(self, sql, con=None):
        cur = (con or self.con).cursor()
        cur.execute(sql)
        return cur.fetchall()[0][0]

    def test_engagement_adds_up(self):
        """Engagement of all posts = all likes + comments + shares."""
        parts = "(SELECT COUNT(*) FROM likes) + (SELECT COUNT(*) FROM comments) + (SELECT COUNT(*) FROM shares)"
        self.assertEqual(self.value("SELECT SUM(GetEngagement(post_id)) FROM posts"), self.value(f"SELECT {parts}"))
        self.assertEqual(self.value("SELECT COUNT(*) FROM interactions"), self.value(f"SELECT {parts}"))

    def test_views_add_up(self):
        self.assertEqual(self.value("SELECT SUM(GetViews(post_id)) FROM posts"),
                         self.value("SELECT COUNT(*) FROM post_views"))

    def test_feed(self):
        """The feed has at most 10 posts, the best first, and never the user's own posts."""
        user, name = 3, self.value("SELECT username FROM users WHERE user_id = 3")
        cur = self.con.cursor(dictionary=True)
        cur.callproc("GetFeed", (user, 10))
        rows = next(iter(cur.stored_results())).fetchall()
        self.assertTrue(0 < len(rows) <= 10)
        self.assertNotIn(name, [r["author"] for r in rows])
        scores = [r["score"] for r in rows]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_viewer_cannot_change_data(self):
        with self.assertRaises(mysql.connector.Error) as error:
            self.con.cursor().execute("DELETE FROM users WHERE user_id = -1")   # -1: nobody has this ID
        self.assertEqual(error.exception.errno, 1142)   # 1142 = this account may not do that

    def test_triggers(self):
        """Nobody can follow themselves, and a deleted post is copied to the archive."""
        con = connect(SAMPLE, "social_app", "ChooseNewPassword1!")
        con.autocommit = False   # nothing is saved without COMMIT
        self.addCleanup(con.close)
        self.addCleanup(con.rollback)   # runs before close, also when the test fails
        cur = con.cursor()
        with self.assertRaises(mysql.connector.Error) as error:
            cur.execute("INSERT INTO follows (follower_id, followee_id) VALUES (3, 3)")
        self.assertIn("follow themselves", error.exception.msg)
        post = self.value("SELECT MAX(post_id) FROM posts", con)
        cur.execute("DELETE FROM posts WHERE post_id = %s", (post,))
        self.assertEqual(self.value(f"SELECT COUNT(*) FROM posts_archive WHERE post_id = {post}", con), 1)


class TestPages(unittest.TestCase):
    """Open every page of the app and check that there is no error."""

    def open_pages(self, data):
        at = AppTest.from_file(str(ROOT / "app" / "app.py"), default_timeout=60).run()
        at.sidebar.selectbox(key="dataset").set_value(data).run()
        for page in at.sidebar.radio[0].options:
            with self.subTest(page=page):
                at.sidebar.radio[0].set_value(page).run()
                self.assertEqual([e.value for e in list(at.exception) + list(at.error)], [])
        return at

    def test_sample_pages(self):
        connect(SAMPLE).close()
        self.open_pages("Sample data")

    def test_youtube_pages(self):
        connect(YOUTUBE).close()
        self.open_pages("YouTube (real)")

    def test_youtube_causes(self):
        """Every choice of "What in the video goes with positive or negative comments?" opens."""
        connect(YOUTUBE).close()
        at = AppTest.from_file(str(ROOT / "app" / "app.py"), default_timeout=60).run()
        at.sidebar.selectbox(key="dataset").set_value("YouTube (real)").run()
        page = next(p for p in at.sidebar.radio[0].options if "YouTube" in p)
        at.sidebar.radio[0].set_value(page).run()
        if not [b for b in at.get("button_group") if b.key == "yt_cause"]:
            self.skipTest("there is no YouTube data")
        for look in ("Type", "Length", "Day posted", "Title words", "Topic"):
            with self.subTest(look=look):
                at.button_group(key="yt_cause").set_value(look).run()
                self.assertEqual([e.value for e in list(at.exception) + list(at.error)], [])

    def test_dashboard_numbers(self):
        """The dashboard shows the same number of users as MySQL."""
        con = connect(SAMPLE)
        self.addCleanup(con.close)
        cur = con.cursor()
        cur.execute("SELECT COUNT(*) FROM users")
        users = cur.fetchall()[0][0]
        at = AppTest.from_file(str(ROOT / "app" / "app.py"), default_timeout=60).run()
        self.assertTrue(any(f"<b>{users:,}</b><span>Users</span>" in m.value for m in at.markdown))


if __name__ == "__main__":
    warnings.filterwarnings("ignore")
    unittest.main(verbosity=2, warnings="ignore")
