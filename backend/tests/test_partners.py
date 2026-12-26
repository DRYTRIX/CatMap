"""Affiliate partner links: GET /partners and the town pages."""

import pytest

from app.config import get_settings
from app.partners import partner_links
from tests.test_areas import _place, _post


@pytest.fixture
def partners(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "partner_tracker_url", "https://partner.example/tracker?ref=catmap")
    monkeypatch.setattr(s, "partner_tracker_name", "Tracky")
    monkeypatch.setattr(s, "partner_catflap_url", "http://insecure.example/flap")  # not https: ignored
    monkeypatch.setattr(s, "partner_tag_url", "https://partner.example/tags")
    monkeypatch.setattr(s, "partner_tag_name", "")


def test_no_partners_still_lists_the_tips(client):
    res = client.get("/api/partners")
    assert res.status_code == 200
    assert res.headers["cache-control"].startswith("public")
    assert res.json() == {"tips": [{"key": k} for k in ("tracker", "chip", "catflap", "tag")]}


def test_partner_links_only_valid_https(partners, client):
    assert set(partner_links()) == {"tracker", "tag"}
    tips = {t["key"]: t for t in client.get("/api/partners").json()["tips"]}
    assert tips["tracker"] == {
        "key": "tracker",
        "url": "https://partner.example/tracker?ref=catmap",
        "name": "Tracky",
    }
    assert tips["tag"]["name"] == ""  # the app uses its own wording
    assert "url" not in tips["catflap"] and "url" not in tips["chip"]


def test_town_page_shows_tips_links_and_disclosure(partners, client):
    sid = _post(client, "partner-spot-1")
    _place([sid])
    page = client.get("/lost-cats/mechelen-be").text
    assert "<h2>Keep your cat safe</h2>" in page
    assert 'href="https://partner.example/tracker?ref=catmap" rel="sponsored noopener"' in page
    assert "See Tracky" in page and "See ID tags" in page
    assert "insecure.example" not in page
    assert "Affiliate links: CatMap may earn a small commission" in page
    assert 'data-umami-event="partner_click" data-umami-event-partner="tracker"' in page
    assert "https://buymeacoffee.com/drytrix" in page  # support line in the footer


def test_town_page_without_partners_has_no_disclosure(client):
    sid = _post(client, "partner-spot-2")
    _place([sid], name="Lier")
    page = client.get("/lost-cats/lier-be?lang=nl").text
    assert "<h2>Hou je kat veilig</h2>" in page
    assert "rel=\"sponsored" not in page and "Affiliatelinks" not in page
    assert "Trakteer ons op een koffie" in page
