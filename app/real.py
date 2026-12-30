"""The YouTube page. It reads the database social_media_real (see sql/6_YouTube_Data.sql)."""
import os
import subprocess
import sys
from pathlib import Path

import altair as alt
import streamlit as st

from modern import ACCENTS, AMBER, MINT, bars, draw, has_table, panel

TOOLS = Path(__file__).parent.parent / "tools"
FILES = TOOLS.parent / "my_data" / "youtube"   # get_youtube.py saves its CSV files here
HOW_TO_FILL = "There is no YouTube data yet. Type a channel or video link in the box above and click Download."

# Added to SCHEMA in app.py when the AI works with the real data
REAL_SCHEMA = """
IMPORTANT: this database has real YouTube data. Every post is a video, and posts.content is its title.
There can be several channels. A channel is a user who has posts: join posts.user_id to users for its name.
All other users are people who commented.
In comment_sentiment, positive, negative and neutral comments can all have a reason. Filter by sentiment first.
For the top reason of each video use RANK() in a subquery and keep only rnk = 1.
post_totals(post_id, views, likes, comments, fetched_at)  -- the totals YouTube shows for each video
video_types(post_id, video_type['Short','Normal'])  -- a video with no row here has an unknown type. Use LEFT JOIN
GetViews(post_id) and GetEngagement(post_id) read post_totals. Engagement = likes + comments.
The table comments has only the newest comments of each video. For the total number use post_totals.comments.
likes, shares, follows, hashtags and post_hashtags are EMPTY.
post_views, posts_archive and comments_archive do NOT exist here. Never use them."""


def run_tool(box, name, *options):
    """Run one script from the folder tools and show its messages. Returns (worked, last message)."""
    last = ""
    # A list, not one text, so a channel name can never run as a command
    tool = subprocess.Popen([sys.executable, "-u", str(TOOLS / name), *options],
                            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            encoding="utf-8", errors="replace", env={**os.environ, "PYTHONUTF8": "1"})
    try:
        for line in tool.stdout:   # each message appears as soon as the script prints it
            if line.strip():
                last = line.strip()
                box.text(last)
        return tool.wait() == 0, last
    finally:
        tool.kill()   # only matters if the page is closed or changed before the script ends


def show_download(empty):
    """Download a channel or one video, like Get YouTube Channel.bat. It runs the same scripts."""
    with st.expander("Get a YouTube channel or video", expanded=empty), st.form("yt_download"):
        channel = st.text_input("Channel name or link, or a video link",
                                placeholder="@name or https://www.youtube.com/watch?v=...")
        keep = st.radio("Channels already in the app", ["Keep them", "Delete them"], horizontal=True) == "Keep them"
        gemini = st.checkbox("Also label the comments with Gemini (sends the comment texts to Google, "
                             "without usernames)", help="Best for Khmer or mixed comments. It can take several "
                             "minutes. Without it, the English word lists are used. "
                             "It labels every channel in the app that has no saved Gemini labels yet.")
        st.caption("A channel gets its newest 15 Shorts and 15 normal videos. A video link gets only that "
                   "video. Each video has up to 100 comments. "
                   "The sample data does not change. Do not click anything else until it finishes.")
        clicked = st.form_submit_button("Download", type="primary")
    if not clicked:
        return
    if not channel.strip():
        st.warning("Type a channel name or a link first.")
        return
    with st.status("Downloading from YouTube...") as box:
        # "--" means that everything after it is the name, even if it starts with "-"
        worked, message = run_tool(box, "get_youtube.py", "--", channel.strip())
        if worked:
            box.update(label="Saving in the database...")
            worked, message = run_tool(box, "import_csv.py", str(FILES), "--real", "--save",
                                       *([] if keep else ["--replace"]))
        box.update(label="Download finished" if worked else "Download failed",
                   state="complete" if worked else "error")
    if not worked:
        st.error(f"{message} The data in the app did not change.")
        return
    st.success("The download is saved.")
    if gemini:
        with st.status("Labelling with Gemini...") as box:
            worked, message = run_tool(box, "label_gemini.py")
            box.update(label="Gemini finished" if worked else "Gemini failed",
                       state="complete" if worked else "error")
        (st.info if worked else st.warning)(message)


def show_delete(delete_all):
    """Delete every channel. The button only works after the box is ticked."""
    with st.expander("Delete all YouTube data"):
        st.warning("This deletes **every channel**, with all its videos and comments, from the database. "
                   "You cannot undo it. The sample data and the saved Gemini labels are not deleted.",
                   icon="⚠️")
        sure = st.checkbox("I understand. Delete all YouTube data.", key="yt_sure")
        if st.button("Delete all", type="primary", disabled=not sure, key="yt_delete"):
            delete_all()
            st.session_state.yt_deleted = True   # remember the message, because the page starts again
            st.rerun()


def choose_channel(query):
    """The Show list, used on the YouTube and Sentiment pages. Returns a user_id, or None for all channels."""
    names = query("""SELECT user_id, username FROM users
        WHERE user_id IN (SELECT user_id FROM posts) ORDER BY username""")
    ids = {name: int(i) for i, name in zip(names["user_id"], names["username"])}
    if st.session_state.get("yt_channel") not in ids:   # for example, the channel was deleted
        st.session_state.yt_channel = "All channels"
    return ids.get(st.selectbox("Show", ["All channels", *ids], key="yt_channel"))


def show_youtube(query, delete_all):
    st.header("YouTube data")
    if st.session_state.pop("yt_deleted", False):
        st.success("All YouTube data was deleted.")
    show_download(empty=query("SELECT post_id FROM posts LIMIT 1").empty)
    if query("SELECT post_id FROM posts LIMIT 1").empty:   # ask again: a download may have just finished
        st.info(HOW_TO_FILL)
        return
    show_delete(delete_all)

    # None means all channels: COALESCE(NULL, p.user_id) is p.user_id, so every row passes the filter
    channel = choose_channel(query)
    t = query("""SELECT COUNT(*) AS Videos, COALESCE(SUM(t.views), 0) AS Views, COALESCE(SUM(t.likes), 0) AS Likes,
        COALESCE(SUM(t.comments), 0) AS Comments, MAX(t.fetched_at) AS fetched
        FROM post_totals t JOIN posts p ON t.post_id = p.post_id
        WHERE p.user_id = COALESCE(%s, p.user_id)""", (channel,))
    with panel("yt_totals", "Overview", "Totals of the downloaded videos"):
        tiles = "".join(f'<div class="tile"><b style="color:{color}">{int(t[name][0]):,}</b>'
                        f'<span>{name}</span></div>'
                        for name, color in zip(("Videos", "Views", "Likes", "Comments"), ACCENTS))
        st.markdown(f'<div class="tiles">{tiles}</div>', unsafe_allow_html=True)
        saved = int(query("""SELECT COUNT(*) AS n FROM comments c JOIN posts p ON c.post_id = p.post_id
            WHERE p.user_id = COALESCE(%s, p.user_id)""", (channel,))["n"][0])
        st.caption(f"Downloaded on {t['fetched'][0]:%d %B %Y}, with the newest {saved:,} comments.")

    with panel("yt_channels", "Compare channels", "Always shows every channel. Averages are for each video. "
               "Positive and negative = % of the saved comments"):
        st.dataframe(query("""SELECT u.username AS channel, COUNT(*) AS videos,
            CAST(ROUND(AVG(t.views)) AS DOUBLE) AS avg_views, CAST(ROUND(AVG(t.likes)) AS DOUBLE) AS avg_likes,
            CAST(ROUND(AVG(t.comments), 1) AS DOUBLE) AS avg_comments,
            CAST(ROUND(AVG(100 * GetEngagement(p.post_id) / NULLIF(t.views, 0)), 2) AS DOUBLE)
                AS avg_engagement_rate,
            CAST(ROUND(100 * SUM(s.positive) / SUM(s.positive + s.negative + s.neutral), 1) AS DOUBLE)
                AS positive_percent,
            CAST(ROUND(100 * SUM(s.negative) / SUM(s.positive + s.negative + s.neutral), 1) AS DOUBLE)
                AS negative_percent
            FROM users u JOIN posts p ON u.user_id = p.user_id
            JOIN post_totals t ON p.post_id = t.post_id
            LEFT JOIN post_sentiment s ON p.post_id = s.post_id
            GROUP BY u.user_id, u.username ORDER BY avg_views DESC, u.username"""), hide_index=True)

    with panel("yt_types", "Shorts and normal videos", "Averages for each video. "
               "Positive and negative = % of the saved comments"):
        if has_table(query, "video_types"):
            st.dataframe(query("""SELECT COALESCE(v.video_type, 'Unknown') AS video_type, COUNT(*) AS videos,
                DATE(MIN(p.created_at)) AS oldest_video,
                CAST(ROUND(AVG(t.views)) AS DOUBLE) AS avg_views, CAST(ROUND(AVG(t.likes)) AS DOUBLE) AS avg_likes,
                CAST(ROUND(AVG(t.comments), 1) AS DOUBLE) AS avg_comments,
                CAST(ROUND(AVG(100 * GetEngagement(p.post_id) / NULLIF(t.views, 0)), 2) AS DOUBLE)
                    AS avg_engagement_rate,
                CAST(ROUND(100 * SUM(s.positive) / SUM(s.positive + s.negative + s.neutral), 1) AS DOUBLE)
                    AS positive_percent,
                CAST(ROUND(100 * SUM(s.negative) / SUM(s.positive + s.negative + s.neutral), 1) AS DOUBLE)
                    AS negative_percent
                FROM posts p JOIN post_totals t ON p.post_id = t.post_id
                LEFT JOIN video_types v ON p.post_id = v.post_id
                LEFT JOIN post_sentiment s ON p.post_id = s.post_id
                WHERE p.user_id = COALESCE(%s, p.user_id)
                GROUP BY COALESCE(v.video_type, 'Unknown') ORDER BY video_type""", (channel,)), hide_index=True)
            st.caption("Unknown = downloaded before this table was added, or YouTube did not say. "
                       "Older videos had more time to get views, so check the oldest date before you compare.")
        else:
            st.info("Run sql/6_YouTube_Data.sql in MySQL Workbench (as root) again to turn this on. "
                    "It keeps your data. Then download the channel again.")

    with panel("yt_top", "Most viewed videos", "Engagement rate = (likes + comments) / views, in %"):
        st.dataframe(query("""SELECT p.content AS video, u.username AS channel, p.created_at AS posted,
            t.views, t.likes, t.comments,
            CAST(ROUND(100 * GetEngagement(p.post_id) / NULLIF(t.views, 0), 2) AS DOUBLE) AS engagement_rate
            FROM posts p JOIN post_totals t ON p.post_id = t.post_id JOIN users u ON p.user_id = u.user_id
            WHERE p.user_id = COALESCE(%s, p.user_id)
            ORDER BY t.views DESC, p.post_id LIMIT 10""", (channel,)), hide_index=True)

    left, right = st.columns(2)
    with left, panel("yt_days", "Views by weekday", "Average views of videos posted on each day"):
        draw(bars(query("""SELECT LEFT(DAYNAME(p.created_at), 3) AS day, CAST(AVG(t.views) AS DOUBLE) AS views,
            COUNT(*) AS videos FROM posts p JOIN post_totals t ON p.post_id = t.post_id
            WHERE p.user_id = COALESCE(%s, p.user_id)
            GROUP BY WEEKDAY(p.created_at), day ORDER BY WEEKDAY(p.created_at)""", (channel,)), "day", "views", MINT))
    with right, panel("yt_reasons", "Reasons", "Number of comments for each reason"):
        choice = st.segmented_control("Comments", ["positive", "negative", "neutral"], default="positive",
                                      key="yt_reason", label_visibility="collapsed") or "positive"
        df = query("""SELECT COALESCE(s.reason, 'no reason yet') AS reason, COUNT(*) AS comments
            FROM comment_sentiment s JOIN comments c ON s.comment_id = c.comment_id
            JOIN posts p ON c.post_id = p.post_id
            WHERE s.sentiment = %s AND p.user_id = COALESCE(%s, p.user_id)
            GROUP BY COALESCE(s.reason, 'no reason yet') ORDER BY comments DESC, reason""", (choice, channel))
        # Bars from left to right, because the reasons are too long to fit under upright bars
        draw(alt.Chart(df).mark_bar(color=AMBER, cornerRadius=6, size=14).encode(
            x=alt.X("comments:Q", title=None), y=alt.Y("reason:N", sort=None, title=None,
                                                       axis=alt.Axis(labelLimit=200)),
            tooltip=["reason", "comments"]))

    with panel("yt_groups", "What makes a video negative?",
               "Negative = more negative than positive comments. Mixed = the same number"):
        st.dataframe(query("""SELECT s.video_group, COUNT(*) AS videos,
            CAST(ROUND(AVG(t.views)) AS DOUBLE) AS avg_views, CAST(ROUND(AVG(t.likes)) AS DOUBLE) AS avg_likes,
            CAST(ROUND(AVG(t.comments), 1) AS DOUBLE) AS avg_comments,
            CAST(ROUND(AVG(100 * GetEngagement(t.post_id) / NULLIF(t.views, 0)), 2) AS DOUBLE)
                AS avg_engagement_rate
            FROM (SELECT post_id, CASE WHEN negative > positive THEN 'Negative'
                                       WHEN positive > negative THEN 'Positive' ELSE 'Mixed' END AS video_group
                  FROM post_sentiment) s
            JOIN post_totals t ON s.post_id = t.post_id JOIN posts p ON s.post_id = p.post_id
            WHERE p.user_id = COALESCE(%s, p.user_id)
            GROUP BY s.video_group ORDER BY s.video_group""", (channel,)), hide_index=True)
        st.caption("With only a few videos in a group, the averages are not reliable.")
