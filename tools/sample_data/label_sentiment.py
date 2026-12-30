"""Label every comment as positive, negative or neutral, and give the reason for negative ones.

Run on a fresh database (files 1, 2 and 5):  python tools/sample_data/label_sentiment.py --port 3306
The normal way uses the word lists in tools/sentiment_words.py. It is simple, works offline and is easy to explain.
Add --gemini to let Gemini choose the labels. This sends the comment texts to Google and
needs GEMINI_API_KEY in the file .env. If Gemini fails, the word lists are used.
"""
import json
import sys
from pathlib import Path

from common import connect, read_options, write_data

TOOLS = Path(__file__).parent.parent
sys.path += [str(TOOLS), str(TOOLS.parent / "app")]   # sentiment_words.py and keys.py are in these folders
from keys import get_key   # noqa: E402
from sentiment_words import label_with_words   # noqa: E402


def label_with_gemini(texts):
    """Ask Gemini to label all the different texts at once. Returns {text: (sentiment, reason)}."""
    import requests
    key = get_key("GEMINI_API_KEY")
    if not key:
        raise ValueError("no Gemini key")
    prompt = ("Label each social media comment. Reply with a JSON list in the same order. Each item: "
              '{"sentiment": "positive", "negative" or "neutral", "reason": 1-3 words, such as '
              '"price", "slow service" or "great photo", or null if there is no clear reason}.\n'
              + json.dumps(texts))
    reply = requests.post(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent",
        headers={"x-goog-api-key": key}, timeout=120,
        json={"contents": [{"parts": [{"text": prompt}]}],
              "generationConfig": {"responseMimeType": "application/json"}})
    reply.raise_for_status()
    items = json.loads(reply.json()["candidates"][0]["content"]["parts"][0]["text"])
    if len(items) != len(texts) or any(
            i["sentiment"] not in ("positive", "negative", "neutral") for i in items):
        raise ValueError("Gemini did not label every comment correctly")
    return {t: (i["sentiment"], str(i["reason"])[:100] if i.get("reason") else None)
            for t, i in zip(texts, items)}


if __name__ == "__main__":
    con = connect()
    cur = con.cursor()
    cur.execute("SELECT comment_id, comment_text FROM comments ORDER BY comment_id")
    comments = cur.fetchall()
    con.close()

    different = sorted({text for _, text in comments})
    labels = {}
    for text in different:
        sentiment, reason = label_with_words(text)
        labels[text] = sentiment, reason if sentiment == "negative" else None   # as in the results document
    if read_options().gemini:
        try:
            labels = label_with_gemini(different)
        except Exception as e:   # no key, no internet or a bad answer
            print(f"Gemini was not used ({type(e).__name__}). Using the word lists.")
    write_data("comment_sentiment", "comment_sentiment", ["comment_id", "sentiment", "reason"],
               [(comment, *labels[text]) for comment, text in comments])
