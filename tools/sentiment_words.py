"""Word lists that label a comment as positive, negative or neutral.

Used by import_csv.py and sample_data/label_sentiment.py. Simple, offline and easy to explain.
"""
import re

# Negative words, grouped by reason
NEGATIVE = {
    "price": ["expensive", "overpriced", "not worth"],
    "slow service": ["slow", "waited"],
    "rude people": ["rude"],
    "too crowded": ["crowded"],
    "misleading": ["misleading", "nothing like", "fake"],
    "poor quality": ["bad quality", "ripped", "faded", "broken", "dirty", "cold", "salty",
                     "tasteless", "disappointed"],
    "dislike": ["bad", "boring", "hate", "worst", "terrible", "scam"],   # no clear reason
}
POSITIVE = ["amazing", "great", "nice", "love", "beautiful", "wow", "respect", "congratulations",
            "well done", "good", "keep going", "thanks", "made my day", "want to try",
            "need to try", "count me in"]

# Emojis, for real comments
NEGATIVE_EMOJIS = ["👎", "😡", "🤮"]
POSITIVE_EMOJIS = ["❤", "😍", "🥰", "👍", "👏", "🔥"]


def has_word(text, words):
    """True if the text has one of the words. \\b means whole words only."""
    return any(re.search(rf"\b{re.escape(word)}\b", text.lower()) for word in words)


def label_with_words(text):
    """Returns (sentiment, reason). Negative words are checked first."""
    for reason, words in NEGATIVE.items():
        if has_word(text, words):
            return "negative", reason
    if any(emoji in text for emoji in NEGATIVE_EMOJIS):
        return "negative", "dislike"
    good = has_word(text, POSITIVE) or any(emoji in text for emoji in POSITIVE_EMOJIS)
    return ("positive" if good else "neutral"), None
