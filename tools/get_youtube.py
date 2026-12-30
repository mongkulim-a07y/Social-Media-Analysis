"""Download the newest videos and comments of one YouTube channel, with the official API.

    python tools/get_youtube.py ChannelName
    python tools/get_youtube.py ChannelName --videos 50 --comments 200

Type the name without the @, because PowerShell does not accept it.
Without a name, the script asks for it. A link to the channel works there too.
It needs a free key: YOUTUBE_API_KEY in the file .env (see the README). NEVER share that file.
It writes CSV files to my_data/youtube. Load them with tools/import_csv.py --real.
Names of commenters are not saved: each person gets a made-up name such as yt_3fa91c02be.
"""
import argparse
import csv
import hashlib
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

import requests

ROOT = Path(__file__).parent.parent
sys.path.append(str(ROOT / "app"))   # keys.py is in the folder app
from keys import get_key   # noqa: E402

FOLDER = ROOT / "my_data" / "youtube"
CAMBODIA = timezone(timedelta(hours=7))
COUNTRIES = {"KH": "Cambodia", "TH": "Thailand", "VN": "Vietnam", "LA": "Laos", "US": "United States"}


class ApiError(Exception):
    """YouTube refused a request. reason is YouTube's short code for the problem."""
    def __init__(self, reason, message):
        super().__init__(message)
        self.reason = reason


def ask(key, what, **params):
    """One request to the YouTube Data API. Returns the answer as a dictionary."""
    try:
        reply = requests.get(f"https://www.googleapis.com/youtube/v3/{what}", params=params,
                             headers={"x-goog-api-key": key}, timeout=30)
        data = reply.json()
    except (requests.RequestException, ValueError):
        raise ApiError("network", "could not reach YouTube. Check your internet") from None
    if reply.status_code != 200:
        error = data.get("error", {})
        raise ApiError((error.get("errors") or [{}])[0].get("reason", ""), error.get("message", "unknown error"))
    return data


def ask_pages(key, what, limit, **params):
    """Ask for page after page until there are enough items."""
    items, page = [], {}
    while len(items) < limit:
        data = ask(key, what, maxResults=min(params.get("size", 50), limit - len(items)),
                   **{k: v for k, v in params.items() if k != "size"}, **page)
        items += data.get("items", [])
        if not data.get("nextPageToken"):
            break
        page = {"pageToken": data["nextPageToken"]}
    return items[:limit]


def local_time(text):
    """YouTube gives UTC time. Change it to Cambodia time, in the format MySQL uses."""
    return datetime.fromisoformat(text).astimezone(CAMBODIA).strftime("%Y-%m-%d %H:%M:%S")


def hide_name(key, channel_id):
    """The same person always gets the same made-up name, but the real name is not saved."""
    return "yt_" + hashlib.sha256((key + channel_id).encode()).hexdigest()[:10]


def clean_name(text):
    """Turn a name, @name or link such as https://www.youtube.com/@name/videos into @name."""
    text = unquote(text.strip().strip('"'))
    found = re.search(r"@([^/?\s]+)", text)
    if not found and "/" in text:
        sys.exit("This link has no @name. Open the channel's page and copy the name that starts with @.")
    return "@" + (found.group(1) if found else text)


def write_csv(name, columns, rows):
    with open(FOLDER / f"{name}.csv", "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(rows)
    print(f"{name}.csv: {len(rows)} rows")


def download(key, handle, video_limit, comment_limit):
    found = ask(key, "channels", part="snippet,contentDetails", forHandle=handle).get("items")
    if not found:
        sys.exit(f"There is no channel named {handle}. Copy the @name from the channel's page.")
    channel = found[0]
    name = channel["snippet"]["title"][:50]
    print(f"Channel: {name}")

    uploads = channel["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [i["contentDetails"]["videoId"] for i in
           ask_pages(key, "playlistItems", video_limit, part="contentDetails", playlistId=uploads)]
    videos = []
    for i in range(0, len(ids), 50):   # at most 50 videos in each request
        videos += ask(key, "videos", part="snippet,statistics", id=",".join(ids[i:i + 50])).get("items", [])

    posts, comments, totals, first_seen = [], [], [], {}
    for number, video in enumerate(videos, 1):
        numbers = video["statistics"]
        posts.append([video["id"], name, video["snippet"]["title"], "video",
                      local_time(video["snippet"]["publishedAt"])])
        totals.append([video["id"], numbers.get("viewCount", ""), numbers.get("likeCount", ""),
                       numbers.get("commentCount", "")])
        try:   # the newest comments, not the "top" ones, so good and bad have the same chance
            threads = ask_pages(key, "commentThreads", comment_limit, size=100, part="snippet",
                                videoId=video["id"], order="time", textFormat="plainText")
        except ApiError as e:
            if e.reason != "commentsDisabled":
                raise
            threads = []
        for thread in threads:
            c = thread["snippet"]["topLevelComment"]["snippet"]
            writer = c.get("authorChannelId", {}).get("value") or c.get("authorDisplayName", "")
            user = name if writer == channel["id"] else hide_name(key, writer)
            when = local_time(c["publishedAt"])
            comments.append([video["id"], user, c["textDisplay"], when])
            if user != name:
                first_seen[user] = min(when, first_seen.get(user, when))
        print(f"  video {number} of {len(videos)}: {len(threads)} comments")

    # YouTube does not say when a commenter joined, so we use the date of the first comment we have
    users = [[name, "", COUNTRIES.get(channel["snippet"].get("country"), ""),
              local_time(channel["snippet"]["publishedAt"])]]
    users += [[user, "", "", when] for user, when in first_seen.items()]
    FOLDER.mkdir(parents=True, exist_ok=True)
    write_csv("users", ["username", "gender", "country", "created_at"], users)
    write_csv("posts", ["post_ref", "username", "content", "post_type", "created_at"], posts)
    write_csv("comments", ["post_ref", "username", "comment_text", "created_at"], comments)
    write_csv("totals", ["post_ref", "views", "likes", "comments"], totals)


def main():
    parser = argparse.ArgumentParser(description="Download one YouTube channel with the official API.")
    parser.add_argument("channel", nargs="?", help="the @name of the channel, typed without the @")
    parser.add_argument("--videos", type=int, default=30, help="number of newest videos (default 30)")
    parser.add_argument("--comments", type=int, default=100, help="most comments per video (default 100)")
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")   # do not stop if the window cannot show a letter
    key = get_key("YOUTUBE_API_KEY")
    if not key:
        sys.exit("No YouTube key was found. Put YOUTUBE_API_KEY=your_key in the file .env. See the README.")
    channel = options.channel or input("Channel name or link: ")
    if not channel.strip():
        sys.exit("No channel name was typed.")
    try:
        download(key, clean_name(channel), options.videos, options.comments)
    except ApiError as e:
        sys.exit(f"YouTube said: {e}. No files were changed.")
    print("Done. Next: python tools/import_csv.py my_data/youtube --real --replace --save")


if __name__ == "__main__":
    main()
