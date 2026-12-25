"""Notification text in the recipient's language, for push and email.

The in-app inbox renders notifications on the client (frontend
src/lib/notificationText.js); push and email are rendered here with the same
wording. ``NOTIFICATION_TYPES`` mirrors ``notifications.types`` in the
frontend locale files (tests/test_notification_text.py keeps them in sync),
lives in notification_text.json, and
uses the same i18next-style ``{{placeholders}}``.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

SUPPORTED_LANGUAGES = ("en", "nl", "de", "fr")
_DECIMAL_COMMA = {"nl", "de", "fr"}

_DATA = json.loads((Path(__file__).with_name("notification_text.json")).read_text("utf-8"))
NOTIFICATION_TYPES: dict[str, dict[str, dict[str, str]]] = _DATA["types"]
EMAIL_CHROME: dict[str, dict[str, str]] = _DATA["email"]

_PLACEHOLDER = re.compile(r"\{\{\s*(\w+)\s*(?:,\s*number[^}]*)?\}\}")


def normalize_language(value: str | None) -> str | None:
    """'nl-BE' -> 'nl'; None for anything we don't translate."""
    if not value:
        return None
    code = value.strip().lower().replace("_", "-").split("-")[0]
    return code if code in SUPPORTED_LANGUAGES else None


LANGUAGE_HEADER = "x-catmap-language"


def request_language(headers: Any) -> str | None:
    """Supported app language sent by the client (``X-CatMap-Language``)."""
    return normalize_language(headers.get(LANGUAGE_HEADER))


def _format_number(value: Any, lang: str) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return str(value)
    text = f"{number:.1f}".rstrip("0").rstrip(".")
    return text.replace(".", ",") if lang in _DECIMAL_COMMA else text


def _interpolate(template: str, lang: str, params: dict[str, Any]) -> str:
    def sub(match: re.Match[str]) -> str:
        key = match.group(1)
        value = params.get(key, "")
        if ", number" in match.group(0) or ",number" in match.group(0):
            return _format_number(value, lang)
        return str(value)

    return _PLACEHOLDER.sub(sub, template)


def _plural_key(lang: str, count: int) -> str:
    one = count in (0, 1) if lang == "fr" else count == 1
    return "one" if one else "other"


def email_chrome(lang: str | None, key: str, **params: Any) -> str:
    """Fixed email wording; ``count=`` picks the ``key_one`` / ``key_other`` form."""
    language = normalize_language(lang) or "en"
    strings = EMAIL_CHROME[language]
    if "count" in params:
        key = f"{key}_{_plural_key(language, int(params['count']))}"
    return _interpolate(strings.get(key) or EMAIL_CHROME["en"][key], language, params)


def _clean(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def render_notification(
    ntype: str, payload: dict[str, Any] | None, lang: str | None
) -> tuple[str, str] | None:
    """(title, body) for ``ntype`` in ``lang``, or None to keep the stored text.

    Mirrors notificationText.js so push, email and the inbox say the same.
    """
    language = normalize_language(lang)
    texts = NOTIFICATION_TYPES.get(language or "", {}).get(ntype)
    if language is None or texts is None:
        return None
    p = payload or {}
    name = _clean(p.get("cat_name"))

    def t(key: str, **params: Any) -> str:
        return _interpolate(texts[key], language, params)

    if ntype == "comment_posted":
        return t("titleMissing" if p.get("kind") == "missing" else "title"), t("body")
    if ntype == "photo_added":
        count = int(p.get("photo_count") or 1)
        return t("title"), t(f"body_{_plural_key(language, count)}", count=count)
    if ntype == "private_tip":
        return t("title"), _clean(p.get("message"))[:120] or t("body")
    if ntype == "cat_sighting":
        return (t("titleNamed", name=name) if name else t("title")), t("body")
    if ntype == "search_help":
        kind = _clean(p.get("search_kind"))
        body = texts.get(f"body_{kind}") and t(f"body_{kind}")
        return (t("titleNamed", name=name) if name else t("title")), body or t("body")
    if ntype == "missing_reminder":
        return t("title"), (t("bodyNamed", name=name) if name else t("body"))
    if ntype == "cat_merge_suggested":
        return t("title"), t(
            "body",
            name=name or texts["yourCat"],
            other=_clean(p.get("other_name")) or texts["anotherProfile"],
        )
    if ntype == "missing_match" and p.get("found"):
        distance = p.get("distance_km") or 0
        # Someone has the cat safe: its own wording, look-alike or not.
        v = "Lookalike" if p.get("looks_alike") else ""
        title = t(f"titleFound{v}Named", name=name) if name else t(f"titleFound{v}")
        body = t("bodyFoundNamed", name=name, distance=distance) if name else t(
            "bodyFound", distance=distance
        )
        return title, body
    if ntype == "missing_match":
        distance = p.get("distance_km") or 0
        # A photo match gets "looks like" wording (older payloads: plain).
        v = "Lookalike" if p.get("looks_alike") else ""
        if name:
            return t(f"title{v}Named" if v else "titleNamed", name=name), t(
                f"body{v}Named" if v else "bodyNamed", name=name, distance=distance
            )
        return t(f"title{v}" if v else "title"), t(f"body{v}" if v else "body", distance=distance)
    if ntype in ("missing_nearby", "sighting_nearby", "found_nearby"):
        description = _clean(p.get("description")) if "description" in p else _clean(p.get("body"))
        return t("title"), description or t("body")
    return t("title"), t("body")
