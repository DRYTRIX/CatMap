"""Area pages (/lost-cats), the sitemap and the town lookup."""

from xml.etree import ElementTree

import httpx

from app import places
from app.database import SessionLocal
from app.models import Sighting
from tests.conftest import create_sighting


def _place(ids, name="Mechelen", country="be"):
    db = SessionLocal()
    try:
        for sid in ids:
            s = db.get(Sighting, sid)
            s.place_name, s.place_country = name, country
            s.place_slug = places.slugify(name, country)
        db.commit()
    finally:
        db.close()


def _post(client, token, **kw):
    return create_sighting(client, token, lat=51.03, lng=4.48, **kw).json()["id"]


def test_slugify():
    assert places.slugify("Sint-Katelijne-Waver", "be") == "sint-katelijne-waver-be"
    assert places.slugify("Liège", "BE") == "liege-be"
    assert places.slugify("Ürümqi", "") == "urumqi"


def test_lookup_reads_the_town_and_handles_failures(monkeypatch):
    monkeypatch.setattr(places, "MIN_INTERVAL_S", 0)

    def handler(request):
        assert request.url.params["zoom"] == "10"
        assert "CatMap" in request.headers["user-agent"]
        return httpx.Response(200, json={"address": {"town": "Lier", "country_code": "be"}})

    client = httpx.Client(transport=httpx.MockTransport(handler), headers={"User-Agent": places.USER_AGENT})
    assert places.lookup(51.13, 4.57, client=client) == ("Lier", "be")

    broken = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    assert places.lookup(51.13, 4.57, client=broken) is None
    empty = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json={})))
    assert places.lookup(0, 0, client=empty) is None


def test_area_page_lists_missing_spotted_and_reunited(client):
    missing = _post(client, "area-owner-01", kind="missing", cat_name="Luna", contact="luna@example.com")
    spotted = _post(client, "area-spot-001", description="Ginger cat on a wall")
    found = _post(client, "area-owner-02", kind="missing", cat_name="Milo")
    client.post(
        f"/api/sightings/{found}/found",
        headers={"X-Device-Token": "area-owner-02"},
        data={"outcome": "returned_home", "story": "A neighbour called us!", "story_public": "true"},
    )
    _place([missing, spotted, found])

    res = client.get("/lost-cats/mechelen-be")
    assert res.status_code == 200
    page = res.text
    assert "<h1>Lost and found cats in Mechelen</h1>" in page
    assert "Luna" in page and f'href="/s/{missing}"' in page
    assert "Ginger cat on a wall" in page
    assert "“A neighbour called us!”" in page
    assert "luna@example.com" not in page  # never the contact
    assert '<meta name="robots"' not in page  # 3 posts: indexable
    assert "/?at=51.03" in page and "add=missing" in page
    assert res.headers["cache-control"].startswith("public")
    assert '<script src="/umami.js"></script>' in page  # visit counting (same origin)


def test_area_page_lists_found_cats_separately(client):
    found = _post(client, "area-finder-1", kind="found", cat_name="Tiger", contact="f@example.com")
    _place([found])
    page = client.get("/lost-cats/mechelen-be").text
    assert "Found in Mechelen, looking for their owner" in page
    assert "Tiger" in page and f'href="/s/{found}"' in page
    assert "Recently spotted" not in page  # a found cat isn't a sighting
    assert "add=found" in page and "f@example.com" not in page


def test_area_page_language_and_unknown_areas(client):
    sid = _post(client, "area-spot-002")
    _place([sid], name="Gent")
    nl = client.get("/lost-cats/gent-be", headers={"Accept-Language": "nl-BE,nl;q=0.9"}).text
    assert "Vermiste en gevonden katten in Gent" in nl and '<html lang="nl">' in nl
    fr = client.get("/lost-cats/gent-be?lang=fr").text
    assert "Chats perdus et trouvés à Gent" in fr
    assert 'name="robots" content="noindex, follow"' in fr  # only one post
    assert client.get("/lost-cats/nowhere-xx").status_code == 404


def test_index_and_sitemap(client):
    ids = [_post(client, f"area-many-{i:03d}") for i in range(3)]
    _place(ids, name="Lier")
    one = _post(client, "area-one-0001")
    _place([one], name="Duffel")

    index = client.get("/lost-cats").text
    assert 'href="/lost-cats/lier-be"' in index and "Belgium" in index

    xml = client.get("/sitemap.xml")
    assert xml.headers["content-type"].startswith("application/xml")
    assert "/lost-cats/lier-be</loc>" in xml.text
    assert "3 cats" in index and "1 cat<" in index
    assert "duffel-be" not in xml.text  # too few posts to list
    # every language version is listed, with hreflang alternates
    assert "/lost-cats/lier-be?lang=nl</loc>" in xml.text
    assert "/lost-cats?lang=fr</loc>" in xml.text
    de_links = xml.text.count('hreflang="de" href="')
    assert de_links >= 8 and de_links % 4 == 0  # each translated page: 4 entries, 4 alternates
    assert "/about?lang=" not in xml.text  # only the area pages are translated server-side
    ElementTree.fromstring(xml.text)  # well-formed


def test_moving_a_post_clears_its_town(client):
    sid = _post(client, "area-move-001")
    _place([sid], name="Boom")
    client.patch(
        f"/api/sightings/{sid}", headers={"X-Device-Token": "area-move-001"},
        data={"lat": "50.85", "lng": "4.35"},
    )
    db = SessionLocal()
    try:
        assert db.get(Sighting, sid).place_slug is None
    finally:
        db.close()
