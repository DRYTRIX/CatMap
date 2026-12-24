"""Reunions: counted always, the story featured only when the owner opts in."""

from tests.conftest import create_sighting


def _found(client, token, *, outcome="returned_home", story="", public=None):
    sid = create_sighting(client, token, kind="missing", cat_name="Luna").json()["id"]
    data = {"outcome": outcome, "story": story}
    if public is not None:
        data["story_public"] = "true" if public else "false"
    res = client.post(f"/api/sightings/{sid}/found", headers={"X-Device-Token": token}, data=data)
    assert res.status_code == 200, res.text
    return res.json()


def test_story_is_featured_only_with_consent(client):
    assert _found(client, "reunion-owner-01", story="Home!", public=True)["story_public"] is True
    assert _found(client, "reunion-owner-02", story="Ours", public=False)["story_public"] is False
    # Older clients don't send the field: not featured.
    assert _found(client, "reunion-owner-03", story="Old app")["story_public"] is False
    # Sad endings are never featured, whatever is sent.
    assert _found(client, "reunion-owner-04", outcome="deceased", public=True)["story_public"] is False


def test_summary_stats_count_happy_endings(client):
    _found(client, "reunion-owner-05")
    _found(client, "reunion-owner-06", outcome="found_by_others")
    _found(client, "reunion-owner-07", outcome="deceased")
    assert client.get("/api/stats").json()["reunited"] == 2
