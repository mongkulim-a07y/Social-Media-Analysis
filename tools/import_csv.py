"""Load users, posts and comments from CSV files into the social_media database.

Check the files first. This saves nothing:
    python tools/import_csv.py tools/example_csv
Then save the good rows:
    python tools/import_csv.py tools/example_csv --save

The folder can have these files (UTF-8). Any of them can be left out:
    users.csv     username, gender, country, created_at
    posts.csv     post_ref, username, content, post_type, created_at
    comments.csv  post_ref, username, comment_text, created_at
    totals.csv    post_ref, views, likes, comments   (only with --real)
    types.csv     post_ref, video_type (Short or Normal)   (only with --real)
    lengths.csv   post_ref, seconds   (only with --real)
    channels.csv  username, youtube_id, saved_on, subscribers, views, videos   (only with --real)
post_ref is any name for a post inside your files. It tells which post a comment belongs to.
Dates look like 2026-11-01 09:00:00 or 2026-11-01.
--real uses the database social_media_real (from sql/6_YouTube_Data.sql) instead of social_media.
--real --replace deletes the old real data first, so only the new files are left.
Bad rows are skipped, and the script says why. Rows that are already saved are not added twice.
"""
import argparse
import csv
import sys
from datetime import date, datetime
from pathlib import Path

import mysql.connector

from sentiment_words import label_with_words

COLUMNS = {
    "users": ["username", "gender", "country", "created_at"],
    "posts": ["post_ref", "username", "content", "post_type", "created_at"],
    "comments": ["post_ref", "username", "comment_text", "created_at"],
    "totals": ["post_ref", "views", "likes", "comments"],
    "types": ["post_ref", "video_type"],
    "lengths": ["post_ref", "seconds"],
    "channels": ["username", "youtube_id", "saved_on", "subscribers", "views", "videos"],
}
# Files that are only for the YouTube database, and the table of each one
REAL_TABLES = {"totals": "post_totals", "types": "video_types", "lengths": "video_lengths",
               "channels": "channel_history"}


class BadRow(Exception):
    """This row cannot be saved. The message says why."""


def read_rows(folder, name):
    """Read one CSV file. Returns a list of (line number, row). Stops if a column is missing."""
    path = folder / f"{name}.csv"
    if not path.exists():
        print(f"{name}.csv: not found, skipped")
        return []
    try:
        with open(path, encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            missing = [c for c in COLUMNS[name] if c not in (reader.fieldnames or [])]
            if missing:
                sys.exit(f"{name}.csv: these columns are missing: {', '.join(missing)}. Nothing was saved.")
            return [(reader.line_num, {c: (row[c] or "").strip() for c in COLUMNS[name]}) for row in reader]
    except UnicodeDecodeError:
        sys.exit(f"{name}.csv is not UTF-8. In Excel, save it as 'CSV UTF-8'. Nothing was saved.")


def need(row, column, longest=None):
    """The value of a column that cannot be empty."""
    if not row[column]:
        raise BadRow(f"{column} is empty")
    if longest and len(row[column]) > longest:
        raise BadRow(f"{column} is longer than {longest} characters")
    return row[column]


def need_date(row):
    try:
        when = datetime.fromisoformat(need(row, "created_at"))
    except ValueError:
        raise BadRow(f"created_at '{row['created_at']}' is not a date like 2026-11-01 09:00:00") from None
    when = when.replace(tzinfo=None)   # MySQL DATETIME has no time zone
    if when > datetime.now():
        raise BadRow("created_at is in the future")
    return when


def find(cur, sql, params):
    """The first row of a SELECT, or None."""
    cur.execute(sql, params)
    rows = cur.fetchall()
    return rows[0] if rows else None


def find_user(cur, row):
    user = find(cur, "SELECT user_id FROM users WHERE username = %s", (need(row, "username"),))
    if not user:
        raise BadRow(f"there is no user '{row['username']}'")
    return user[0]


# Each function below saves one row. It returns False if the row was already in the database.

def add_user(cur, row, posts):
    name = need(row, "username", 50)
    if row["gender"] not in ("", "Male", "Female", "Other"):
        raise BadRow(f"gender '{row['gender']}' must be Male, Female, Other or empty")
    if len(row["country"]) > 50:
        raise BadRow("country is longer than 50 characters")
    when = need_date(row)
    if find(cur, "SELECT user_id FROM users WHERE username = %s", (name,)):
        return False
    cur.execute("INSERT INTO users (username, gender, country, created_at) VALUES (%s, %s, %s, %s)",
                (name, row["gender"] or None, row["country"] or None, when))
    return True


def add_post(cur, row, posts):
    ref = need(row, "post_ref")
    if ref in posts:
        raise BadRow(f"post_ref '{ref}' is used twice")
    kind = row["post_type"] or "text"
    if kind not in ("text", "photo", "video"):
        raise BadRow(f"post_type '{kind}' must be text, photo or video")
    content, when, user = need(row, "content"), need_date(row), find_user(cur, row)
    old = find(cur, "SELECT post_id FROM posts WHERE user_id = %s AND content = %s AND created_at = %s",
               (user, content, when))
    if not old:
        cur.execute("INSERT INTO posts (user_id, content, post_type, created_at) VALUES (%s, %s, %s, %s)",
                    (user, content, kind, when))
    posts[ref] = (old[0] if old else cur.lastrowid, when)   # remember it for the comments
    return not old


def add_comment(cur, row, posts):
    ref = need(row, "post_ref")
    if ref not in posts:
        raise BadRow(f"there is no saved post with post_ref '{ref}'")
    post, posted = posts[ref]
    text, when, user = need(row, "comment_text"), need_date(row), find_user(cur, row)
    if when < posted:
        raise BadRow("the comment is older than its post")
    if find(cur, """SELECT comment_id FROM comments WHERE post_id = %s AND user_id = %s
                    AND comment_text = %s AND created_at = %s""", (post, user, text, when)):
        return False
    cur.execute("INSERT INTO comments (post_id, user_id, comment_text, created_at) VALUES (%s, %s, %s, %s)",
                (post, user, text, when))
    if find(cur, "SHOW TABLES LIKE 'comment_sentiment'", ()):   # label it for the Sentiment page
        cur.execute("INSERT INTO comment_sentiment (comment_id, sentiment, reason) VALUES (%s, %s, %s)",
                    (cur.lastrowid, *label_with_words(text)))
    return True


def add_totals(cur, row, posts):
    ref = need(row, "post_ref")
    if ref not in posts:
        raise BadRow(f"there is no saved post with post_ref '{ref}'")
    numbers = [row[c] or None for c in ("views", "likes", "comments")]   # empty = hidden
    if any(n is not None and not n.isdecimal() for n in numbers):
        raise BadRow("views, likes and comments must be whole numbers or empty")
    cur.execute("""INSERT INTO post_totals (post_id, views, likes, comments) VALUES (%s, %s, %s, %s)
                   ON DUPLICATE KEY UPDATE views = VALUES(views), likes = VALUES(likes),
                   comments = VALUES(comments), fetched_at = NOW()""", (posts[ref][0], *numbers))
    return cur.rowcount == 1   # 1 = new row, 2 = old row updated


def add_type(cur, row, posts):
    ref = need(row, "post_ref")
    if ref not in posts:
        raise BadRow(f"there is no saved post with post_ref '{ref}'")
    if row["video_type"] not in ("Short", "Normal"):
        raise BadRow(f"video_type '{row['video_type']}' must be Short or Normal")
    cur.execute("""INSERT INTO video_types (post_id, video_type) VALUES (%s, %s)
                   ON DUPLICATE KEY UPDATE video_type = VALUES(video_type)""", (posts[ref][0], row["video_type"]))
    return cur.rowcount == 1   # 1 = new row


def add_length(cur, row, posts):
    ref = need(row, "post_ref")
    if ref not in posts:
        raise BadRow(f"there is no saved post with post_ref '{ref}'")
    if not row["seconds"].isdecimal():
        raise BadRow("seconds must be a whole number")
    cur.execute("""INSERT INTO video_lengths (post_id, seconds) VALUES (%s, %s)
                   ON DUPLICATE KEY UPDATE seconds = VALUES(seconds)""", (posts[ref][0], row["seconds"]))
    return cur.rowcount == 1   # 1 = new row


def save_history(cur, channel, day, subscribers, views, videos):
    """Save the numbers of one channel on one day. Also used by update_channels.py. True = a new day."""
    cur.execute("""INSERT INTO channel_history (channel_id, saved_on, subscribers, views, videos)
                   VALUES (%s, %s, %s, %s, %s) ON DUPLICATE KEY UPDATE subscribers = VALUES(subscribers),
                   views = VALUES(views), videos = VALUES(videos)""", (channel, day, subscribers, views, videos))
    new = cur.rowcount == 1   # 1 = new row
    cur.execute("DELETE FROM channel_history WHERE saved_on < CURDATE() - INTERVAL 30 DAY")   # YouTube's rule
    return new


def add_channel(cur, row, posts):
    user, youtube_id = find_user(cur, row), need(row, "youtube_id", 50)
    try:
        day = date.fromisoformat(need(row, "saved_on"))
    except ValueError:
        raise BadRow(f"saved_on '{row['saved_on']}' is not a date like 2026-11-01") from None
    numbers = [row[c] or None for c in ("subscribers", "views", "videos")]   # empty = hidden
    if any(n is not None and not n.isdecimal() for n in numbers):
        raise BadRow("subscribers, views and videos must be whole numbers or empty")
    # The channel can be here from before, even if its videos were deleted. Then it keeps its history.
    # A channel from an older version has no youtube_id yet, so we find it by its name.
    channel = find(cur, """SELECT channel_id FROM channels WHERE youtube_id = %s OR (youtube_id IS NULL AND name = %s)
                           ORDER BY youtube_id IS NULL LIMIT 1""", (youtube_id, row["username"]))
    if channel:
        cur.execute("UPDATE channels SET name = %s, youtube_id = %s, user_id = %s WHERE channel_id = %s",
                    (row["username"], youtube_id, user, channel[0]))
    else:
        cur.execute("INSERT INTO channels (name, youtube_id, user_id) VALUES (%s, %s, %s)",
                    (row["username"], youtube_id, user))
    return save_history(cur, channel[0] if channel else cur.lastrowid, day, *numbers)


def main():
    parser = argparse.ArgumentParser(description="Load CSV files into the social_media database.")
    parser.add_argument("folder", type=Path, help="folder with users.csv, posts.csv and comments.csv")
    parser.add_argument("--save", action="store_true", help="save the good rows (without it: only check)")
    parser.add_argument("--real", action="store_true", help="use the database social_media_real")
    parser.add_argument("--replace", action="store_true", help="with --real: delete the old real data first")
    parser.add_argument("--port", type=int, default=3306, help="MySQL port")
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")   # do not stop if the window cannot show a letter
    if options.replace and not options.real:
        sys.exit("--replace only works with --real, so the sample data is never deleted.")
    if not options.folder.is_dir():
        sys.exit(f"There is no folder named {options.folder}")
    files = {name: read_rows(options.folder, name) for name in COLUMNS
             if options.real or name not in REAL_TABLES}

    try:
        con = mysql.connector.connect(host="127.0.0.1", port=options.port, user="social_app",
                                      password="ChooseNewPassword1!",
                                      database="social_media_real" if options.real else "social_media")
    except mysql.connector.Error as e:
        if options.real and e.errno in (1044, 1049):   # the real database does not exist yet
            sys.exit("Run sql/6_YouTube_Data.sql in MySQL Workbench (as root) first.")
        sys.exit(f"Could not open the database: {e.msg}")
    posts = {}   # post_ref -> (post_id, time of the post)
    try:
        cur = con.cursor()
        for name, table in REAL_TABLES.items():   # an older database does not have every table: skip those files
            if files.get(name) and not find(cur, f"SHOW TABLES LIKE '{table}'", ()):
                files.pop(name)
                print(f"{name}.csv was not saved. Run sql/6_YouTube_Data.sql in MySQL Workbench (as root) again.")
        if options.replace:
            cur.execute("DELETE FROM users")   # ON DELETE CASCADE also deletes everything else
        steps = {"users": add_user, "posts": add_post, "comments": add_comment, "totals": add_totals,
                 "types": add_type, "lengths": add_length, "channels": add_channel}
        for name in files:
            added = old = skipped = 0
            for line, row in files[name]:
                try:
                    if steps[name](cur, row, posts):
                        added += 1
                    else:
                        old += 1
                except (BadRow, mysql.connector.DataError, mysql.connector.IntegrityError) as e:
                    skipped += 1
                    print(f"  {name}.csv line {line} skipped: {e}")
            print(f"{name}: {added} new, {old} already saved, {skipped} skipped")
        # Everything above is one transaction: save all of it, or none of it
        if options.save:
            con.commit()
            print("Saved.")
        else:
            con.rollback()
            print("This was only a check. Nothing was saved. Add --save to save the new rows.")
    finally:
        con.close()   # an error before commit saves nothing


if __name__ == "__main__":
    main()
