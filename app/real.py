"""The YouTube page. It reads the database social_media_real (see sql/6_YouTube_Data.sql)."""
import os
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from modern import ACCENTS, AMBER, MINT, bars, draw, has_table, panel

TOOLS = Path(__file__).parent.parent / "tools"
FILES = TOOLS.parent / "my_data" / "youtube"   # get_youtube.py saves its CSV files here
HOW_TO_FILL = "There is no YouTube data yet. Type a channel or video link in the box above and click Download."

RUN_FILE_6 = ("Run sql/6_YouTube_Data.sql in MySQL Workbench (as root) again to turn this on. "
              "It keeps your data. Then download the channel again.")
# Common words that say nothing about the topic
SKIP_WORDS = set("""the and for with from that this was are you your his her him she they them our its not but
    how why what who when where which can will has have had all out about into than then just get got more
    video videos short shorts official part episode vs feat ft""".split())

# Added to SCHEMA in app.py when the AI works with the real data
REAL_SCHEMA = """
IMPORTANT: this database has real YouTube data. Every post is a video, and posts.content is its title.
There can be several channels. A channel is a user who has posts: join posts.user_id to users for its name.
All other users are people who commented.
In comment_sentiment, positive, negative and neutral comments can all have a reason. Filter by sentiment first.
For the top reason of each video use RANK() in a subquery and keep only rnk = 1.
post_totals(post_id, views, likes, comments, fetched_at)  -- the totals YouTube shows for each video
video_types(post_id, video_type['Short','Normal'])  -- a video with no row here has an unknown type. Use LEFT JOIN
video_lengths(post_id, seconds)  -- how long the video is
video_topics(post_id, topic)  -- the topic of the video, chosen by Gemini. Can be empty. Use LEFT JOIN
channels(channel_id, name, youtube_id, user_id)  -- user_id is NULL if the channel's videos were deleted
channel_history(channel_id, saved_on, subscribers, views, videos)  -- the totals of a channel on each day it was saved.
For the current totals use the row with the newest saved_on of that channel. NULL = hidden. Use LEFT JOIN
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
        left, middle, right = st.columns(3)
        first = left.date_input("Posted from (optional)", value=None, max_value=date.today())
        last = middle.date_input("Posted to (optional)", value=None, max_value=date.today())
        most = right.number_input("Most videos of each type", min_value=1, max_value=50, value=15)
        keep = st.radio("Channels already in the app", ["Keep them", "Delete them"], horizontal=True) == "Keep them"
        gemini = st.checkbox("Also label the comments with Gemini (sends the comment texts to Google, "
                             "without usernames)", help="Best for Khmer or mixed comments. It can take several "
                             "minutes. Without it, the English word lists are used. "
                             "It labels every channel in the app that has no saved Gemini labels yet.")
        st.caption("A channel gets its newest Shorts and normal videos, 15 of each if you do not change it. "
                   "With dates, it gets the newest videos posted on those days. Views and likes are always today's "
                   "totals. A video link gets only that video. Each video has up to 100 comments. "
                   "The sample data does not change. Do not click anything else until it finishes.")
        clicked = st.form_submit_button("Download", type="primary")
    if not clicked:
        return
    if not channel.strip():
        st.warning("Type a channel name or a link first.")
        return
    if first and last and first > last:
        st.warning("The first date must be before the last date.")
        return
    dates = [*(["--from", str(first)] if first else []), *(["--to", str(last)] if last else [])]
    with st.status("Downloading from YouTube...") as box:
        # "--" means that everything after it is the name, even if it starts with "-"
        worked, message = run_tool(box, "get_youtube.py", "--videos", str(most), *dates, "--", channel.strip())
        downloaded = message
        if worked:
            box.update(label="Saving in the database...")
            worked, message = run_tool(box, "import_csv.py", str(FILES), "--real", "--save",
                                       *([] if keep else ["--replace"]))
        box.update(label="Download finished" if worked else "Download failed",
                   state="complete" if worked else "error")
    if not worked:
        st.error(f"{message} The data in the app did not change.")
        return
    st.success(f"The download is saved. {downloaded}")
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
                   "You cannot undo it. The sample data, the saved Gemini labels and the channel growth history "
                   "are not deleted. Download a channel again to see its history.",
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


def show_lengths(query, channel):
    """Compare videos by how long they are."""
    with panel("yt_lengths", "Video length", "Averages for each video. Shorts are not counted here"):
        if not has_table(query, "video_lengths"):
            st.info(RUN_FILE_6)
            return
        df = query("""SELECT CASE WHEN l.seconds < 180 THEN 'Under 3 minutes'
                                  WHEN l.seconds < 900 THEN '3 to 15 minutes'
                                  WHEN l.seconds < 3600 THEN '15 to 60 minutes'
                                  ELSE '1 hour or more' END AS video_length, COUNT(*) AS videos,
            CAST(ROUND(AVG(t.views)) AS DOUBLE) AS avg_views, CAST(ROUND(AVG(t.likes)) AS DOUBLE) AS avg_likes,
            CAST(ROUND(AVG(t.comments), 1) AS DOUBLE) AS avg_comments,
            CAST(ROUND(AVG(100 * GetEngagement(p.post_id) / NULLIF(t.views, 0)), 2) AS DOUBLE)
                AS avg_engagement_rate
            FROM posts p JOIN post_totals t ON p.post_id = t.post_id
            JOIN video_lengths l ON p.post_id = l.post_id
            LEFT JOIN video_types v ON p.post_id = v.post_id
            WHERE COALESCE(v.video_type, 'Unknown') <> 'Short' AND p.user_id = COALESCE(%s, p.user_id)
            GROUP BY video_length ORDER BY MIN(l.seconds)""", (channel,))
        if df.empty:
            st.info("There are no video lengths yet. Download the channel again.")
            return
        st.dataframe(df, hide_index=True)
        st.caption("With only a few videos in a group, the averages are not reliable.")


def title_words(title):
    """The different words of a title. Khmer letters (1780-17FF) are kept together."""
    words = re.findall(r"[\w\u1780-\u17FF]+", title.lower().replace("'s", "").replace("\u2019s", ""))
    return {w for w in words if len(w) > 2 and not w.isdecimal() and w not in SKIP_WORDS}


def show_title_words(query, channel):
    """Find the common words in titles, and check if their videos get more views than usual."""
    with panel("yt_words", "Words in titles", "Words used in 2 or more videos. "
               "Compared with usual: 1 = normal views, 2 = twice as many"):
        kind, join = "'Unknown'", ""
        if has_table(query, "video_types"):
            kind, join = "COALESCE(v.video_type, 'Unknown')", "LEFT JOIN video_types v ON p.post_id = v.post_id"
        df = query(f"""SELECT p.user_id, p.content, CAST(t.views AS DOUBLE) AS views, {kind} AS kind
            FROM posts p JOIN post_totals t ON p.post_id = t.post_id {join}
            WHERE t.views IS NOT NULL AND p.user_id = COALESCE(%s, p.user_id)""", (channel,))
        # "Usual" is the average of the same channel and kind, so big channels and Shorts do not change the result
        usual = df.groupby(["user_id", "kind"])["views"].transform("mean")
        df["compared"] = df["views"] / usual.where(usual > 0)
        df["word"] = df["content"].map(lambda title: sorted(title_words(title)))
        words = df.explode("word").groupby("word").agg(
            videos=("views", "size"), avg_views=("views", "mean"), compared_with_usual=("compared", "mean"))
        words = words[words["videos"] >= 2].reset_index()
        if words.empty:
            st.info("No word is used in 2 or more titles.")
            return
        words = words.sort_values(["videos", "compared_with_usual", "word"], ascending=[False, False, True])
        st.dataframe(words.head(15).round({"avg_views": 0, "compared_with_usual": 2}), hide_index=True)
        st.caption("A word does not cause more views. It only shows which topics had more. "
                   "Khmer has no spaces between words, so a whole Khmer phrase counts as one word.")


def channel_growth(df, column):
    """How much one number of each channel grew, from its first saved day to its last."""
    df = df.dropna(subset=column).sort_values("saved_on")   # empty = hidden
    result = df.groupby("channel").agg(first_day=("saved_on", "first"), last_day=("saved_on", "last"),
                                       first_number=(column, "first"), last_number=(column, "last")).reset_index()
    result["days"] = (result["last_day"] - result["first_day"]).dt.days
    result["gained"] = result["last_number"] - result["first_number"]
    start = result["first_number"].where(result["first_number"] > 0)   # do not divide by 0
    result["gained_percent"] = (100 * result["gained"] / start).round(2)
    result["gained_per_day"] = (result["gained"] / result["days"].where(result["days"] > 0)).round(1)
    return result


def show_growth(query, channel):
    """The same channel on different days."""
    with panel("yt_growth", "Channel growth", "How much each channel grew in the last 30 days"):
        if not has_table(query, "channel_history"):
            st.info(RUN_FILE_6)
            return
        if st.button("Save today's numbers", key="yt_update", help="Gets only the totals of each channel from YouTube. "
                     "It is fast. Click it once a day or once a week."):
            with st.status("Asking YouTube...") as box:
                worked, message = run_tool(box, "update_channels.py")
                box.update(label="Finished" if worked else "Failed", state="complete" if worked else "error")
            (st.success if worked else st.error)(message)
        df = query("""SELECT c.name AS channel, h.saved_on, CAST(h.subscribers AS DOUBLE) AS subscribers,
            CAST(h.views AS DOUBLE) AS views, CAST(h.videos AS DOUBLE) AS videos
            FROM channel_history h JOIN channels c ON h.channel_id = c.channel_id
            WHERE c.user_id = COALESCE(%s, c.user_id) AND h.saved_on >= CURDATE() - INTERVAL 30 DAY
            ORDER BY h.saved_on""", (channel,))
        look = st.segmented_control("Number", ["Subscribers", "Views", "Videos"], default="Subscribers",
                                    key="yt_growth_number", label_visibility="collapsed") or "Subscribers"
        column = look.lower()
        df["saved_on"] = pd.to_datetime(df["saved_on"])
        df = df.dropna(subset=column)
        if df.empty:
            st.info("There are no saved numbers yet. Download the channel again.")
            return
        result = channel_growth(df, column)
        if result["days"].max() > 0:
            first = df["channel"].map(result.set_index("channel")["first_number"])
            df["gained"] = df[column] - first   # from 0, so small and big channels fit in one chart
            draw(alt.Chart(df).mark_line(point=True).encode(
                x=alt.X("saved_on:T", title=None, axis=alt.Axis(format="%d %b", tickCount="day", labelOverlap=True)),
                y=alt.Y("gained:Q", title=f"{look} gained"),
                color=alt.Color("channel:N", title=None, scale=alt.Scale(range=ACCENTS)),
                tooltip=["channel", alt.Tooltip("saved_on:T", format="%d %B %Y"), alt.Tooltip(f"{column}:Q", format=","),
                         alt.Tooltip("gained:Q", format=",")]))
        else:
            st.info("Only one day is saved. Save the numbers again on another day to see the growth.")
        for day in ("first_day", "last_day"):
            result[day] = result[day].dt.date
        st.dataframe(result, hide_index=True)
        st.caption("YouTube rounds the subscribers of big channels, so small changes do not show. Views are more exact. "
                   "Numbers older than 30 days are deleted, because of YouTube's rules.")


def compare_groups(df):
    """For each group of videos: the % of positive and negative comments, and how far that is from usual.

    df has one row for each video and group: user_id, positive, negative, comments, group_name.
    "Usual" is the % of the same channel, so a channel with angry viewers does not change the result.
    """
    df = df.copy()
    channels = df.drop_duplicates("post_id").groupby("user_id")[["positive", "negative", "comments"]].sum()
    for name in ("positive", "negative"):   # how many comments we expect if the video is a usual one
        df[f"usual_{name}"] = df["comments"] * df["user_id"].map(channels[name] / channels["comments"])
    result = df.dropna(subset="group_name").groupby("group_name", observed=True).agg(
        videos=("post_id", "size"), comments=("comments", "sum"), positive=("positive", "sum"),
        negative=("negative", "sum"), usual_positive=("usual_positive", "sum"),
        usual_negative=("usual_negative", "sum")).reset_index()
    for name in ("positive", "negative"):
        # + 0.0 shows 0 instead of -0
        result[f"{name}_percent"] = (100 * result[name] / result["comments"]).round(1)
        result[f"{name}_vs_usual"] = (100 * (result[name] - result[f"usual_{name}"]) / result["comments"]).round(1) + 0.0
    return result[["group_name", "videos", "comments", "positive_percent", "positive_vs_usual",
                   "negative_percent", "negative_vs_usual"]]


def show_find_topics(missing):
    """The button that asks Gemini for the topics. Nothing is sent before the click."""
    st.info(f"{missing} videos have no topic yet. Gemini can choose one from each title.")
    if not st.button("Find topics with Gemini (sends the video titles to Google)", key="yt_topics"):
        return
    with st.status("Asking Gemini...") as box:
        worked, message = run_tool(box, "label_topics.py")
        box.update(label="Topics finished" if worked else "Topics failed", state="complete" if worked else "error")
    if worked:
        st.rerun()   # show the new topics
    st.error(message)


def show_causes(query, channel):
    """What do videos with more positive or negative comments have in common?"""
    with panel("yt_causes", "What in the video goes with positive or negative comments?",
               "% of the saved comments. vs usual: +5 = 5 points more than the same channel's normal %"):
        look = st.segmented_control("Look at", ["Type", "Length", "Day posted", "Title words", "Topic"],
                                    default="Type", key="yt_cause", label_visibility="collapsed") or "Type"
        kind = length = topic = "NULL"   # an older database does not have these tables
        joins = ""
        if has_table(query, "video_types"):
            kind, joins = "v.video_type", "LEFT JOIN video_types v ON p.post_id = v.post_id "
        if has_table(query, "video_lengths"):
            length, joins = "l.seconds", joins + "LEFT JOIN video_lengths l ON p.post_id = l.post_id "
        if has_table(query, "video_topics"):
            topic, joins = "o.topic", joins + "LEFT JOIN video_topics o ON p.post_id = o.post_id"
        elif look == "Topic":
            st.info("Run sql/6_YouTube_Data.sql in MySQL Workbench (as root) again to turn this on. "
                    "It keeps your data.")
            return
        df = query(f"""SELECT p.post_id, p.user_id, p.content, WEEKDAY(p.created_at) AS day,
            {kind} AS kind, {length} AS seconds, {topic} AS topic,
            CAST(s.positive AS DOUBLE) AS positive, CAST(s.negative AS DOUBLE) AS negative,
            CAST(s.positive + s.negative + s.neutral AS SIGNED) AS comments
            FROM posts p JOIN post_sentiment s ON p.post_id = s.post_id {joins}
            WHERE p.user_id = COALESCE(%s, p.user_id)""", (channel,))
        if df.empty:
            st.info("There are no labelled comments yet.")
            return

        if look == "Type":
            df["group_name"] = df["kind"].fillna("Unknown")
        elif look == "Length":   # not for Shorts: they are all short, so they would only repeat "Type"
            df["group_name"] = pd.cut(df["seconds"].astype(float).where(df["kind"] != "Short"),
                                      [0, 180, 900, 3600, float("inf")], right=False,
                                      labels=["Under 3 minutes", "3 to 15 minutes", "15 to 60 minutes",
                                              "1 hour or more"])
        elif look == "Day posted":
            days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
            df["group_name"] = pd.Categorical.from_codes(df["day"].astype(int), days)   # keeps Monday first
        elif look == "Topic":
            if df["topic"].isna().any():
                show_find_topics(int(df["topic"].isna().sum()))
            if df["topic"].isna().all():
                return
            df["group_name"] = df["topic"]
        else:   # a video is in one group for each word of its title
            df["group_name"] = df["content"].map(lambda title: sorted(title_words(title)))
            df = df.explode("group_name")

        result = compare_groups(df)
        if look == "Title words":
            result = result[result["videos"] >= 2].sort_values(["negative_vs_usual", "group_name"],
                                                               ascending=[False, True])
        if result.empty:
            st.info("No word is used in 2 or more titles." if look == "Title words" else
                    "There are no video lengths yet. Download the channel again.")
            return
        st.dataframe(result.rename(columns={"group_name": look.lower().replace(" ", "_")}), hide_index=True)
        st.caption("This shows a link, not the cause: something else in the videos can be the real reason. "
                   "Groups with few videos or comments can be luck. Click a column name to sort."
                   + {"Length": " Shorts are not counted here.",
                      "Topic": " Gemini chose the topics from the titles, so some can be wrong."}.get(look, ""))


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
        # MAX: every row of a channel has the same number of subscribers
        columns = join = ""
        if has_table(query, "channel_history"):
            columns = """MAX(n.subscribers) AS subscribers,
                CAST(ROUND(100 * AVG(t.views) / NULLIF(MAX(n.subscribers), 0), 1) AS DOUBLE)
                    AS views_per_100_subscribers,"""
            join = """LEFT JOIN channels c ON u.user_id = c.user_id
                LEFT JOIN channel_history n ON c.channel_id = n.channel_id AND n.saved_on =
                (SELECT MAX(saved_on) FROM channel_history WHERE channel_id = c.channel_id)"""   # the newest day
        st.dataframe(query(f"""SELECT u.username AS channel, COUNT(*) AS videos, {columns}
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
            LEFT JOIN post_sentiment s ON p.post_id = s.post_id {join}
            GROUP BY u.user_id, u.username ORDER BY avg_views DESC, u.username"""), hide_index=True)
        if columns:
            st.caption("views_per_100_subscribers = average views of a video for every 100 subscribers, so small and "
                       "big channels can be compared. YouTube rounds big numbers. Empty = hidden, or the channel was "
                       "downloaded before this was added: download it again.")
        else:
            st.info(RUN_FILE_6)

    show_growth(query, channel)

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
            st.info(RUN_FILE_6)

    show_lengths(query, channel)
    show_title_words(query, channel)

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

    show_causes(query, channel)
