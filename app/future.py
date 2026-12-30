"""Pages for the future work. They need the newer tables from sql/1_DDL.sql."""
from html import escape

import altair as alt
import pandas as pd
import streamlit as st

from modern import AMBER, MINT, OLD_DATABASE, bars, draw, has_table, panel
from real import choose_channel

RED, GREY = "#F28B82", "#8E8F9B"


def show_sentiment(query, real=False):
    st.header("Sentiment")
    if not has_table(query, "post_sentiment"):
        st.info(OLD_DATABASE)
        return
    # Only the real data has channels. None means all posts, because COALESCE(NULL, p.user_id) is p.user_id
    channel = choose_channel(query) if real else None
    t = query("""SELECT COALESCE(SUM(s.sentiment = 'positive'), 0) AS Positive,
        COALESCE(SUM(s.sentiment = 'negative'), 0) AS Negative,
        COALESCE(SUM(s.sentiment = 'neutral'), 0) AS Neutral,
        COUNT(*) - COUNT(s.comment_id) AS unlabelled
        FROM comments c JOIN posts p ON c.post_id = p.post_id
        LEFT JOIN comment_sentiment s ON c.comment_id = s.comment_id
        WHERE p.user_id = COALESCE(%s, p.user_id)""", (channel,))
    with panel("feelings", "Comments", "How people react to posts"):
        tiles = "".join(
            f'<div class="tile"><b style="color:{color}">{int(t[name][0]):,}</b><span>{name}</span></div>'
            for name, color in (("Positive", MINT), ("Negative", RED), ("Neutral", GREY)))
        st.markdown(f'<div class="tiles">{tiles}</div>', unsafe_allow_html=True)
        if int(t["unlabelled"][0]):
            st.caption(f"{int(t['unlabelled'][0])} newer comments have no label, so they are not counted.")

    left, right = st.columns(2)
    with left, panel("by_type", "Positive and negative by post type", "Number of comments"):
        df = query("""SELECT p.post_type, s.sentiment, COUNT(*) AS comments
            FROM comment_sentiment s JOIN comments c ON s.comment_id = c.comment_id
            JOIN posts p ON c.post_id = p.post_id
            WHERE s.sentiment <> 'neutral' AND p.user_id = COALESCE(%s, p.user_id)
            GROUP BY p.post_type, s.sentiment""", (channel,))
        draw(alt.Chart(df).mark_bar(cornerRadius=6).encode(
            x=alt.X("post_type:N", title=None, axis=alt.Axis(labelAngle=0)),
            xOffset=alt.XOffset("sentiment:N", sort=["positive", "negative"]),
            y=alt.Y("comments:Q", title=None), tooltip=["post_type", "sentiment", "comments"],
            color=alt.Color("sentiment:N", title=None, legend=alt.Legend(orient="bottom"),
                            scale=alt.Scale(domain=["positive", "negative"], range=[MINT, RED]))))
    with right, panel("reasons", "Why comments are negative", "Number of comments for each reason"):
        draw(bars(query("""SELECT s.reason, COUNT(*) AS comments
            FROM comment_sentiment s JOIN comments c ON s.comment_id = c.comment_id
            JOIN posts p ON c.post_id = p.post_id
            WHERE s.sentiment = 'negative' AND p.user_id = COALESCE(%s, p.user_id)
            GROUP BY s.reason ORDER BY comments DESC, s.reason""", (channel,)),
            "reason", "comments", AMBER))

    with panel("worst", "Most negative posts", "Top 10, with the reasons"):
        st.dataframe(query("""SELECT ps.post_id, p.post_type, p.content, ps.positive, ps.negative,
            ps.neutral, ps.negative_percent,
            (SELECT GROUP_CONCAT(DISTINCT s.reason ORDER BY s.reason SEPARATOR ', ')
             FROM comments c JOIN comment_sentiment s ON c.comment_id = s.comment_id
             WHERE c.post_id = ps.post_id AND s.sentiment = 'negative') AS reasons
            FROM post_sentiment ps JOIN posts p ON ps.post_id = p.post_id
            WHERE ps.negative > 0 AND p.user_id = COALESCE(%s, p.user_id)
            ORDER BY ps.negative DESC, ps.negative_percent DESC, ps.post_id LIMIT 10""", (channel,)), hide_index=True)
    st.caption("The labels are made automatically (word lists or Gemini), so some are wrong. "
               "Read a few comments to check them."
               if real else "The negative comments are made up for this project, so this page shows "
                            "the method, not real findings.")


def show_archive(query):
    """The Archive tab in Manage data. Triggers in MySQL fill these tables."""
    if not has_table(query, "posts_archive"):
        st.info(OLD_DATABASE)
        return
    st.caption("MySQL triggers copy posts and comments here before they are deleted. Newest first.")
    st.subheader("Deleted posts")
    st.dataframe(query("""SELECT a.post_id, COALESCE(u.username, '(deleted user)') AS author, a.content,
        a.post_type, a.engagement, a.views, a.created_at, a.deleted_at
        FROM posts_archive a LEFT JOIN users u ON a.user_id = u.user_id
        ORDER BY a.deleted_at DESC, a.archive_id DESC LIMIT 100"""), hide_index=True)
    st.subheader("Deleted comments")
    st.dataframe(query("""SELECT a.comment_id, a.post_id, COALESCE(u.username, '(deleted user)') AS author,
        a.comment_text, a.created_at, a.deleted_at
        FROM comments_archive a LEFT JOIN users u ON a.user_id = u.user_id
        ORDER BY a.deleted_at DESC, a.archive_id DESC LIMIT 100"""), hide_index=True)


def show_feed(query, connect):
    """The best 10 posts for one user, from the procedure GetFeed."""
    st.header("Feed")
    if not len(query("""SELECT 1 FROM information_schema.routines
                        WHERE routine_schema = DATABASE() AND routine_name = 'GetFeed'""")):
        st.info(OLD_DATABASE)
        return
    uid = int(st.number_input("User ID", 1, value=3, step=1, key="feed_user"))
    user = query("SELECT username FROM users WHERE user_id = %s", (uid,))
    if user.empty:
        st.warning("There is no user with this ID.")
        return
    con = connect()
    try:
        cur = con.cursor()
        cur.callproc("GetFeed", (uid, 10))
        for r in cur.stored_results():
            df = pd.DataFrame(r.fetchall(), columns=r.column_names)
    finally:
        con.close()
    with panel("feed", f"Top 10 posts for {escape(user['username'][0])}", "Highest score first"):
        st.dataframe(df, hide_index=True)
    with st.expander("How is the score calculated?"):
        st.markdown("""
- **+10** if the user follows the author
- **+5** for each hashtag of the post that is one of the user's 3 most-liked hashtags
- **+ engagement / 5**, so popular posts go up a little
- **-1** for every 30 days of age, at most 10 (counted from the newest post)

The user's own posts are never shown.""")
