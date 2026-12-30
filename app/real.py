"""The YouTube page. It reads the database social_media_real (see sql/6_Real_Data.sql)."""
import altair as alt
import streamlit as st

from modern import ACCENTS, AMBER, MINT, bars, draw, panel

HOW_TO_FILL = ("There is no YouTube data yet. In PowerShell, inside the main folder, run "
               "`python tools/get_youtube.py ChannelName`, then "
               "`python tools/import_csv.py my_data/youtube --real --replace --save`.")

# Added to SCHEMA in app.py when the AI works with the real data
REAL_SCHEMA = """
IMPORTANT: this database has real YouTube data. Every post is a video, and posts.content is its title.
In comment_sentiment, positive, negative and neutral comments can all have a reason. Filter by sentiment first.
For the top reason of each video use RANK() in a subquery and keep only rnk = 1.
post_totals(post_id, views, likes, comments, fetched_at)  -- the totals YouTube shows for each video
GetViews(post_id) and GetEngagement(post_id) read post_totals. Engagement = likes + comments.
The table comments has only the newest comments of each video. For the total number use post_totals.comments.
likes, shares, follows, hashtags and post_hashtags are EMPTY.
post_views, posts_archive and comments_archive do NOT exist here. Never use them."""


def show_youtube(query):
    st.header("YouTube data")
    t = query("""SELECT COUNT(*) AS Videos, COALESCE(SUM(views), 0) AS Views, COALESCE(SUM(likes), 0) AS Likes,
        COALESCE(SUM(comments), 0) AS Comments, MAX(fetched_at) AS fetched FROM post_totals""")
    if not int(t["Videos"][0]):
        st.info(HOW_TO_FILL)
        return
    with panel("yt_totals", "Overview", "Totals of the downloaded videos"):
        tiles = "".join(f'<div class="tile"><b style="color:{color}">{int(t[name][0]):,}</b>'
                        f'<span>{name}</span></div>'
                        for name, color in zip(("Videos", "Views", "Likes", "Comments"), ACCENTS))
        st.markdown(f'<div class="tiles">{tiles}</div>', unsafe_allow_html=True)
        saved = int(query("SELECT COUNT(*) AS n FROM comments")["n"][0])
        st.caption(f"Downloaded on {t['fetched'][0]:%d %B %Y}, with the newest {saved:,} comments.")

    with panel("yt_top", "Most viewed videos", "Engagement rate = (likes + comments) / views, in %"):
        st.dataframe(query("""SELECT p.content AS video, p.created_at AS posted, t.views, t.likes, t.comments,
            CAST(ROUND(100 * GetEngagement(p.post_id) / NULLIF(t.views, 0), 2) AS DOUBLE) AS engagement_rate
            FROM posts p JOIN post_totals t ON p.post_id = t.post_id
            ORDER BY t.views DESC, p.post_id LIMIT 10"""), hide_index=True)

    left, right = st.columns(2)
    with left, panel("yt_days", "Views by weekday", "Average views of videos posted on each day"):
        draw(bars(query("""SELECT LEFT(DAYNAME(p.created_at), 3) AS day, CAST(AVG(t.views) AS DOUBLE) AS views,
            COUNT(*) AS videos FROM posts p JOIN post_totals t ON p.post_id = t.post_id
            GROUP BY WEEKDAY(p.created_at), day ORDER BY WEEKDAY(p.created_at)"""), "day", "views", MINT))
    with right, panel("yt_reasons", "Reasons", "Number of comments for each reason"):
        choice = st.segmented_control("Comments", ["positive", "negative", "neutral"], default="positive",
                                      key="yt_reason", label_visibility="collapsed") or "positive"
        df = query("""SELECT COALESCE(reason, 'no reason yet') AS reason, COUNT(*) AS comments
            FROM comment_sentiment WHERE sentiment = %s
            GROUP BY COALESCE(reason, 'no reason yet') ORDER BY comments DESC, reason""", (choice,))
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
            JOIN post_totals t ON s.post_id = t.post_id
            GROUP BY s.video_group ORDER BY s.video_group"""), hide_index=True)
        st.caption("With only a few videos in a group, the averages are not reliable.")
