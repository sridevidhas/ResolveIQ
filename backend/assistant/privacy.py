"""Privacy helpers for anything that might leave the application.

Two layers protect customers:
  1. restrict_external_ai: records of restricted customers are never sent.
  2. mask_pii: for everyone else, emails and phone numbers are removed from
     the free text, and customers are referred to by ID only (never by name).

Masking is best effort: regexes cannot catch every personal detail (for
example a name typed inside a complaint). That is why the data sent is also
kept to the minimum needed.
"""
import re

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RE = re.compile(r"(?<![\w])\+?\d[\d\s().-]{7,}\d(?![\w])")


def mask_pii(text):
    text = EMAIL_RE.sub("[email removed]", text or "")
    return PHONE_RE.sub("[phone removed]", text)


def external_ai_allowed(customer):
    """False when the customer is flagged as restricted from external AI."""
    return not customer.restrict_external_ai
