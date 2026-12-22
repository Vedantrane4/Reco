"""Local, deterministic interpretation of a customer turn (no external model).

Output follows the constrained schema from the playbook (enumerated fields only)::

    {"intent": "reattempt" | "confirm" | "deny" | "stop" | "language" | "other",
     "language": "en" | "hinglish" | "hi" | "ta" | None,
     "day_offset": int | None, "date": "YYYY-MM-DD" | None,
     "slot": "morning" | "afternoon" | "evening" | None,
     "affirm": bool, "negate": bool, "needs_clarification": bool}

Relative days ("kal", "parso", weekday names) resolve against the server clock in IST. "Kal" is
read as tomorrow because a delivery conversation is about the future. P4 extends this with
address, payment and refusal intents and a model fallback on sanitised text.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta

from app.clock import to_ist

LANGS = ("en", "hinglish", "hi", "ta")
LANGUAGE_CHOICES = {
    "english": "en", "hindi": "hi", "हिंदी": "hi", "हिन्दी": "hi", "hinglish": "hinglish",
    "tamil": "ta", "தமிழ்": "ta",
}
MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
     "november", "december"])}
MONTHS.update({k[:3]: v for k, v in list(MONTHS.items())})
MONTHS.update({"sept": 9, "दिसंबर": 12, "जनवरी": 1, "டிசம்பர்": 12, "ஜனவரி": 1})

# Each entry: (pattern, value). Patterns are matched on normalised lowercase text.
DAY_WORDS: list[tuple[str, int]] = [
    (r"\bday after tomorrow\b", 2), (r"\bparso[nm]?\b", 2), (r"\bparson\b", 2), (r"परसों", 2),
    (r"நாளை\s*மறுநாள்", 2), (r"நாளை மறுதினம்", 2),
    (r"\btomorrow\b", 1), (r"\btmrw\b", 1), (r"\bkal\b", 1), (r"कल", 1), (r"நாளைக்கு|நாளை", 1),
    (r"\btoday\b", 0), (r"\baaj\b", 0), (r"आज", 0), (r"இன்று", 0), (r"இன்னைக்கு", 0),
]
WEEKDAYS: list[tuple[str, int]] = [
    (r"\bmon(day)?\b|\bsomvaa?r\b|सोमवार|திங்கள்கிழமை|திங்கள்", 0),
    (r"\btue(s|sday)?\b|\bmangalvaa?r\b|मंगलवार|செவ்வாய்க்கிழமை|செவ்வாய்", 1),
    (r"\bwed(nesday)?\b|\bbudh(h)?vaa?r\b|बुधवार|புதன்கிழமை|புதன்", 2),
    (r"\bthu(rs|rsday)?\b|\bguru?vaa?r\b|गुरुवार|வியாழக்கிழமை|வியாழன்", 3),
    (r"\bfri(day)?\b|\bshukra?vaa?r\b|शुक्रवार|வெள்ளிக்கிழமை|வெள்ளி", 4),
    (r"\bsat(urday)?\b|\bshani?vaa?r\b|शनिवार|சனிக்கிழமை|சனி", 5),
    (r"\bsun(day)?\b|\bravi?vaa?r\b|\bitvaa?r\b|रविवार|ஞாயிற்றுக்கிழமை|ஞாயிறு", 6),
]
SLOTS: list[tuple[str, str]] = [
    (r"\bmorning\b|\bsubah\b|\bsubha\b|\bsavere\b|सुबह|காலையில்|காலை", "morning"),
    (r"\bafternoon\b|\bdopahar\b|\bdopehar\b|\bnoon\b|दोपहर|மதியத்தில்|மதியம்", "afternoon"),
    (r"\bevening\b|\bshaam\b|\bsham\b|शाम|மாலையில்|மாலை", "evening"),
]
AFFIRM = (r"\byes\b|\byeah\b|\byep\b|\bok(ay)?\b|\bconfirm(ed)?\b|\bsure\b|\bcorrect\b|\bhaan?\b|\bha\b|\bhaa\b"
          r"|\bji\b|\bsahi\b|\btheek\b|\bthik\b|\bbilkul\b|हाँ|हां|ठीक|सही|ஆம்|சரி|ஓகே")
NEGATE = r"\bno\b|\bnot\b|\bnahi?n?\b|\bnahin\b|\bnope\b|\bmat\b|नहीं|இல்லை|வேண்டாம்"
STOP = (r"^\s*(stop|unsubscribe|band karo|बंद करो|நிறுத்து)\s*[.!]*\s*$"
        r"|\b(stop|don'?t) (messaging|texting|contacting|calling) me\b|\bmessage mat karo\b|\bmat bhejo\b"
        r"|\bmujhe message mat\b|मैसेज मत|மெசேஜ் அனுப்ப வேண்டாம்")
HINGLISH_TOKENS = {
    "kal", "parso", "aaj", "subah", "shaam", "sham", "dopahar", "haan", "han", "nahi", "nahin", "bhej", "bhejo",
    "do", "mein", "me", "theek", "thik", "hai", "ho", "kar", "karo", "doon", "ji", "sahi", "bilkul", "wala",
    "ka", "ki", "ke", "aap", "mera", "mujhe", "kya", "kab", "tak", "abhi", "chahiye", "dena", "lena",
}
DATE_NUMERIC = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")
DATE_DAY_MONTH = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-zA-Z\u0900-\u097F\u0B80-\u0BFF]+)")
DATE_MONTH_DAY = re.compile(r"\b([a-zA-Z]+)\s+(\d{1,2})(?:st|nd|rd|th)?\b")


@dataclass(frozen=True)
class Interpretation:
    intent: str
    language: str | None
    day_offset: int | None
    date: str | None
    slot: str | None
    affirm: bool
    negate: bool
    needs_clarification: bool
    meaningful: bool

    def as_dict(self) -> dict:
        return asdict(self)


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFC", text).strip().lower()
    return re.sub(r"\s+", " ", text)


WEAK_TOKENS = {"do", "me", "ho", "ka", "ki", "ke"}  # also common English or too short to decide alone


def _native_words(pattern: str) -> str:
    """Make Devanagari/Tamil literals match whole words only (\\b is unreliable for these scripts)."""
    def wrap(m: re.Match) -> str:
        return rf"(?<![\u0900-\u097F\u0B80-\u0BFF]){m.group(0)}(?![\u0900-\u097F\u0B80-\u0BFF])"
    return re.sub(r"[\u0900-\u097F\u0B80-\u0BFF][\u0900-\u097F\u0B80-\u0BFF\s]*[\u0900-\u097F\u0B80-\u0BFF]|"
                  r"[\u0900-\u097F\u0B80-\u0BFF]", wrap, pattern)


DAY_WORDS = [(_native_words(p), v) for p, v in DAY_WORDS]
WEEKDAYS = [(_native_words(p), v) for p, v in WEEKDAYS]
SLOTS = [(_native_words(p), v) for p, v in SLOTS]
AFFIRM = _native_words(AFFIRM)
NEGATE = _native_words(NEGATE)


def detect_language(text: str) -> str | None:
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "ta"
    if re.search(r"[\u0900-\u097F]", text):
        return "hi"
    words = re.findall(r"[a-z']+", text)
    if not words:
        return None
    strong = sum(w in HINGLISH_TOKENS and w not in WEAK_TOKENS for w in words)
    if strong >= 1 and not _mostly_english(words):
        return "hinglish"
    return "en"


def _mostly_english(words: list[str]) -> bool:
    english = {"the", "please", "deliver", "delivery", "tomorrow", "today", "morning", "evening", "afternoon",
               "yes", "no", "can", "you", "it", "on", "at", "in", "is", "my", "i", "want", "would", "like"}
    hits_en = sum(w in english for w in words)
    hits_hi = sum(w in HINGLISH_TOKENS and w not in {"do", "me", "ho"} for w in words)
    return hits_en > hits_hi * 2 and hits_hi <= 1 and len(words) >= 4


def _resolve_date(text: str, today: date) -> tuple[int | None, date | None]:
    if m := DATE_NUMERIC.search(text):
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return (d - today).days, d
        except ValueError:
            return None, None
    for pattern in (DATE_DAY_MONTH, DATE_MONTH_DAY):
        for m in pattern.finditer(text):
            a, b = m.group(1), m.group(2)
            day_s, month_s = (a, b) if pattern is DATE_DAY_MONTH else (b, a)
            month = MONTHS.get(month_s.lower())
            if month:
                try:
                    d = date(today.year, month, int(day_s))
                    if d < today - timedelta(days=7):  # "2 January" said in late December
                        d = date(today.year + 1, month, int(day_s))
                except ValueError:
                    return None, None
                return (d - today).days, d
    for pattern, offset in DAY_WORDS:
        if re.search(pattern, text):
            return offset, today + timedelta(days=offset)
    for pattern, weekday in WEEKDAYS:
        if re.search(pattern, text):
            delta = (weekday - today.weekday()) % 7
            return delta, today + timedelta(days=delta)
    return None, None


def interpret(text: str, now: datetime) -> Interpretation:
    raw = normalise(text)
    today = to_ist(now).date()
    lang = detect_language(raw)
    words = re.findall(r"\w+", raw)
    offset, d = _resolve_date(raw, today)
    slot = next((value for pattern, value in SLOTS if re.search(pattern, raw)), None)
    # Meaningful = carries content (native script, a date/slot, or a real sentence). A bare
    # "ok"/"yes" is not, so it never switches the conversation language.
    meaningful = (bool(re.search(r"[\u0900-\u097F\u0B80-\u0BFF]", raw)) or len(words) >= 3
                  or d is not None or slot is not None)
    if raw.strip(" .!") in LANGUAGE_CHOICES:
        choice = LANGUAGE_CHOICES[raw.strip(" .!")]
        return Interpretation("language", choice, None, None, None, False, False, False, True)
    if re.search(STOP, raw):  # priority interrupt: overrides every other intent in the turn
        return Interpretation("stop", lang, None, None, None, False, False, False, meaningful)
    negate = bool(re.search(NEGATE, raw))
    affirm = bool(re.search(AFFIRM, raw)) and not negate
    if d is not None or slot is not None:
        intent = "reattempt"
    elif affirm:
        intent = "confirm"
    elif negate:
        intent = "deny"
    else:
        intent = "other"
    return Interpretation(intent, lang, offset, d.isoformat() if d else None, slot, affirm, negate,
                          intent == "other", meaningful)
