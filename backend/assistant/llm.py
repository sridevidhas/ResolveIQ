"""Optional Claude client.  *** DISABLED and UNVERIFIED ***

This module is only used when AI_ENABLED=True and the endpoint, token and
model are set in the backend .env. The request format below (Anthropic
Messages API, Bearer token) is the standard one but has NOT been verified
against the ThoughtLine endpoint - that test has not been run because
application-level use has not been confirmed as permitted. Until it is
verified, leave AI_ENABLED=False; the Copilot then answers from the database.

The token is read from settings only. It is never logged, returned in an
error message, or sent to the browser.
"""
import requests
from django.conf import settings


class LLMUnavailable(Exception):
    """Raised for any reason the AI could not answer. The message is safe to
    show to users (it never contains URLs, tokens or provider details)."""


def is_configured():
    return bool(settings.AI_ENABLED and settings.AI_BASE_URL
                and settings.AI_AUTH_TOKEN and settings.AI_MODEL)


def complete(system_prompt, user_text, max_tokens=600):
    if not is_configured():
        raise LLMUnavailable("External AI is disabled.")
    try:
        response = requests.post(
            settings.AI_BASE_URL.rstrip("/") + "/v1/messages",
            headers={"Authorization": f"Bearer {settings.AI_AUTH_TOKEN}",
                     "anthropic-version": "2023-06-01",
                     "content-type": "application/json"},
            json={"model": settings.AI_MODEL, "max_tokens": max_tokens,
                  "system": system_prompt,
                  "messages": [{"role": "user", "content": user_text}]},
            timeout=settings.AI_TIMEOUT_SECONDS,
        )
    except requests.Timeout:
        raise LLMUnavailable("The AI service timed out.")
    except requests.RequestException:
        raise LLMUnavailable("The AI service could not be reached.")

    if response.status_code == 429:
        raise LLMUnavailable("The AI service is rate-limited right now.")
    if response.status_code != 200:
        raise LLMUnavailable(f"The AI service returned an error ({response.status_code}).")
    try:
        return response.json()["content"][0]["text"].strip()
    except (ValueError, KeyError, IndexError, TypeError):
        raise LLMUnavailable("The AI service returned an unexpected response.")
