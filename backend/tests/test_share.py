"""Share page HTML with Open Graph tags."""

from tests.conftest import create_sighting


def test_share_page_active_sighting(client):
    res = create_sighting(client, "device-aaaa", description="fluffy tabby on the porch")
    sighting_id = res.json()["id"]

    page = client.get(f"/s/{sighting_id}")
    assert page.status_code == 200
    assert "text/html" in page.headers["content-type"]
    body = page.text
    assert 'property="og:image"' in body
    assert f"/api/sightings/{sighting_id}/thumbnail" in body
    assert "fluffy tabby on the porch" in body
    assert 'content="0;url=/?s=' in body


def test_share_page_missing(client):
    assert client.get("/s/not-a-uuid").status_code == 404


def test_share_page_missing_is_html_that_opens_the_app(client):
    """An old shared link to a removed cat must not show people raw JSON."""
    missing = "00000000-0000-4000-8000-000000000000"
    res = client.get(f"/s/{missing}")
    assert res.status_code == 404
    assert res.headers["content-type"].startswith("text/html")
    assert 'name="robots" content="noindex"' in res.text
    assert f'url=/?s={missing}"' in res.text
    assert "og:image" not in res.text

    bad = client.get("/s/not-a-uuid")
    assert bad.headers["content-type"].startswith("text/html")
    assert 'url=/"' in bad.text


def test_share_page_hidden(client):
    res = create_sighting(client, "device-aaaa")
    sighting_id = res.json()["id"]

    for i in range(3):
        client.post(
            f"/api/sightings/{sighting_id}/report",
            headers={"X-Device-Token": f"reporter-{i}"},
            data={"reason": "spam"},
        )

    assert client.get(f"/s/{sighting_id}").status_code == 404


def test_cat_share_page(client):
    token = "device-cat-share"
    s1 = create_sighting(client, token, description="first").json()
    s2 = create_sighting(client, token, description="second").json()
    cat = client.post(
        "/api/cats",
        headers={"X-Device-Token": token},
        data={"sighting_ids": f"{s1['id']},{s2['id']}", "name": "Ginger <b>"},
    ).json()

    page = client.get(f"/c/{cat['id']}")
    assert page.status_code == 200
    body = page.text
    assert "Ginger &lt;b&gt; on CatMap" in body  # escaped
    assert "spotted 2 times" in body
    # Newest sighting's photo is the preview image.
    assert f"/api/sightings/{s2['id']}/thumbnail" in body
    assert f'content="0;url=/?c={cat["id"]}"' in body


def test_cat_share_page_unknown_cat_opens_the_app(client):
    missing = "00000000-0000-4000-8000-000000000001"
    res = client.get(f"/c/{missing}")
    assert res.status_code == 404
    assert res.headers["content-type"].startswith("text/html")
    assert "This cat is no longer on CatMap" in res.text
    assert "sighting" not in res.text.lower()
    assert f"/?c={missing}" in res.text
    assert client.get("/c/nope").status_code == 404
