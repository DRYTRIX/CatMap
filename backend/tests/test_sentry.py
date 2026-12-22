import sentry_sdk

from app.main import init_sentry


def test_init_sentry_starts_without_collecting_personal_data():
    try:
        init_sentry("https://public@o0.ingest.sentry.io/1")
        client = sentry_sdk.get_client()
        assert client.is_active()
        collection = client.options["data_collection"]
        assert collection["user_info"] is False
        assert collection["cookies"]["mode"] == "off"
        assert collection["http_bodies"] == []
    finally:
        sentry_sdk.init(dsn=None)
