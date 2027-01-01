"""Download the newest videos and comments of one YouTube channel, or one video, with the official API.

    python tools/get_youtube.py ChannelName
    python tools/get_youtube.py ChannelName --videos 50 --comments 200
    python tools/get_youtube.py ChannelName --from 2026-12-01 --to 2026-12-31    (only videos posted then)
    python tools/get_youtube.py "https://www.youtube.com/watch?v=..."    (only this video)

It gets the newest 15 Shorts and the newest 15 normal videos (change 15 with --videos).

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
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import unquote

import requests

ROOT = Path(__file__).parent.parent
sys.path.append(str(ROOT / "app"))   # keys.py is in the folder app
from keys import get_key   # noqa: E402

FOLDER = ROOT / "my_data" / "youtube"
CAMBODIA = timezone(timedelta(hours=7))
MOST_PAGES = 100   # stop after 5,000 videos when looking for old dates, to save the free limit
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


def to_seconds(text):
    """YouTube writes 1 hour, 2 minutes and 3 seconds as PT1H2M3S. Change it to 3723."""
    found = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", text)
    if not found:
        return 0
    days, hours, minutes, seconds = (int(n or 0) for n in found.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def hide_name(key, channel_id):
    """The same person always gets the same made-up name, but the real name is not saved."""
    return "yt_" + hashlib.sha256((key + channel_id).encode()).hexdigest()[:10]


def clean_name(text):
    """Turn a name, @name or link such as https://www.youtube.com/@name/videos into @name."""
    text = unquote(text.strip().strip('"'))
    found = re.search(r"@([^/?\s]+)", text)
    if not found and "/" in text:
        sys.exit("This is not a video link, and it has no @name. "
                 "Open the channel's page and copy the name that starts with @.")
    return "@" + (found.group(1) if found else text)


def list_videos(key, playlist, limit, first=None, last=None):
    """The newest videos of one list, posted from first to last. Returns (video IDs, True if there are more)."""
    first, last = str(first or ""), str(last or "9999")   # dates as text, such as 2026-12-31
    ids, page = [], {}
    for _ in range(MOST_PAGES):
        data = ask(key, "playlistItems", part="contentDetails", playlistId=playlist, maxResults=50, **page)
        days = {i["contentDetails"]["videoId"]: local_time(i["contentDetails"]["videoPublishedAt"])[:10]
                for i in data.get("items", []) if "videoPublishedAt" in i["contentDetails"]}   # no date = private
        ids += [video for video, day in days.items() if first <= day <= last]
        if len(ids) > limit:
            return ids[:limit], True
        # The list goes from new to old. When a whole page is too old, the next pages are too
        if not data.get("nextPageToken") or (days and max(days.values()) < first):
            return ids, False
        page = {"pageToken": data["nextPageToken"]}
    return ids, True


def find_videos(key, channel, limit, first=None, last=None):
    """The newest Shorts and the newest normal videos. Returns ({video id: "Short", "Normal" or ""}, more).

    more is True if there are other videos in these dates that were left out.
    YouTube keeps a list of each kind. The list's ID is the channel's ID with UUSH (Shorts) or
    UULF (normal videos) in place of UC. YouTube does not document these lists, so they could stop
    working. Then we use the list of all uploads, and the type stays empty (unknown).
    """
    found, worked, more = {}, False, False
    for start, kind in (("UUSH", "Short"), ("UULF", "Normal")):
        try:
            ids, left_out = list_videos(key, start + channel["id"][2:], limit, first, last)
            worked, more = True, more or left_out
        except ApiError as e:
            if e.reason != "playlistNotFound":   # not found = the channel has no videos of this kind
                raise
            ids = []
        print(f"{kind} videos: {len(ids)}")
        found.update({video: kind for video in ids})
    if not worked:
        ids, more = list_videos(key, channel["contentDetails"]["relatedPlaylists"]["uploads"], limit, first, last)
        found = {video: "" for video in ids}
        print("YouTube did not say which videos are Shorts, so the type is unknown.")
    return found, more


def find_video_id(text):
    """The ID in a link to one video, such as watch?v=ID, youtu.be/ID or shorts/ID. None for a channel."""
    found = re.search(r"(?:[?&]v=|youtu\.be/|/shorts/|/live/|/embed/)([\w-]{11})(?![\w-])", text)
    return found.group(1) if found else None


def find_type(key, channel, video):
    """"Short", "Normal" or "" (unknown) for one video. It looks in the same lists as find_videos."""
    for start, kind in (("UUSH", "Short"), ("UULF", "Normal")):
        try:
            if ask(key, "playlistItems", part="contentDetails", videoId=video,
                   playlistId=start + channel["id"][2:]).get("items"):
                return kind
        except ApiError as e:
            if e.reason not in ("playlistNotFound", "videoNotFound"):
                raise
    return ""


def write_csv(name, columns, rows):
    with open(FOLDER / f"{name}.csv", "w", encoding="utf-8-sig", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(columns)
        writer.writerows(rows)
    print(f"{name}.csv: {len(rows)} rows")


def channel_numbers(channel):
    """The subscribers, views and number of videos of a channel. None = the channel hides it."""
    numbers = channel.get("statistics", {})
    subscribers = None if numbers.get("hiddenSubscriberCount") else numbers.get("subscriberCount")
    return subscribers, numbers.get("viewCount"), numbers.get("videoCount")


def download(key, text, video_limit, comment_limit, first=None, last=None):
    """text is a channel name, a link to a channel or a link to one video. The dates are only for a channel.

    Returns a message that says what was downloaded.
    """
    one = find_video_id(text)
    if one:
        video = ask(key, "videos", part="snippet", id=one).get("items")
        if not video:
            sys.exit("There is no public video with this link.")
        found = ask(key, "channels", part="snippet,contentDetails,statistics",
                    id=video[0]["snippet"]["channelId"]).get("items")
    else:
        found = ask(key, "channels", part="snippet,contentDetails,statistics",
                    forHandle=clean_name(text)).get("items")
    if not found:
        sys.exit("The channel of this video was not found." if one else
                 f"There is no channel named {clean_name(text)}. Copy the @name from the channel's page.")
    channel = found[0]
    name = channel["snippet"]["title"][:50]
    print(f"Channel: {name}")

    more = False
    if one:
        types = {one: find_type(key, channel, one)}
    else:
        types, more = find_videos(key, channel, video_limit, first, last)
    if not types and more:
        sys.exit("These dates are too old: this channel has more than 5,000 newer videos.")
    if not types:
        sys.exit("This channel has no videos in these dates." if first or last else "This channel has no videos.")
    ids = list(types)
    videos = []
    for i in range(0, len(ids), 50):   # at most 50 videos in each request
        videos += ask(key, "videos", part="snippet,statistics,contentDetails", id=",".join(ids[i:i + 50])).get("items", [])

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
    write_csv("channels", ["username", "youtube_id", "saved_on", "subscribers", "views", "videos"],
              [[name, channel["id"], datetime.now(CAMBODIA).date(), *channel_numbers(channel)]])
    write_csv("posts", ["post_ref", "username", "content", "post_type", "created_at"], posts)
    write_csv("comments", ["post_ref", "username", "comment_text", "created_at"], comments)
    write_csv("totals", ["post_ref", "views", "likes", "comments"], totals)
    lengths = [[v["id"], to_seconds(v["contentDetails"].get("duration", ""))] for v in videos]
    write_csv("lengths", ["post_ref", "seconds"], [row for row in lengths if row[1]])   # 0 = not known
    write_csv("types", ["post_ref", "video_type"], [[v["id"], types[v["id"]]] for v in videos if types[v["id"]]])
    message = f"{len(videos)} {'video' if len(videos) == 1 else 'videos'} downloaded."
    if more and (first or last):
        message += f" There are more videos in these dates. Only the newest {video_limit} of each type were taken."
    return message


def main():
    parser = argparse.ArgumentParser(description="Download one YouTube channel with the official API.")
    parser.add_argument("channel", nargs="?", help="the @name of the channel, typed without the @, or a video link")
    parser.add_argument("--videos", type=int, default=15, help="number of newest videos of each type (default 15)")
    parser.add_argument("--comments", type=int, default=100, help="most comments per video (default 100)")
    parser.add_argument("--from", dest="first", type=date.fromisoformat, help="first day, such as 2026-12-01")
    parser.add_argument("--to", dest="last", type=date.fromisoformat, help="last day, such as 2026-12-31")
    options = parser.parse_args()
    sys.stdout.reconfigure(errors="replace")   # do not stop if the window cannot show a letter
    key = get_key("YOUTUBE_API_KEY")
    if not key:
        sys.exit("No YouTube key was found. Put YOUTUBE_API_KEY=your_key in the file .env. See the README.")
    channel = options.channel or input("Channel name or link, or a video link: ")
    if not channel.strip():
        sys.exit("Nothing was typed.")
    try:
        message = download(key, channel, options.videos, options.comments, options.first, options.last)
    except ApiError as e:
        sys.exit(f"YouTube said: {e}. No files were changed.")
    print("Next: python tools/import_csv.py my_data/youtube --real --replace --save")
    print(message)   # the last line, because the app shows it


if __name__ == "__main__":
    main()
