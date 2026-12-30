"""Label every comment as positive, negative or neutral, and give the reason for negative ones.

Run on a fresh database (files 1, 2 and 5):  python tools/label_sentiment.py --port 3306
The normal way uses the word lists below. It is simple, works offline and is easy to explain.
Add --gemini to let Gemini choose the labels. This sends the comment texts to Google and
needs gemini_key.txt. If Gemini fails, the word lists are used.
"""
import json
import re
from pathlib import Path

from common import connect, read_options, write_data

# Negative words, grouped by reason
NEGATIVE = {
    "price": ["expensive", "overpriced", "not worth"],
    "slow service": ["slow", "waited"],
    "rude people": ["rude"],
    "too crowded": ["crowded"],
    "misleading": ["misleading", "nothing like", "fake"],
    "poor quality": ["bad quality", "ripped", "faded", "broken", "dirty", "cold", "salty",
                     "tasteless", "disappointed"],
}
POSITIVE = ["amazing", "great", "nice", "love", "beautiful", "wow", "respect", "congratulations",
            "well done", "good", "keep going", "thanks", "made my day", "want to try",
            "need to try", "count me in"]


def has_word(text, words):
    """True if the text has one of the words. \\b means whole words only."""
    return any(re.search(rf"\b{re.escape(word)}\b", text.lower()) for word in words)


def label_with_words(text):
    """Returns (sentiment, reason). Negative words are checked first."""
    for reason, words in NEGATIVE.items():
        if has_word(text, words):
            return "negative", reason
    return ("positive" if has_word(text, POSITIVE) else "neutral"), None


def label_with_gemini(texts):
    """Ask Gemini to label all the different texts at once. Returns {text: (sentiment, reason)}."""
    import requests
    key = (Path(__file__).parent.parent / "gemini_key.txt").read_text(encoding="utf-8-sig").strip()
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
    labels = {text: label_with_words(text) for text in different}
    if read_options().gemini:
        try:
            labels = label_with_gemini(different)
        except Exception as e:   # no key, no internet or a bad answer
            print(f"Gemini was not used ({type(e).__name__}). Using the word lists.")
    write_data("comment_sentiment", "comment_sentiment", ["comment_id", "sentiment", "reason"],
               [(comment, *labels[text]) for comment, text in comments])
