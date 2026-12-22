"""Transactional email over HTTPS. Many hosts block SMTP ports, so this uses Resend's API."""

import logging

import httpx

from config import get_settings

log = logging.getLogger("eduagent.mail")


def enabled() -> bool:
    return bool(get_settings().resend_api_key)


def send(to: str, subject: str, text: str) -> None:
    settings = get_settings()
    try:
        response = httpx.post(
            "https://api.resend.com/emails",
            headers={"Authorization": f"Bearer {settings.resend_api_key}"},
            json={"from": settings.email_from, "to": [to], "subject": subject, "text": text},
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        log.error("email could not be sent: %s", exc)
