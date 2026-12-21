"""Reviewed customer-facing reply templates for operation outcomes.

Rendered only from verified facts (a ``verified`` reply only after the TMS confirms the change).
English and Hinglish are written here; Hindi and Tamil script wording is added in P4 and needs
native-speaker review, so those languages fall back to English for now.
"""
from __future__ import annotations

from datetime import date

_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September",
           "October", "November", "December")
_DAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")

TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "reattempt.verified": "Done. Your delivery is booked for {day} {month}, {weekday}, {slot} slot.",
        "reattempt.review": ("We sent your request for {day} {month}, {weekday}, {slot}, but could not confirm "
                             "it yet. Our delivery team will check and update you. Nothing else is needed from you."),
        "reattempt.rejected": ("We could not book {day} {month}, {weekday}, {slot}. Our delivery team will "
                               "contact you with another option."),
    },
    "hinglish": {
        "reattempt.verified": "{day} {month} ka {slot} slot book ho gaya hai.",
        "reattempt.review": ("{day} {month} {slot} ki request bhej di hai, par abhi confirm nahi ho payi. "
                             "Hamari delivery team check karke aapko update karegi."),
        "reattempt.rejected": ("{day} {month} {slot} book nahi ho paya. Hamari delivery team aapse doosra "
                               "option lekar sampark karegi."),
    },
}


def render(kind: str, language: str | None, *, booking_date: date, slot: str) -> tuple[str, str]:
    """Return (language_used, text)."""
    lang = language if language in TEMPLATES else "en"
    text = TEMPLATES[lang][kind].format(day=booking_date.day, month=_MONTHS[booking_date.month - 1],
                                        weekday=_DAYS[booking_date.weekday()], slot=slot)
    return lang, text
