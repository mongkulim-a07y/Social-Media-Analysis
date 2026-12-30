from html import escape
from pathlib import Path

import altair as alt
import streamlit as st

MINT, AMBER, PINK, SKY, LILAC = "#A9DFD8", "#FCB859", "#F2C8ED", "#28AEF3", "#B7A6F6"
ACCENTS = [MINT, AMBER, PINK, SKY, LILAC]
OLD_DATABASE = ("Your database is an older version without this part. To add it, run sql/1_DDL.sql and then "
                "sql/2_View_Procedure_Function_Trigger.sql in MySQL Workbench (as root). "
                "WARNING: this deletes your changes and builds the sample data again.")

THEME = """[theme]
base="dark"
primaryColor="#A9DFD8"
backgroundColor="#171821"
secondaryBackgroundColor="#21222D"
textColor="#F2F2F5"
"""

CSS = """<style>
.block-container {padding-top: 3rem; max-width: 1200px;}
[data-testid="stAppDeployButton"] {display: none;}
[data-testid="stSidebar"] {background: #1C1D27; border: none;}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p {font-size: 1.15rem; font-weight: 700;}
[data-testid="stSidebar"] [role="radiogroup"] {gap: 0.4rem; margin-top: 1rem;}
[data-testid="stSidebar"] [role="radiogroup"] label {width: 100%; padding: 0.7rem 1rem;
    border-radius: 12px; color: #8E8F9B;}
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child:not(:has(p)) {display: none;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {background: #A9DFD8;}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p {color: #171821; font-weight: 700;}
[class*="st-key-card"], [data-testid="stForm"] {background: #21222D;
    border: 1px solid #2B2C39; border-radius: 16px; padding: 1.2rem;}
.title {font-size: 1.15rem; font-weight: 700; margin-bottom: 0.1rem;}
.sub {color: #8E8F9B; font-size: 0.85rem; margin-bottom: 0.8rem;}
.tiles {display: grid; grid-template-columns: repeat(auto-fit, minmax(110px, 1fr)); gap: 0.8rem;}
.tile {background: #171821; border-radius: 12px; padding: 1rem;}
.tile i {font-style: normal; font-size: 1.5rem;}
.tile b {display: block; font-size: 1.6rem; margin-top: 0.4rem;}
.tile span {color: #B9BAC4; font-size: 0.85rem;}
.row {display: grid; grid-template-columns: 2rem 9rem 1fr 4rem; gap: 0.8rem;
    align-items: center; padding: 0.65rem 0; border-top: 1px solid #2B2C39;}
.bar {background: #2B2C39; border-radius: 9px; height: 6px;}
.bar div {height: 6px; border-radius: 9px;}
.badge {border: 1px solid; border-radius: 8px; text-align: center; font-size: 0.85rem;}
</style>"""


def apply_style():
    path = Path(__file__).parent.parent / ".streamlit" / "config.toml"
    path.parent.mkdir(exist_ok=True)
    if not path.exists() or path.read_text() != THEME:
        path.write_text(THEME)   # colours apply after the app is restarted
    st.markdown(CSS, unsafe_allow_html=True)


def panel(key, title, subtitle):
    box = st.container(border=True, key="card_" + key)
    box.markdown(f'<div class="title">{title}</div><div class="sub">{subtitle}</div>',
                 unsafe_allow_html=True)
    return box


def draw(chart, height=240):
    st.altair_chart(chart.properties(height=height, background="transparent"), width="stretch")


def bars(df, x, y, color):
    return alt.Chart(df).mark_bar(color=color, cornerRadius=6, size=14).encode(
        x=alt.X(f"{x}:N", sort=None, title=None, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{y}:Q", title=None), tooltip=[x, y])


def area(df, x, y, color):
    fade = alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0, stops=[
        alt.GradientStop(color="#21222D", offset=0), alt.GradientStop(color=color, offset=1)])
    return alt.Chart(df).mark_area(color=fade, line={"color": color}, point={"color": color}).encode(
        x=alt.X(f"{x}:O", title=None), y=alt.Y(f"{y}:Q", title=None), tooltip=[x, y])


def has_table(query, name):
    """True if the table or view exists. An older database does not have the newer parts."""
    return len(query("""SELECT 1 FROM information_schema.tables
        WHERE table_schema = DATABASE() AND table_name = %s""", (name,))) > 0


def show_dashboard(query):
    has_views = has_table(query, "post_views")
    left, right = st.columns([2, 1])
    with left, panel("overview", "Overview", "Social media activity summary"):
        t = query("""SELECT (SELECT COUNT(*) FROM users) AS Users,
            (SELECT COUNT(*) FROM posts) AS Posts,
            (SELECT COUNT(*) FROM interactions) AS Interactions,
            (SELECT COUNT(*) FROM follows) AS Follows"""
            + (", (SELECT COUNT(*) FROM post_views) AS Views" if has_views else ""))
        tiles = "".join(
            f'<div class="tile"><i style="color:{color}">{icon}</i>'
            f'<b>{int(t[name][0]):,}</b><span>{name}</span></div>'
            for name, icon, color in zip(t.columns, "☻✎♥✚◉", ACCENTS))
        st.markdown(f'<div class="tiles">{tiles}</div>', unsafe_allow_html=True)
    with right, panel("mix", "Interaction mix", "Likes, comments and shares"):
        df = query("""SELECT interaction_type AS type, COUNT(*) AS total
                      FROM interactions GROUP BY interaction_type""")
        draw(alt.Chart(df).mark_arc(innerRadius=50, cornerRadius=6, padAngle=0.03).encode(
            theta="total:Q", tooltip=["type", "total"],
            color=alt.Color("type:N", title=None, legend=alt.Legend(orient="bottom"),
                            scale=alt.Scale(range=[MINT, AMBER, PINK]))), 165)

    left, right = st.columns([2, 1])
    with left, panel("top", "Top users", "Ranked by engagement received"):
        df = query("""SELECT username, engagement_received AS total FROM user_summary
                      ORDER BY total DESC, username LIMIT 5""")
        highest = max(int(df["total"].max()), 1) if len(df) else 1
        rows = ""
        for i, r in enumerate(df.itertuples()):
            color = ACCENTS[i % 4]
            rows += (f'<div class="row"><span>{i + 1:02}</span><span>{escape(r.username)}</span>'
                     f'<div class="bar"><div style="width:{100 * r.total / highest:.0f}%;'
                     f'background:{color}"></div></div>'
                     f'<span class="badge" style="color:{color}">{r.total}</span></div>')
        st.markdown(rows, unsafe_allow_html=True)
    with right, panel("type", "Post types", "Average engagement"):
        df = query("""SELECT post_type, CAST(AVG(GetEngagement(post_id)) AS DOUBLE) AS average
                      FROM posts GROUP BY post_type""")
        draw(bars(df, "post_type", "average", MINT))

    left, right = st.columns(2)
    with left, panel("growth", "User growth", "New users per month"):
        draw(area(query("""SELECT DATE_FORMAT(created_at, '%b') AS month, COUNT(*) AS users
            FROM users GROUP BY DATE_FORMAT(created_at, '%Y-%m'), month
            ORDER BY DATE_FORMAT(created_at, '%Y-%m')""").assign(order=lambda d: range(len(d))),
            "month", "users", MINT).encode(x=alt.X("month:O", sort=None, title=None)))
    with right, panel("hours", "Posting time", "Posts by hour of the day"):
        draw(area(query("""SELECT HOUR(created_at) AS hour, COUNT(*) AS posts
            FROM posts GROUP BY hour ORDER BY hour"""), "hour", "posts", PINK))

    left, right = st.columns(2)
    with left, panel("countries", "Countries", "Where users come from"):
        draw(bars(query("""SELECT country, COUNT(*) AS users FROM users
            GROUP BY country ORDER BY users DESC LIMIT 5"""), "country", "users", SKY))
    with right, panel("tags", "Hashtags", "Most used"):
        draw(bars(query("""SELECT tag_name, COUNT(*) AS uses FROM hashtags
            JOIN post_hashtags USING (hashtag_id) GROUP BY tag_name
            ORDER BY uses DESC LIMIT 5"""), "tag_name", "uses", AMBER))

    if not has_views:
        st.info("Post views and engagement rate are not set up yet. " + OLD_DATABASE)
        return
    left, right = st.columns(2)
    with left, panel("rate", "Engagement rate by post type", "Average of engagement / views, in %"):
        draw(bars(query("""SELECT post_type, CAST(ROUND(AVG(100 * GetEngagement(post_id)
            / NULLIF(GetViews(post_id), 0)), 1) AS DOUBLE) AS rate
            FROM posts GROUP BY post_type ORDER BY rate DESC"""), "post_type", "rate", LILAC))
    with right, panel("sources", "Views by source", "Where users saw the posts"):
        draw(bars(query("""SELECT source, COUNT(*) AS views FROM post_views
            GROUP BY source ORDER BY views DESC"""), "source", "views", SKY))
