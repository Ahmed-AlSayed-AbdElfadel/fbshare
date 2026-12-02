"""Caption: with 2+ phrasings the wording varies every share (never identical twice in a day). With exactly ONE phrasing it is used verbatim."""
import hashlib
import random

OPENERS = ["", "", "", "السلام عليكم ", "صباح الخير ", "مساء الخير ", "أهلاً ", "تحية طيبة "]
CLOSERS = ["", "", " 🌸", " ✨", " ❤️", " 🙏", " 💫", "."]


def cap_hash(text: str) -> str:
    return hashlib.sha1(" ".join(text.split()).encode("utf-8")).hexdigest()[:16]


def _words(t):
    import re
    return set(re.findall(r"\w+", t))


def _near_dup(text, others, limit=0.7):
    a = _words(text)
    for o in others:
        b = _words(o)
        if a and b and len(a & b) / len(a | b) >= limit:
            return True
    return False


def make_caption(db, day, variants, rng: random.Random, max_tries=200):
    """variants: list of phrasing strings for this page/post (provided by Ahmed). Returns (text, hash).
    Regenerates until the hash is new for the day (T19). Raises if it truly cannot (too few variants)."""
    if len(variants) == 1:       # ONE fixed caption (Ahmed's shop line + link): used verbatim every time, no greetings, no emoji, no uniqueness rule
        text = " ".join(variants[0].split()) if "\n" not in variants[0] else variants[0].strip()
        h = cap_hash(text)
        db.caption_add(day, h, text)
        return text, h
    for _ in range(max_tries):
        v = rng.choice(variants)
        text = (rng.choice(OPENERS) + v + rng.choice(CLOSERS)).strip()
        h = cap_hash(text)
        if not db.caption_used(day, h) and not _near_dup(text, db.captions_today(day)):
            db.caption_add(day, h, text)
            return text, h
    raise RuntimeError("not enough caption variants to stay unique today; add more phrasings")
