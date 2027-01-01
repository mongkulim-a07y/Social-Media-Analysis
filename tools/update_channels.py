"""Save today's subscribers, views and number of videos of every channel in the YouTube database.

    python tools/update_channels.py

Run it once a day or once a week, or click the button in the app. Then the app can show the growth.
It is fast: it does not download videos or comments. It needs YOUTUBE_API_KEY in the file .env.
If it runs twice on one day, only the newest numbers of that day are kept.
"""
import argparse
import sys
from datetime import datetime

import mysql.connector

from get_youtube import CAMBODIA, ApiError, ask, channel_numbers, get_key
from import_csv import save_history


def main():
    parser = argparse.ArgumentParser(description="Save today's numbers of every YouTube channel.")
    parser.add_argument("--port", type=int, default=3306, help="MySQL port")
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")   # do not stop if the window cannot show a letter
    key = get_key("YOUTUBE_API_KEY")
    if not key:
        sys.exit("No YouTube key was found. Put YOUTUBE_API_KEY=your_key in the file .env. See the README.")
    try:
        con = mysql.connector.connect(host="127.0.0.1", port=options.port, database="social_media_real",
                                      user="social_app", password="ChooseNewPassword1!")
    except mysql.connector.Error as e:
        sys.exit(f"Could not open the database: {e.msg}")
    try:
        cur = con.cursor()
        cur.execute("SHOW TABLES LIKE 'channels'")
        if not cur.fetchall():
            sys.exit("Run sql/6_YouTube_Data.sql in MySQL Workbench (as root) again first. It keeps your data.")
        # LEFT JOIN: also find the channels that were downloaded before their YouTube ID was saved
        cur.execute("""SELECT DISTINCT c.channel_id, u.username, c.youtube_id FROM users u
                       JOIN posts p ON u.user_id = p.user_id LEFT JOIN channels c ON u.user_id = c.user_id""")
        channels = cur.fetchall()
        ids = [youtube_id for _, _, youtube_id in channels if youtube_id]
        found = {}
        for i in range(0, len(ids), 50):   # at most 50 channels in each request
            for item in ask(key, "channels", part="statistics", id=",".join(ids[i:i + 50])).get("items", []):
                found[item["id"]] = channel_numbers(item)
        today, missing = datetime.now(CAMBODIA).date(), []
        for channel, name, youtube_id in channels:
            if youtube_id in found:
                save_history(cur, channel, today, *found[youtube_id])
            else:
                missing.append(name)
        con.commit()
    except ApiError as e:
        sys.exit(f"YouTube said: {e}. Nothing was changed.")
    finally:
        con.close()
    message = f"{len(channels) - len(missing)} of {len(channels)} channels updated."
    if missing:
        message += f" Download these again first: {', '.join(missing)}."
    print(message)


if __name__ == "__main__":
    main()
