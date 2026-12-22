"""Reviewed customer-facing reply templates. Replies are never generated free-form.

Outcome replies (``reattempt.verified``) are rendered only from verified facts. Hindi and Tamil
wording is a first draft written for the pilot and must be reviewed by native speakers before
production (playbook page 15).
"""
from __future__ import annotations

from datetime import date
from typing import Any

MONTHS = {
    "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"),
    "hi": ("जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"),
    "ta": ("ஜனவரி", "பிப்ரவரி", "மார்ச்", "ஏப்ரல்", "மே", "ஜூன்", "ஜூலை", "ஆகஸ்ட்", "செப்டம்பர்", "அக்டோபர்",
           "நவம்பர்", "டிசம்பர்"),
}
WEEKDAYS = {
    "en": ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"),
    "hi": ("सोमवार", "मंगलवार", "बुधवार", "गुरुवार", "शुक्रवार", "शनिवार", "रविवार"),
    "ta": ("திங்கள்", "செவ்வாய்", "புதன்", "வியாழன்", "வெள்ளி", "சனி", "ஞாயிறு"),
}
SLOT_NAMES = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "மதியம்", "evening": "மாலை"},
}
LANGUAGE_BUTTONS = "English · हिंदी · Hinglish · தமிழ்"

TEMPLATES: dict[str, dict[str, str]] = {
    "en": {
        "opening.schedule": "Hi from {brand}. We couldn't deliver your order {awb}. Which day and time suit you: morning, afternoon or evening?",
        "opening.address": "Hi from {brand}. We couldn't deliver your order {awb} because of an address problem. Please share your house or flat number, street, a nearby landmark and the 6-digit PIN.",
        "opening.refused": "Hi from {brand}. The courier noted that order {awb} was refused. Do you recognise this order, and would you still like it delivered?",
        "opening.cod": "Hi from {brand}. We couldn't deliver your cash-on-delivery order {awb}. Would you like to pay online instead, or should we try again later?",
        "ask.day_slot": "Which day and time suit you: morning, afternoon or evening?",
        "ask.day": "Which day suits you? We can deliver on {options}.",
        "ask.slot": "Which time on {date} suits you: morning, afternoon or evening?",
        "readback": "Shall I book {date}, {slot} slot?",
        "date.invalid": "We can't deliver on {requested}. We can deliver on {options}. Which day works for you?",
        "clarify.no_proposal": "Happy to help. Which day and time should we deliver: morning, afternoon or evening?",
        "clarify.other": "Sorry, I didn't get that. Which day and time should we deliver: morning, afternoon or evening?",
        "deny.ask_again": "No problem. Which day and time would you prefer instead?",
        "handoff": "I'll pass this to our delivery team. They will contact you shortly.",
        "stop.receipt": "Okay, we will not message you again about this order.",
        "status.booked": "Your delivery is booked for {date}, {slot} slot. Reply with a new day or time if you need to change it.",
        "status.review": "Our delivery team is checking your booking and will update you.",
        "status.pending": "We are confirming your booking with the courier and will update you shortly.",
        "reattempt.verified": "Done. Your delivery is booked for {date}, {slot} slot.",
        "reattempt.review": "We sent your request for {date}, {slot}, but could not confirm it yet. Our delivery team will check and update you. Nothing else is needed from you.",
        "reattempt.rejected": "We could not book {date}, {slot}. Our delivery team will contact you with another option.",
        "opening.neutral": "Hi from {brand}. We couldn't deliver your order {awb}. Please reply in your language: " + LANGUAGE_BUTTONS + ". Which day and time suit you?",
    },
    "hinglish": {
        "opening.schedule": "Namaste, {brand} se. Aapka order {awb} deliver nahi ho paya. Kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
        "opening.address": "Namaste, {brand} se. Address ki wajah se aapka order {awb} deliver nahi ho paya. Kripya ghar/flat number, street, paas ka landmark aur 6-digit PIN bhejiye.",
        "opening.refused": "Namaste, {brand} se. Courier ke hisaab se order {awb} refuse hua tha. Kya yeh order aapka hai, aur kya aap ise abhi bhi lena chahenge?",
        "opening.cod": "Namaste, {brand} se. Aapka COD order {awb} deliver nahi ho paya. Kya aap online payment karna chahenge, ya hum baad mein dobara try karein?",
        "ask.day_slot": "Kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
        "ask.day": "Kaunsa din theek rahega? Hum {options} ko deliver kar sakte hain.",
        "ask.slot": "{date} ko kaunsa time theek rahega: subah, dopahar ya shaam?",
        "readback": "{date}, {slot} slot confirm kar doon?",
        "date.invalid": "{requested} ko delivery nahi ho sakti. Hum {options} ko deliver kar sakte hain. Kaunsa din theek rahega?",
        "clarify.no_proposal": "Zaroor. Kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
        "clarify.other": "Maaf kijiye, samajh nahi paya. Kaunsa din aur time theek rahega: subah, dopahar ya shaam?",
        "deny.ask_again": "Koi baat nahi. Kaunsa din aur time aapke liye theek rahega?",
        "handoff": "Main yeh hamari delivery team ko de raha hoon. Woh jaldi aapse sampark karenge.",
        "stop.receipt": "Theek hai, is order ke baare mein aapko dobara message nahi karenge.",
        "status.booked": "Aapki delivery {date}, {slot} slot ke liye book hai. Badalna ho toh naya din ya time bhejiye.",
        "status.review": "Hamari delivery team aapki booking check kar rahi hai aur aapko update karegi.",
        "status.pending": "Hum courier se aapki booking confirm kar rahe hain, jaldi update karenge.",
        "reattempt.verified": "{day} {month} ka {slot} slot book ho gaya hai.",
        "reattempt.review": "{day} {month} {slot} ki request bhej di hai, par abhi confirm nahi ho payi. Hamari delivery team check karke aapko update karegi.",
        "reattempt.rejected": "{day} {month} {slot} book nahi ho paya. Hamari delivery team aapse doosra option lekar sampark karegi.",
    },
    "hi": {
        "opening.schedule": "नमस्ते, {brand} से। आपका ऑर्डर {awb} डिलीवर नहीं हो पाया। कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "opening.address": "नमस्ते, {brand} से। पते की समस्या के कारण आपका ऑर्डर {awb} डिलीवर नहीं हो पाया। कृपया मकान/फ़्लैट नंबर, गली, पास का लैंडमार्क और 6 अंकों का पिन भेजें।",
        "opening.refused": "नमस्ते, {brand} से। कूरियर के अनुसार ऑर्डर {awb} लेने से मना किया गया था। क्या यह ऑर्डर आपका है, और क्या आप इसे अब भी लेना चाहेंगे?",
        "opening.cod": "नमस्ते, {brand} से। आपका कैश-ऑन-डिलीवरी ऑर्डर {awb} डिलीवर नहीं हो पाया। क्या आप ऑनलाइन भुगतान करना चाहेंगे, या हम बाद में फिर से कोशिश करें?",
        "ask.day_slot": "कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "ask.day": "कौन सा दिन ठीक रहेगा? हम {options} को डिलीवर कर सकते हैं।",
        "ask.slot": "{date} को कौन सा समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "readback": "क्या मैं {date}, {slot} का स्लॉट बुक कर दूँ?",
        "date.invalid": "{requested} को डिलीवरी नहीं हो सकती। हम {options} को डिलीवर कर सकते हैं। कौन सा दिन ठीक रहेगा?",
        "clarify.no_proposal": "ज़रूर। कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "clarify.other": "माफ़ कीजिए, मैं समझ नहीं पाया। कौन सा दिन और समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "deny.ask_again": "कोई बात नहीं। आपके लिए कौन सा दिन और समय ठीक रहेगा?",
        "handoff": "मैं यह हमारी डिलीवरी टीम को दे रहा हूँ। वे जल्द ही आपसे संपर्क करेंगे।",
        "stop.receipt": "ठीक है, इस ऑर्डर के बारे में हम आपको दोबारा संदेश नहीं भेजेंगे।",
        "status.booked": "आपकी डिलीवरी {date}, {slot} के लिए बुक है। बदलना हो तो नया दिन या समय भेजें।",
        "status.review": "हमारी डिलीवरी टीम आपकी बुकिंग की जाँच कर रही है और आपको अपडेट करेगी।",
        "status.pending": "हम कूरियर से आपकी बुकिंग की पुष्टि कर रहे हैं, जल्द ही अपडेट करेंगे।",
        "reattempt.verified": "{date} को {slot} की डिलीवरी बुक हो गई है।",
        "reattempt.review": "{date}, {slot} का अनुरोध भेज दिया गया है, पर अभी पुष्टि नहीं हो पाई। हमारी डिलीवरी टीम जाँच करके आपको बताएगी।",
        "reattempt.rejected": "{date}, {slot} बुक नहीं हो पाया। हमारी डिलीवरी टीम दूसरा विकल्प लेकर आपसे संपर्क करेगी।",
    },
    "ta": {
        "opening.schedule": "வணக்கம், {brand} சார்பாக. உங்கள் ஆர்டர் {awb} டெலிவரி செய்ய முடியவில்லை. எந்த நாள் மற்றும் நேரம் வசதி: காலை, மதியம் அல்லது மாலை?",
        "opening.address": "வணக்கம், {brand} சார்பாக. முகவரி பிரச்சனையால் உங்கள் ஆர்டர் {awb} டெலிவரி செய்ய முடியவில்லை. வீடு/பிளாட் எண், தெரு, அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடு அனுப்பவும்.",
        "opening.refused": "வணக்கம், {brand} சார்பாக. ஆர்டர் {awb} மறுக்கப்பட்டதாக கூரியர் குறிப்பிட்டுள்ளார். இந்த ஆர்டர் உங்களுடையதா, இன்னும் பெற விரும்புகிறீர்களா?",
        "opening.cod": "வணக்கம், {brand} சார்பாக. உங்கள் கேஷ்-ஆன்-டெலிவரி ஆர்டர் {awb} டெலிவரி செய்ய முடியவில்லை. ஆன்லைனில் செலுத்த விரும்புகிறீர்களா, அல்லது பிறகு மீண்டும் முயற்சிக்கலாமா?",
        "ask.day_slot": "எந்த நாள் மற்றும் நேரம் வசதி: காலை, மதியம் அல்லது மாலை?",
        "ask.day": "எந்த நாள் வசதி? {options} அன்று டெலிவரி செய்யலாம்.",
        "ask.slot": "{date} அன்று எந்த நேரம் வசதி: காலை, மதியம் அல்லது மாலை?",
        "readback": "{date}, {slot} நேரத்தை பதிவு செய்யட்டுமா?",
        "date.invalid": "{requested} அன்று டெலிவரி செய்ய முடியாது. {options} அன்று டெலிவரி செய்யலாம். எந்த நாள் வசதி?",
        "clarify.no_proposal": "நிச்சயமாக. எந்த நாள் மற்றும் நேரம் வசதி: காலை, மதியம் அல்லது மாலை?",
        "clarify.other": "மன்னிக்கவும், புரியவில்லை. எந்த நாள் மற்றும் நேரம் வசதி: காலை, மதியம் அல்லது மாலை?",
        "deny.ask_again": "பரவாயில்லை. உங்களுக்கு எந்த நாள் மற்றும் நேரம் வசதி?",
        "handoff": "இதை எங்கள் டெலிவரி குழுவிடம் ஒப்படைக்கிறேன். அவர்கள் விரைவில் உங்களை தொடர்பு கொள்வார்கள்.",
        "stop.receipt": "சரி, இந்த ஆர்டர் பற்றி மீண்டும் செய்தி அனுப்ப மாட்டோம்.",
        "status.booked": "உங்கள் டெலிவரி {date}, {slot} நேரத்துக்கு பதிவு செய்யப்பட்டுள்ளது. மாற்ற வேண்டுமெனில் புதிய நாள் அல்லது நேரத்தை அனுப்பவும்.",
        "status.review": "எங்கள் டெலிவரி குழு உங்கள் பதிவை சரிபார்த்து தெரிவிக்கும்.",
        "status.pending": "கூரியருடன் உங்கள் பதிவை உறுதி செய்கிறோம், விரைவில் தெரிவிப்போம்.",
        "reattempt.verified": "{date}, {slot} டெலிவரி பதிவு செய்யப்பட்டது.",
        "reattempt.review": "{date}, {slot} கோரிக்கை அனுப்பப்பட்டது, ஆனால் இன்னும் உறுதி செய்ய முடியவில்லை. எங்கள் டெலிவரி குழு சரிபார்த்து தெரிவிக்கும்.",
        "reattempt.rejected": "{date}, {slot} பதிவு செய்ய முடியவில்லை. எங்கள் டெலிவரி குழு வேறு வாய்ப்புடன் தொடர்பு கொள்ளும்.",
    },
}


def _script(lang: str) -> str:
    return lang if lang in ("hi", "ta") else "en"


def format_date(d: date, lang: str) -> str:
    s = _script(lang)
    if s == "ta":
        return f"{MONTHS[s][d.month - 1]} {d.day}, {WEEKDAYS[s][d.weekday()]}"
    return f"{d.day} {MONTHS[s][d.month - 1]}, {WEEKDAYS[s][d.weekday()]}"


def format_options(dates: list[date], lang: str) -> str:
    return ", ".join(format_date(d, lang) for d in dates)


def slot_name(slot: str, lang: str) -> str:
    return SLOT_NAMES[_script(lang)][slot]


def render(kind: str, language: str | None, *, booking_date: date | None = None, slot: str | None = None,
           **params: Any) -> tuple[str, str]:
    """Return (language_used, text)."""
    lang = language if language in TEMPLATES and kind in TEMPLATES[language] else "en"
    values: dict[str, Any] = dict(params)
    if booking_date is not None:
        values.update(date=format_date(booking_date, lang), day=booking_date.day,
                      month=MONTHS[_script(lang)][booking_date.month - 1])
    if slot is not None:
        values["slot"] = slot_name(slot, lang)
    return lang, TEMPLATES[lang][kind].format(**values)
