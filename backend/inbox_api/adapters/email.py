"""Transactional email through Resend's HTTP API."""

import logging
from dataclasses import dataclass

import httpx

from inbox_api.settings import get_settings

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    text: str
    reply_to: str | None = None


class EmailRejected(Exception):
    """Resend said no for a reason that retrying will not fix (bad address, unverified domain)."""


class EmailUnavailable(Exception):
    """Resend could not be reached or failed on its side: worth retrying later."""


def send_email(email: Email, *, idempotency_key: str) -> None:
    """Sends one email. The idempotency key makes a retried job send it only once."""
    settings = get_settings()
    if not settings.resend_api_key:
        log.info("email not sent (no RESEND_API_KEY): %s to %s", email.subject, email.to)
        return

    body: dict[str, object] = {
        "from": settings.email_from,
        "to": [email.to],
        "subject": email.subject,
        "text": email.text,
    }
    if email.reply_to:
        body["reply_to"] = email.reply_to
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            json=body,
            headers={
                "Authorization": f"Bearer {settings.resend_api_key}",
                "Idempotency-Key": idempotency_key[:256],
            },
            timeout=10,
        )
    except httpx.HTTPError as exc:
        raise EmailUnavailable(type(exc).__name__) from exc

    if response.status_code in (429,) or response.status_code >= 500:
        raise EmailUnavailable(f"Resend answered {response.status_code}")
    if response.status_code >= 400:
        # The body explains the problem (e.g. unverified domain) and holds no secrets.
        raise EmailRejected(f"Resend answered {response.status_code}: {response.text[:300]}")
