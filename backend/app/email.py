"""Outbound email via Resend. No-op when RESEND_API_KEY is unset."""

from __future__ import annotations

import logging
from html import escape
from urllib.parse import quote

import httpx

from .config import get_settings
from .notification_text import email_chrome

logger = logging.getLogger(__name__)

RESEND_URL = "https://api.resend.com/emails"


def send_email(
    *,
    to: str,
    subject: str,
    text: str,
    html: str | None = None,
    list_unsubscribe_url: str | None = None,
) -> bool:
    """Send an email. Returns True on success, False on skip/failure."""
    settings = get_settings()
    if not settings.resend_api_key:
        logger.debug("email skipped (RESEND_API_KEY unset): to=%s subject=%s", to, subject)
        return False
    if not to:
        return False

    payload: dict = {
        "from": settings.email_from,
        "to": [to],
        "subject": subject,
        "text": text,
    }
    if html:
        payload["html"] = html
    if settings.email_reply_to:
        payload["reply_to"] = settings.email_reply_to
    headers = {
        "Authorization": f"Bearer {settings.resend_api_key}",
        "Content-Type": "application/json",
    }
    if list_unsubscribe_url:
        payload["headers"] = {
            "List-Unsubscribe": f"<{list_unsubscribe_url}>",
            "List-Unsubscribe-Post": "List-Unsubscribe=One-Click",
        }

    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(RESEND_URL, json=payload, headers=headers)
        if resp.status_code >= 400:
            logger.warning(
                "resend failed status=%s body=%s",
                resp.status_code,
                resp.text[:300],
            )
            return False
        return True
    except Exception:
        logger.exception("resend request failed")
        return False


def _site_url() -> str:
    return get_settings().public_site_url.rstrip("/")


def unsubscribe_url(unsubscribe_token: str, category: str | None = None) -> str:
    base = f"{_site_url()}/api/auth/email/unsubscribe?token={quote(unsubscribe_token)}"
    if category:
        return f"{base}&category={quote(category)}"
    return base


def _wrap_html(body: str, unsub: str | None = None, language: str | None = None) -> str:
    footer = ""
    if unsub:
        footer = (
            f'<p style="color:#666;font-size:12px;margin-top:24px">'
            f'<a href="{escape(unsub)}">{escape(email_chrome(language, "unsubscribe"))}</a> '
            f"{escape(email_chrome(language, 'unsubscribeSuffix'))}</p>"
        )
    return (
        '<div style="font-family:system-ui,sans-serif;max-width:560px;margin:0 auto;'
        'padding:24px;color:#222">'
        f"{body}{footer}</div>"
    )


def _greeting(name: str | None, language: str | None) -> str:
    return (
        email_chrome(language, "greeting", name=name)
        if name
        else email_chrome(language, "greetingAnon")
    )


def _send_account_email(
    *,
    to: str,
    name: str | None,
    language: str | None,
    subject_key: str,
    lines: list[str],
    link: tuple[str, str] | None = None,
    footer_key: str | None = None,
) -> bool:
    """Short transactional email: greeting, a few lines, an optional link."""

    def chrome(key: str) -> str:
        return email_chrome(language, key)

    greeting = _greeting(name, language)
    paragraphs = [chrome(k) for k in lines]
    footer = chrome(footer_key) if footer_key else None

    text_parts = [greeting, ""]
    html = f"<p>{escape(greeting)}</p>"
    for paragraph in paragraphs:
        text_parts.append(paragraph)
        html += f"<p>{escape(paragraph)}</p>"
    if link:
        url, label_key = link
        text_parts.append(url)
        html += f'<p><a href="{escape(url)}">{escape(chrome(label_key))}</a></p>'
    if footer:
        text_parts += ["", footer]
        html += f"<p>{escape(footer)}</p>"
    text = "\n".join(text_parts) + "\n"
    return send_email(to=to, subject=chrome(subject_key), text=text, html=_wrap_html(html))


def send_verification_email(
    *, to: str, name: str | None, raw_token: str, language: str | None = None
) -> bool:
    return _send_account_email(
        to=to,
        name=name,
        language=language,
        subject_key="verifySubject",
        lines=["verifyIntro"],
        link=(f"{_site_url()}/?verify={quote(raw_token)}", "verifyAction"),
        footer_key="verifyIgnore",
    )


def send_password_reset_email(
    *, to: str, name: str | None, raw_token: str, language: str | None = None
) -> bool:
    return _send_account_email(
        to=to,
        name=name,
        language=language,
        subject_key="resetSubject",
        lines=["resetIntro"],
        link=(f"{_site_url()}/?reset={quote(raw_token)}", "resetAction"),
        footer_key="resetIgnore",
    )


def send_password_changed_email(*, to: str, name: str | None, language: str | None = None) -> bool:
    return _send_account_email(
        to=to,
        name=name,
        language=language,
        subject_key="changedSubject",
        lines=["changedBody"],
    )


def send_notification_email(
    *,
    to: str,
    name: str | None,
    title: str,
    body: str,
    url: str | None,
    unsubscribe_token: str,
    category: str,
    language: str | None = None,
) -> bool:
    site = _site_url()
    link = f"{site}{url}" if url and url.startswith("/") else (url or site)
    unsub = unsubscribe_url(unsubscribe_token, category)

    def chrome(key: str, **params: str) -> str:
        return email_chrome(language, key, **params)

    greeting = _greeting(name, language)
    text = (
        f"{greeting}\n\n"
        f"{title}\n"
        f"{body}\n\n"
        f"{chrome('openLabel')}: {link}\n\n"
        f"{chrome('unsubscribe')}: {unsub}\n"
    )
    html = _wrap_html(
        f"<p>{escape(greeting)}</p>"
        f"<p><strong>{escape(title)}</strong></p>"
        f"<p>{escape(body).replace(chr(10), '<br>')}</p>"
        f'<p><a href="{escape(link)}">{escape(chrome("open"))}</a></p>',
        unsub=unsub,
        language=language,
    )
    return send_email(
        to=to,
        subject=title,
        text=text,
        html=html,
        list_unsubscribe_url=unsub,
    )
