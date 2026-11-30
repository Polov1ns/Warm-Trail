import re


_EMAIL = re.compile(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b")
_PHONE = re.compile(r"(?<!\w)(?:\+?\d[\d\s().-]{7,}\d)(?!\w)")
_SECRET = re.compile(r"(?i)\b(?:sk-[A-Za-z0-9_-]{12,}|AIza[A-Za-z0-9_-]{20,})\b")
_URL = re.compile(r"https?://\S+", re.IGNORECASE)


def redact_for_external_ai(text: str) -> str:
    text = _SECRET.sub("[SECRET REDACTED]", text)
    text = _EMAIL.sub("[EMAIL REDACTED]", text)
    text = _PHONE.sub("[PHONE REDACTED]", text)
    return _URL.sub("[LINK REDACTED]", text)
