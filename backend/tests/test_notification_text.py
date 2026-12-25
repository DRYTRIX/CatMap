"""Push and email arrive in the recipient's language."""

import json
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch

import pytest

import app.database as db
from app.email import send_notification_email
from app.models import PushSubscription, User
from app.notification_text import NOTIFICATION_TYPES, normalize_language, render_notification
from tests.conftest import create_sighting

FRONTEND_LOCALES = Path(__file__).resolve().parents[2] / "frontend" / "src" / "locales"


def _h(token, lang=None):
    headers = {"X-Device-Token": token}
    if lang:
        headers["X-CatMap-Language"] = lang
    return headers


@pytest.mark.skipif(not FRONTEND_LOCALES.exists(), reason="frontend not checked out")
def test_server_copy_matches_the_app_translations():
    """Push/email must say what the inbox says: same strings as the app."""
    for lang, types in NOTIFICATION_TYPES.items():
        app_types = json.loads((FRONTEND_LOCALES / f"{lang}.json").read_text("utf-8"))
        assert types == app_types["notifications"]["types"], lang


def test_render_and_language_normalisation():
    assert normalize_language("nl-BE") == "nl" and normalize_language("es") is None
    assert render_notification("missing_match", {"cat_name": "Luna", "distance_km": 1.2}, "de") == (
        "Katze gesehen, wo Luna verschwunden ist",
        "1,2 km von deiner Meldung. Könnte es Luna sein?",
    )
    assert render_notification("photo_added", {"photo_count": 1}, "en")[1] == (
        "1 new photo was added to your sighting."
    )
    assert render_notification("sighting_nearby", {"description": "Ginger"}, "fr")[1] == "Ginger"
    assert render_notification("weekly_digest", {}, "nl") is None  # unknown: keep stored text
    assert render_notification("sighting_confirmed", {}, None) is None


def _subscribe(client, token, lang):
    res = client.post(
        "/api/push/subscribe",
        headers=_h(token, lang),
        data={"platform": "webpush", "subscription": json.dumps({"endpoint": f"https://push/{token}"})},
    )
    assert res.status_code == 200, res.text


def test_push_uses_each_devices_language(client):
    _subscribe(client, "poster-nl-0001", "nl")
    sighting = create_sighting(client, "poster-nl-0001").json()["id"]

    with patch("app.user_notifications.submit_push") as push:
        client.post(f"/api/sightings/{sighting}/confirm", headers=_h("helper-0001"))
    kwargs = push.call_args.kwargs
    assert kwargs["title"] == "Iemand heeft je melding bevestigd"

    # Switching the app to French updates the device's push language.
    res = client.post(
        "/api/preferences/language", headers=_h("poster-nl-0001"), data={"language": "fr"}
    )
    assert res.status_code == 200
    with patch("app.user_notifications.submit_push") as push:
        client.post(f"/api/sightings/{sighting}/confirm", headers=_h("helper-0002"))
    assert push.call_args.kwargs["title"] == "Quelqu'un a confirmé votre signalement"

    assert client.post(
        "/api/preferences/language", headers=_h("poster-nl-0001"), data={"language": "xx"}
    ).status_code == 400


def test_subscriptions_without_a_language_stay_english(client):
    _subscribe(client, "poster-en-0001", None)
    session = db.SessionLocal()
    assert session.query(PushSubscription).filter_by(device_token="poster-en-0001").one().language is None
    session.close()
    sighting = create_sighting(client, "poster-en-0001").json()["id"]
    with patch("app.user_notifications.submit_push") as push:
        client.post(f"/api/sightings/{sighting}/confirm", headers=_h("helper-0003"))
    assert push.call_args.kwargs["title"] == "Someone confirmed your sighting"


def test_email_uses_the_account_language(client):
    token = "poster-de-0001"
    res = client.post(
        "/api/auth/signup",
        headers=_h(token, "de-DE"),
        data={"email": "de@example.com", "password": "password123", "name": "Ada"},
    )
    assert res.status_code == 201
    session = db.SessionLocal()
    user = session.query(User).filter_by(email="de@example.com").one()
    assert user.language == "de"
    user.email_verified_at = datetime.now(UTC)
    session.commit()
    session.close()

    sighting = create_sighting(client, token).json()["id"]
    with patch("app.user_notifications.send_notification_email", return_value=True) as mail:
        client.post(f"/api/sightings/{sighting}/confirm", headers=_h("helper-0004"))
    kwargs = mail.call_args.kwargs
    assert kwargs["title"] == "Jemand hat deine Sichtung bestätigt"
    assert kwargs["language"] == "de"


def test_email_chrome_is_translated():
    with patch("app.email.send_email", return_value=True) as send:
        send_notification_email(
            to="x@example.com",
            name="Ada",
            title="T",
            body="B",
            url="/?s=1",
            unsubscribe_token="tok",
            category="activity",
            language="nl",
        )
    kwargs = send.call_args.kwargs
    assert kwargs["text"].startswith("Hoi Ada,")
    assert "Openen in CatMap" in kwargs["html"] and "Afmelden" in kwargs["html"]


def test_account_emails_are_translated():
    from app.email import (
        send_password_changed_email,
        send_password_reset_email,
        send_verification_email,
    )

    with patch("app.email.send_email", return_value=True) as send:
        send_verification_email(to="x@example.com", name="Ada", raw_token="abc", language="fr")
        fr = send.call_args.kwargs
        send_password_reset_email(to="x@example.com", name=None, raw_token="r1", language="nl")
        nl = send.call_args.kwargs
        send_password_changed_email(to="x@example.com", name="Ada")
        en = send.call_args.kwargs

    assert fr["subject"] == "Confirmez votre adresse e-mail CatMap"
    assert "/?verify=abc" in fr["text"] and "Confirmer l&#x27;adresse e-mail" in fr["html"]
    assert nl["subject"] == "Stel je CatMap-wachtwoord opnieuw in"
    assert nl["text"].startswith("Hoi,") and "/?reset=r1" in nl["html"]
    assert en["subject"] == "Your CatMap password was changed"
    assert en["text"].startswith("Hi Ada,")


def test_signup_and_reset_emails_follow_the_app_language(client):
    with patch("app.auth_service.send_verification_email", return_value=True) as verify:
        res = client.post(
            "/api/auth/signup",
            headers=_h("signup-nl-0001", "nl"),
            data={"email": "nl@example.com", "password": "password123"},
        )
    assert res.status_code == 201
    assert verify.call_args.kwargs["language"] == "nl"

    # The account's language wins over whatever the reset page is shown in.
    with patch("app.auth_service.send_password_reset_email", return_value=True) as reset:
        client.post(
            "/api/auth/password/forgot",
            headers=_h("other-device-01", "fr"),
            data={"email": "nl@example.com"},
        )
    assert reset.call_args.kwargs["language"] == "nl"


def test_weekly_digest_in_the_account_language(client):
    from app.user_notifications import send_weekly_digest

    res = client.post(
        "/api/auth/signup",
        headers=_h("digest-fr-0001", "fr"),
        data={"email": "fr@example.com", "password": "password123"},
    )
    assert res.status_code == 201
    session = db.SessionLocal()
    user = session.query(User).filter_by(email="fr@example.com").one()
    user.email_verified_at = datetime.now(UTC)
    user.email_digest = True
    session.commit()
    session.close()
    client.post(
        "/api/watches/areas",
        headers=_h("digest-fr-0001"),
        data={"lat": 40.0, "lng": -3.0, "radius_km": 5, "label": "Maison"},
    )
    create_sighting(client, "poster-fr-0002", lat=40.01, lng=-3.0, description="")
    create_sighting(client, "poster-fr-0003", lat=40.0, lng=-3.01, kind="missing")

    with patch("app.user_notifications.send_notification_email", return_value=True) as mail:
        assert send_weekly_digest() == 1
    kwargs = mail.call_args.kwargs
    assert kwargs["title"] == "Votre résumé CatMap de la semaine"
    assert kwargs["language"] == "fr"
    assert "Maison: 2 nouveaux (1 disparu)" in kwargs["body"]
    assert "Signalement de chat" in kwargs["body"]


def test_search_help_wording():
    from app.notification_text import render_notification

    assert render_notification("search_help", {"cat_name": "Luna", "search_kind": "poster"}, "nl") == (
        "Iemand helpt zoeken naar Luna",
        "Ze hebben een affiche opgehangen.",
    )
    assert render_notification("search_help", {"search_kind": "weird"}, "en") == (
        "Someone is helping search for your cat",
        "Open CatMap to see the search map.",
    )
