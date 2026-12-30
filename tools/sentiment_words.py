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
# Positive words, grouped by reason. The first group that matches gives the reason.
POSITIVE = {
    "thanks": ["thanks", "thank you", "tysm"],
    "funny": ["funny", "hilarious"],
    "excited for more": ["can't wait", "keep going", "want to try", "need to try", "count me in"],
    "good content": ["amazing", "great", "nice", "beautiful", "wow", "well done", "good", "awesome",
                     "best", "perfect", "excellent", "goated"],
    "love or support": ["love", "respect", "congratulations", "made my day"],
}

# A comment with no positive or negative word is neutral. These words only give its reason.
NEUTRAL = {
    "asks for the next video": ["next part", "next video", "next volume", "next episode", "part 2",
                                "when will", "waiting for"],
    "joke": ["lol", "lmao"],
    "greeting": ["hello", "hi", "hey", "good morning", "good night"],
}

# Emojis
NEGATIVE_EMOJIS = ["👎", "😡", "🤮"]
POSITIVE_EMOJIS = ["❤", "😍", "🥰", "👍", "👏", "🔥"]   # reason: love or support
JOKE_EMOJIS = ["😂", "🤣", "💀"]


def has_word(text, words):
    """True if the text has one of the words. \\b means whole words only."""
    return any(re.search(rf"\b{re.escape(word)}\b", text.lower()) for word in words)


def find_reason(text, groups):
    """The reason of the first group with a matching word, or None."""
    for reason, words in groups.items():
        if has_word(text, words):
            return reason
    return None


def label_with_words(text):
    """Returns (sentiment, reason). Negative words are checked first, then positive words."""
    text = text.replace("\u2019", "'")   # phones often type a curly apostrophe
    reason = find_reason(text, NEGATIVE)
    if reason or any(emoji in text for emoji in NEGATIVE_EMOJIS):
        return "negative", reason or "dislike"
    reason = find_reason(text, POSITIVE)
    if reason or any(emoji in text for emoji in POSITIVE_EMOJIS):
        return "positive", reason or "love or support"
    return "neutral", neutral_reason(text)


def neutral_reason(text):
    if re.search(r"https?://|\b\d{1,2}:\d{2}\b", text):
        return "timestamp or link"
    reason = find_reason(text, NEUTRAL)
    if reason == "asks for the next video":
        return reason
    if "?" in text:
        return "question"
    if any(emoji in text for emoji in JOKE_EMOJIS):
        return "joke"
    return reason or "other"
