import re
import time
import mysql.connector
import pandas as pd
import requests
import streamlit as st
from pathlib import Path
from keys import get_key
from future import show_archive, show_feed, show_sentiment
from modern import apply_style, show_dashboard
from real import REAL_SCHEMA, show_youtube

# ---- Settings: change these to match your computer ----
HOST = "localhost"
DATABASE = "social_media"
REAL_DATABASE = "social_media_real"   # real YouTube data, made by sql/6_YouTube_Data.sql
SAMPLE, REAL = "Sample data", "YouTube (real)"   # the choices in the sidebar
APP_USER, APP_PASSWORD = "social_app", "ChooseNewPassword1!"
READ_USER, READ_PASSWORD = "viewer", "viewer123"   # made by sql/readonly_user.sql
MODEL = "qwen2.5-coder:7b"
BACKUP_MODEL = "qwen2.5-coder:3b"   # smaller and faster, used if MODEL is not installed
# Optional: put GEMINI_API_KEY=your_key in the file .env to use Gemini first. NEVER share that file.
GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]   # fast models, tried in this order
AUTO, GEMINI, OLLAMA = "Automatic", "Gemini (online)", "Ollama (local)"   # the choices on the AI page

SCHEMA = """MySQL 8 database.
users(user_id, username, gender, country, created_at)
posts(post_id, user_id, content, post_type['text','photo','video'], created_at)
comments(comment_id, post_id, user_id, comment_text, created_at)
likes(user_id, post_id, created_at)
shares(share_id, user_id, post_id, created_at)
follows(follower_id, followee_id, created_at)  -- followee is the one being followed
hashtags(hashtag_id, tag_name)
post_hashtags(post_id, hashtag_id)
post_views(view_id, user_id, post_id, source['feed','profile','hashtag','share'], viewed_at)  -- user_id is who saw the post
posts_archive(archive_id, post_id, user_id, content, post_type, created_at, engagement, views, deleted_at)  -- deleted posts
comments_archive(archive_id, comment_id, post_id, user_id, comment_text, created_at, deleted_at)  -- deleted comments
comment_sentiment(comment_id, sentiment['positive','negative','neutral'], reason)  -- reason explains negative comments
post_sentiment(post_id, positive, negative, neutral, negative_percent)  -- a view: number of comments of each kind
interactions(interaction_type['like','comment','share'], user_id, post_id, created_at)  -- user_id is who made the interaction
user_summary(user_id, username, country, total_posts, followers, engagement_received)
Use these exact names. interactions and user_summary are views: never write view_interactions or view_user_summary.
Engagement = likes + comments + shares.
For the views of a post ALWAYS use the function GetViews(post_id).
Engagement rate in % = 100 * GetEngagement(post_id) / NULLIF(GetViews(post_id), 0)
likes, comments and shares are TABLES, not columns of posts.
For the engagement of a post ALWAYS use the function GetEngagement(post_id). Do not join likes, comments or shares for it.
Example, average engagement by post type:
SELECT post_type, AVG(GetEngagement(post_id)) AS avg_engagement FROM posts
GROUP BY post_type ORDER BY avg_engagement DESC
For followers, post counts or engagement per user ALWAYS use the view user_summary. Show usernames, not only IDs.
Example, who has the most followers:
SELECT username, followers FROM user_summary ORDER BY followers DESC, username LIMIT 1
Example, how many users never posted:
SELECT COUNT(*) AS never_posted FROM user_summary WHERE total_posts = 0
When joining tables ALWAYS put the table alias before every column, such as u.user_id.
Example, users and posts for each country:
SELECT u.country, COUNT(DISTINCT u.user_id) AS total_users, COUNT(p.post_id) AS total_posts
FROM users u LEFT JOIN posts p ON u.user_id = p.user_id
GROUP BY u.country ORDER BY total_users DESC, total_posts DESC
LEFT JOIN keeps users with no posts, and GetEngagement gives 0 for them, which makes averages too low.
For average engagement per post after a LEFT JOIN ALWAYS count only real posts:
AVG(CASE WHEN p.post_id IS NOT NULL THEN GetEngagement(p.post_id) END) AS avg_engagement
Example, the user who made the most interactions in each country:
SELECT country, username, total_interactions FROM (
SELECT u.country, u.username, COUNT(*) AS total_interactions,
RANK() OVER (PARTITION BY u.country ORDER BY COUNT(*) DESC) AS rnk
FROM users u JOIN interactions i ON i.user_id = u.user_id
GROUP BY u.user_id, u.country, u.username) t
WHERE rnk = 1 ORDER BY total_interactions DESC
For the top user in each group (month, country, hashtag) ALWAYS show everyone who tied: use RANK() = 1, never LIMIT 1.
For monthly questions work out the month in a WITH query first, then group by it.
Example, for each month the new posts, total engagement and the user who posted the most:
WITH m AS (SELECT p.post_id, p.user_id, DATE_FORMAT(p.created_at, '%Y-%m') AS post_month FROM posts p),
totals AS (SELECT m.post_month, COUNT(*) AS new_posts, SUM(GetEngagement(m.post_id)) AS total_engagement
FROM m GROUP BY m.post_month),
ranked AS (SELECT m.post_month, u.username, COUNT(*) AS posts_by_user,
RANK() OVER (PARTITION BY m.post_month ORDER BY COUNT(*) DESC) AS rnk
FROM m JOIN users u ON u.user_id = m.user_id GROUP BY m.post_month, u.user_id, u.username)
SELECT t.post_month, t.new_posts, t.total_engagement,
GROUP_CONCAT(r.username ORDER BY r.username SEPARATOR ', ') AS top_posters, MAX(r.posts_by_user) AS posts_each
FROM totals t JOIN ranked r ON r.post_month = t.post_month AND r.rnk = 1
GROUP BY t.post_month, t.new_posts, t.total_engagement ORDER BY t.post_month DESC"""

EXPLAIN = "Explain the result in 2-3 simple sentences. Use only the data given."
COMPARE = """
Each column is separate: the row with the highest value in one column may not be the highest in another.
For highest and lowest use ONLY the checked facts, and name the column you mean. Do not say a row is best overall.
If several names share first place, say that they tied."""


CHANGE_RULES = """
Reply with ONE INSERT, UPDATE or DELETE statement only, no explanation. UPDATE and DELETE must have a specific WHERE.
Change only the tables. NEVER change user_summary, interactions or post_sentiment: they are views calculated from the tables.
NEVER change posts_archive or comments_archive: triggers fill them when a post, comment or user is deleted.
In INSERT never give user_id for a new user, post_id for a new post, or created_at: MySQL fills them in.
Totals are not stored. A like is one row in likes: one user liking one post, at most once per post.
Example, add 3 likes to user "someone" (3 different users like their newest post):
INSERT INTO likes (user_id, post_id)
SELECT u.user_id, p.post_id FROM users u
JOIN (SELECT MAX(post_id) AS post_id FROM posts WHERE user_id = (SELECT user_id FROM users WHERE username = 'someone')) p
WHERE p.post_id IS NOT NULL AND u.username <> 'someone'
AND NOT EXISTS (SELECT 1 FROM likes l WHERE l.user_id = u.user_id AND l.post_id = p.post_id)
ORDER BY u.user_id LIMIT 3"""


def use_real():
    """True when the real YouTube data is chosen in the sidebar."""
    return st.session_state.get("dataset") == REAL


def schema():
    """What the AI must know about the chosen database."""
    return SCHEMA + REAL_SCHEMA if use_real() else SCHEMA


def connect(readonly=True):
    user, password = (READ_USER, READ_PASSWORD) if readonly else (APP_USER, APP_PASSWORD)
    return mysql.connector.connect(host=HOST, database=REAL_DATABASE if use_real() else DATABASE,
                                   user=user, password=password, autocommit=True)


def query(sql, params=None):
    """Run a SELECT with the read-only account."""
    con = connect()
    try:
        cur = con.cursor()
        cur.execute(sql, params)
        return pd.DataFrame(cur.fetchall(), columns=cur.column_names)
    finally:
        con.close()


def change(sql, params=None):
    """Run INSERT, UPDATE or DELETE. Returns the number of rows changed."""
    con = connect(readonly=False)
    try:
        cur = con.cursor()
        cur.execute(sql, params)
        return cur.rowcount
    finally:
        con.close()


def delete_real():
    """Delete all YouTube data. The database is named here, so the sample data can never be deleted."""
    change(f"DELETE FROM {REAL_DATABASE}.users")   # ON DELETE CASCADE also deletes everything else


def allowed(sql):
    """Only one INSERT, UPDATE or DELETE, and the last two need a WHERE."""
    first = sql.lower().split(None, 1)[0] if sql else ""
    return first in ("insert", "update", "delete") and ";" not in sql and (
        first == "insert" or "where" in sql.lower())


def check(sql):
    """Ask MySQL to check a change without running it. Returns the error, or None."""
    view = re.match(r"(insert\s+into|update|delete\s+from)\s+`?(user_summary|interactions|post_sentiment)\b", sql, re.I)
    if view:
        return f"{view.group(2)} is a view calculated from the tables, so it cannot be changed"
    con = connect(readonly=False)
    try:
        cur = con.cursor()
        cur.execute("EXPLAIN " + sql)
        cur.fetchall()
    except mysql.connector.Error as e:
        # 1345: this account may not EXPLAIN a view, but reading one is fine
        return None if e.errno == 1345 else e.msg
    finally:
        con.close()


def save(sql, params):
    try:
        rows = change(sql, params)
        if rows:
            st.success(f"Done. Rows changed: {rows}")
        else:
            st.warning("Nothing changed. Check that the user or post exists. "
                       "A user needs at least one post before it can get likes.")
    except mysql.connector.Error as e:
        st.error(e.msg)   # trigger messages appear here


@st.cache_data(ttl=20, show_spinner=False)
def ollama_models():
    """Models installed on this laptop. Empty if Ollama is not running."""
    try:
        import ollama
        return sorted(m.model for m in ollama.list().models)
    except Exception:
        return []


@st.cache_data(ttl=600, show_spinner=False)
def gemini_models(key):
    """Gemini 3 and newer Flash models that this key can use, newest first."""
    try:
        reply = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000",
                             headers={"x-goog-api-key": key}, timeout=10)
        names = [m["name"].removeprefix("models/") for m in reply.json().get("models", [])
                 if "generateContent" in m.get("supportedGenerationMethods", [])]
    except (requests.RequestException, ValueError, UnicodeError):
        names = []
    found = [n for n in names if re.fullmatch(r"gemini-([3-9]|\d\d)(\.\d+)?-flash(-lite)?", n)]
    return sorted(found, key=lambda n: float(n.split("-")[1]), reverse=True) or GEMINI_MODELS


def pick_model():
    """Use MODEL, or BACKUP_MODEL when only that one is installed."""
    installed = ollama_models()
    return BACKUP_MODEL if MODEL not in installed and BACKUP_MODEL in installed else MODEL


def gemini_key():
    """The Gemini key from .env, or an empty string."""
    return get_key("GEMINI_API_KEY")


def ask_gemini(key, system, prompt, models=GEMINI_MODELS, wait=15):
    """Ask Gemini. Raises RuntimeError with a short reason if no model answers."""
    reason = "no answer"
    for model in models:
        try:
            reply = requests.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers={"x-goog-api-key": key}, timeout=(5, wait),
                json={"systemInstruction": {"parts": [{"text": system}]},
                      "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                      "generationConfig": {"thinkingConfig": {"thinkingLevel": "low"}}})
        except requests.Timeout:
            reason = "it took too long"
            continue
        except (requests.RequestException, ValueError, UnicodeError):
            raise RuntimeError("no internet connection, or the key is not valid text") from None
        if reply.status_code in (400, 401, 403):
            raise RuntimeError("the key or request was refused")
        if reply.status_code == 200:
            parts = (reply.json().get("candidates") or [{}])[0].get("content", {}).get("parts", [])
            text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
            if text.strip():
                return text, model
        reason = {200: "it gave an empty answer", 404: "this model is not available",
                  429: "the free limit was reached", 503: "this model is too busy right now",
                  }.get(reply.status_code, f"Google error {reply.status_code}")
    raise RuntimeError(reason)


def ask_ollama(system, prompt, model=None):
    import ollama
    model = model or pick_model()
    reply = ollama.chat(model=model, options={"temperature": 0},
                        messages=[{"role": "system", "content": system},
                                  {"role": "user", "content": prompt}])
    return reply["message"]["content"], model


def ask_automatic(system, prompt):
    """Gemini first if there is a key, otherwise (or if it fails) Ollama."""
    state, key = st.session_state, gemini_key()
    if key and time.time() >= state.get("gemini_retry_at", 0):
        try:
            text, model = ask_gemini(key, system, prompt)
            return text, f"Answered by Gemini ({model})"
        except RuntimeError as e:
            state.gemini_problem = str(e)
            state.gemini_retry_at = time.time() + 60   # do not wait for Gemini again straight away
    note = f". Gemini was not used: {state.gemini_problem}" if key else ""
    try:
        text, model = ask_ollama(system, prompt)
    except Exception as e:
        raise RuntimeError(f"Ollama: {e}{note}") from None
    return text, f"Answered by Ollama ({model}){note}"


def ask_ai(system, prompt):
    """Ask the chosen AI, show a live timer, and add up the thinking time."""
    start = time.perf_counter()
    try:
        with st.spinner("Thinking...", show_time=True):
            return ask_chosen_ai(system, prompt)
    finally:
        st.session_state.ai_seconds = st.session_state.get("ai_seconds", 0) + time.perf_counter() - start


def ai_label():
    """For example: Answered by Gemini (model) · Thought for 1m 5s"""
    seconds = max(1, round(st.session_state.get("ai_seconds", 0)))
    minutes, seconds = divmod(seconds, 60)
    return f"{st.session_state.ai_used} · Thought for {f'{minutes}m ' if minutes else ''}{seconds}s"


def ask_chosen_ai(system, prompt):
    """Send the prompt to the AI chosen on the page and return its reply."""
    state = st.session_state
    choice = state.get("ai_choice") or AUTO
    if choice == GEMINI:   # only the chosen model, no switching to another AI
        try:
            text, model = ask_gemini(gemini_key(), system, prompt, [state.gemini_model], wait=45)
        except RuntimeError as e:
            raise RuntimeError(f"Gemini: {e}. Choose another model or {AUTO}") from None
        state.ai_used = f"Answered by Gemini ({model})"
    elif choice == OLLAMA:
        text, model = ask_ollama(system, prompt, state.ollama_model)
        state.ai_used = f"Answered by Ollama ({model})"
    else:
        text, state.ai_used = ask_automatic(system, prompt)
    if "```" in text:
        text = text.split("```")[1].removeprefix("sql")
    return text.strip().rstrip(";")


def choose_ai():
    """The AI switch and model list. Returns False if the chosen AI cannot be used."""
    state = st.session_state
    left, right = st.columns([3, 2], vertical_alignment="bottom")
    state.setdefault("ai_choice", AUTO)
    choice = left.segmented_control("Which AI?", [AUTO, GEMINI, OLLAMA], key="ai_choice") or AUTO
    if choice == AUTO:
        st.caption("Uses Gemini if there is a key and it works. If not, it uses Ollama.")
        return True
    if choice == GEMINI:
        key = gemini_key()
        if not key:
            st.warning("No Gemini key found. Put GEMINI_API_KEY=your_key in a file named .env "
                       "in the main folder. See README.txt.")
            return False
        models, name, default = gemini_models(key), "gemini_model", GEMINI_MODELS[0]
        note = "Fast, but needs internet. Your questions and the results go to Google."
    else:
        models, name, default = ollama_models(), "ollama_model", pick_model()
        if not models:
            st.warning("Ollama is not running or has no models. Open Ollama from the Start menu, "
                       "wait 20 seconds and try again.")
            return False
        note = "Private and works without internet, but slower."
    if state.get(name) not in models:   # first time, or the model was removed
        state[name] = default if default in models else models[0]
    right.selectbox("Model", models, key=name)
    st.caption(note)
    return True


def highs_and_lows(df):
    """The true highest and lowest value of each number column, as text for the AI."""
    numbers = {}
    for name in df.columns:
        values = pd.to_numeric(df[name], errors="coerce")
        if values.notna().any() and values.notna().sum() == df[name].notna().sum() and not name.endswith("_id"):
            numbers[name] = values
    labels = [name for name in df.columns if name not in numbers]
    if len(df) < 2 or not labels:
        return ""
    lines = []
    for name, values in numbers.items():
        for word, value in (("highest", values.max()), ("lowest", values.min())):
            rows = df[labels[0]][values == value].astype(str).tolist()
            more = f" and {len(rows) - 5} more" if len(rows) > 5 else ""
            lines.append(f"{name}: {word} is {value:g} ({', '.join(rows[:5])}{more})")
    return "\n".join(lines)


def manage():
    st.header("Manage data")
    t1, t2, t3, t4, t5 = st.tabs(["Users", "Posts", "Follows", "User stats", "Archive"])
    with t1, st.form("user"):
        name = st.text_input("Username")
        gender = st.selectbox("Gender", ["Female", "Male", "Other"])
        country = st.text_input("Country", "Cambodia")
        if st.form_submit_button("Add user") and name:
            save("INSERT INTO users (username, gender, country) VALUES (%s,%s,%s)",
                 (name, gender, country))
    with t2:
        action = st.radio("Action", ["Add", "Edit", "Delete"], horizontal=True)
        with st.form("post"):
            ident = st.number_input("User ID" if action == "Add" else "Post ID", 1, step=1)
            if action != "Delete":
                content = st.text_area("Content")
            if action == "Add":
                kind = st.selectbox("Type", ["text", "photo", "video"])
            if st.form_submit_button(f"{action} post"):
                if action == "Delete":
                    save("DELETE FROM posts WHERE post_id=%s", (ident,))
                elif not content:
                    st.warning("Write some content first.")
                elif action == "Add":
                    save("INSERT INTO posts (user_id, content, post_type) VALUES (%s,%s,%s)",
                         (ident, content, kind))
                else:
                    save("UPDATE posts SET content=%s WHERE post_id=%s", (content, ident))
    with t3, st.form("follow"):
        a = st.number_input("Follower user ID", 1, step=1)
        b = st.number_input("Followed user ID", 1, step=1)
        st.caption("Use the same ID twice to show your trigger blocking it.")
        if st.form_submit_button("Add follow"):
            save("INSERT INTO follows (follower_id, followee_id) VALUES (%s,%s)", (a, b))
    with t4:
        uid = st.number_input("User ID", 1, step=1, key="stats")
        con = connect()
        try:
            cur = con.cursor()
            cur.callproc("GetUserStats", (uid,))
            for r in cur.stored_results():
                st.dataframe(pd.DataFrame(r.fetchall(), columns=r.column_names), hide_index=True)
        finally:
            con.close()
    with t5:   # drawn after the Posts tab, so a post deleted just now is already here
        show_archive(query)


def assistant():
    st.header("AI assistant")
    ready = choose_ai()
    mode = st.radio("I want to", ["Ask about the data", "Change the data"], horizontal=True)
    text = st.text_input("Type your question or instruction")
    asking = mode == "Ask about the data"

    if st.button("Ask AI" if asking else "Suggest SQL", disabled=not ready) and text:
        st.session_state.pop("pending", None)
        st.session_state.ai_seconds = 0
        try:
            if asking:
                rules = schema() + "\nReply with ONE SELECT statement only, no explanation."
                sql = ask_ai(rules, text)
                for attempt in range(2):
                    st.code(sql, language="sql")
                    if not sql.lower().startswith(("select", "with")) or ";" in sql:
                        st.error("Only a single SELECT is allowed. Try rephrasing.")
                        return
                    try:
                        df = query(sql)
                        break
                    except mysql.connector.Error as e:
                        if attempt or 2000 <= (e.errno or 0) < 3000:   # 2xxx: lost connection, not bad SQL
                            raise
                        st.info(f"MySQL said: {e.msg}. Asking the AI to fix it.")
                        sql = ask_ai(rules, f"{text}\nThis SQL failed:\n{sql}\n"
                                            f"MySQL error: {e.msg}\nWrite the corrected SELECT.")
                st.dataframe(df, hide_index=True)
                facts = highs_and_lows(df)
                st.write(ask_ai(EXPLAIN + (COMPARE if facts else ""),
                                f"Question: {text}\nResult:\n{df.head(50).to_csv(index=False)}"
                                + (f"\nChecked facts:\n{facts}" if facts else "")))
                if facts:
                    with st.expander("Highest and lowest values (calculated by the app, not the AI)"):
                        st.text(facts)
                st.caption(ai_label())
            else:
                sql = ask_ai(schema() + CHANGE_RULES, text)
                problem = check(sql) if allowed(sql) else None
                if problem:   # let the AI correct itself once
                    sql = ask_ai(schema() + CHANGE_RULES, f"{text}\nThis SQL failed:\n{sql}\n"
                                 f"MySQL error: {problem}\nWrite the corrected statement.")
                    problem = check(sql) if allowed(sql) else None
                if problem:
                    st.code(sql, language="sql")
                    st.error(f"This SQL would not work: {problem}. Try rephrasing.")
                else:
                    st.session_state.pending = sql
        except Exception as e:
            st.error(f"That didn't work: {e}")

    if not asking and "pending" in st.session_state:
        sql = st.session_state.pending
        st.code(sql, language="sql")
        st.caption(ai_label())
        if not allowed(sql):
            st.error("This statement is not allowed. Try rephrasing.")
        else:
            st.warning("Read the SQL carefully. It changes your real data.")
            if st.button("Confirm and run"):
                del st.session_state.pending
                save(sql, None)


st.set_page_config(page_title="Social Media Data Analysis", layout="wide")
apply_style()

theme = Path(__file__).parent.parent / ".streamlit" / "config.toml"
if not theme.exists():   # created once; restart the app to apply it
    theme.parent.mkdir(exist_ok=True)
    theme.write_text('[theme]\nbase="light"\nprimaryColor="#4C6FFF"\n'
                     'backgroundColor="#F6F7FB"\nsecondaryBackgroundColor="#FFFFFF"\n'
                     'textColor="#1F2440"\n')

for name in ("dataset", "ai_choice", "gemini_model", "ollama_model", "yt_channel"):   # remember these when changing page
    if name in st.session_state:
        st.session_state[name] = st.session_state[name]

# Real data has no single likes, shares or follows, so it has its own first page and fewer pages
pages = (["YouTube", "Sentiment", "AI assistant"] if use_real() else
         ["Dashboard", "Sentiment", "Feed", "Manage data", "AI assistant"])
page = st.sidebar.radio("Social Media Analysis", pages)
# Forget a suggested change when the data is switched, so it cannot run on the wrong database
st.sidebar.selectbox("Data", [SAMPLE, REAL], key="dataset",
                     on_change=lambda: st.session_state.pop("pending", None))
try:
    {"Dashboard": lambda: show_dashboard(query), "YouTube": lambda: show_youtube(query, delete_real),
     "Sentiment": lambda: show_sentiment(query, use_real()),
     "Feed": lambda: show_feed(query, connect),
     "Manage data": manage, "AI assistant": assistant}[page]()
except mysql.connector.Error as e:
    if use_real() and e.errno in (1044, 1049):   # the real database does not exist yet
        st.info("Run sql/6_YouTube_Data.sql in MySQL Workbench (as root) to turn on the real data.")
    else:
        st.error(f"Database error: {e.msg}. Check the settings at the top of app.py.")
