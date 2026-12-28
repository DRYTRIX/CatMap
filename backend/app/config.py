from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # postgresql+psycopg://user:pass@host:5432/dbname
    database_url: str = "postgresql+psycopg://catmap:catmap@localhost:5432/catmap"

    # Comma-separated list of allowed CORS origins, or "*" for any.
    cors_origins: str = "*"

    # Optional extra origin regex (e.g. a preview-host pattern). Empty = none.
    # Do not set this to a wildcard like *.onrender.com in production — list
    # real origins in CORS_ORIGINS instead.
    cors_origin_regex_pattern: str = ""

    # Public site URL used for share-page Open Graph tags (no trailing slash).
    public_site_url: str = "https://catmap.drytrix.com"

    # Maximum accepted upload size in megabytes.
    max_upload_mb: int = 10

    # Longest edge (px) of the stored full image and the thumbnail.
    image_max_edge: int = 1600
    thumbnail_max_edge: int = 320

    # Cap on how many dots a single bounding-box query may return.
    max_dots_per_query: int = 2000

    # Server-side clustering: grid cell size (degrees) = base / 2**zoom. Used by
    # the /clusters endpoint so zoomed-out views aggregate instead of dropping
    # dots past the cap.
    cluster_base_degrees: float = 360.0

    # Guard against decompression bombs: reject images above this pixel count.
    max_image_pixels: int = 50_000_000  # ~50 MP

    # Rate limits (slowapi syntax), keyed on device token then client IP.
    rate_limit_create: str = "20/hour"
    rate_limit_confirm: str = "120/hour"
    rate_limit_report: str = "40/hour"
    rate_limit_issue: str = "5/hour"
    rate_limit_add_photo: str = "30/hour"
    rate_limit_comment: str = "60/hour"
    rate_limit_mutate: str = "60/hour"
    rate_limit_export: str = "20/hour"
    max_export_rows: int = 5000

    # Location privacy: the public map shows each post this many metres (at most, and
    # at least a third of it) away from the real spot, so nobody can walk up to a cat
    # or a poster's home. The poster and moderators still see the real spot. 0 = off.
    location_blur_meters: int = 250

    # Moderation: hide a sighting once it reaches this many distinct reports.
    auto_hide_threshold: int = 3

    # A sighting is "stale" (dimmed on the map) if not confirmed within this many
    # days. Cats are transient, so old unconfirmed pins are visually de-emphasized.
    stale_after_days: int = 30
    # Owners of active missing-cat posts get a "still missing?" nudge this often.
    missing_reminder_days: int = 14

    # Token protecting the /api/admin endpoints. Empty disables admin routes.
    admin_token: str = ""

    # Total storage available to the database (MB), used to show a capacity bar
    # on the admin dashboard. 0 = unknown (capacity bar hidden).
    db_capacity_mb: int = 0

    # Cat detection (YOLOv10 COCO object detector).
    cat_detection_enabled: bool = True
    cat_detection_threshold: float = 0.20
    cat_detection_animal_threshold: float = 0.30
    cat_detection_strict: bool = True
    cat_detection_model_path: str = "models/yolov10s.onnx"
    # Photo matching for missing cats (appearance embeddings).
    cat_match_enabled: bool = True
    cat_match_model_path: str = "models/dinov2-small-q.onnx"
    # Town lookup for the public area pages (OSM Nominatim, 1 request/s).
    places_enabled: bool = True
    nominatim_url: str = "https://nominatim.openstreetmap.org"

    # Error tracking (Sentry). Empty DSN disables it entirely.
    sentry_dsn: str = ""
    sentry_traces_sample_rate: float = 0.0
    sentry_environment: str = "production"

    # Log level for the JSON request/application logger.
    log_level: str = "INFO"

    # Telegram admin notifications. Both must be set to enable outbound alerts.
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # Web Push (VAPID). Empty keys disable browser push.
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = "mailto:admin@catmap.drytrix.com"

    # FCM HTTP v1 — JSON service account for the Firebase project.
    fcm_service_account_json: str = ""

    # Comma-separated Google OAuth client IDs (web + Android + iOS).
    # Empty disables Google sign-in.
    google_client_ids: str = ""

    # Resend email API. Empty key disables outbound email (no-op sender).
    resend_api_key: str = ""
    email_from: str = "CatMap <noreply@catmap.drytrix.com>"
    email_reply_to: str = ""

    # Opaque session lifetime in days.
    session_ttl_days: int = 90

    # Auth endpoint rate limit (signup / login / forgot-password).
    rate_limit_auth: str = "20/hour"

    # Affiliate partner links shown next to "keep your cat safe" tips (after a
    # reunion, on reunited posts and on town pages). Each slot is optional: an
    # empty URL shows the tip without a link. Only https:// URLs are used.
    partner_tracker_url: str = ""
    partner_tracker_name: str = ""
    partner_catflap_url: str = ""
    partner_catflap_name: str = ""
    partner_tag_url: str = ""
    partner_tag_name: str = ""

    @property
    def google_client_id_list(self) -> list[str]:
        return [c.strip() for c in self.google_client_ids.split(",") if c.strip()]

    @property
    def cors_origin_list(self) -> list[str]:
        if self.cors_origins.strip() == "*":
            return ["*"]
        origins = []
        for o in self.cors_origins.split(","):
            o = o.strip().rstrip("/")
            if o:
                origins.append(o)
        return origins

    @property
    def cors_origin_regex(self) -> str | None:
        """Optional extra origin regex. Empty unless CORS_ORIGIN_REGEX_PATTERN is set."""
        if self.cors_origins.strip() == "*":
            return None
        pattern = (self.cors_origin_regex_pattern or "").strip()
        return pattern or None

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
