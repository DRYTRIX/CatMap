// Overwritten at container start on Render/Docker (see frontend/Dockerfile).
// Dev stub: set VITE_GA_MEASUREMENT_ID / VITE_SENTRY_DSN in .env for local testing.
// Umami stays off here (no umamiWebsiteId), so local visits are never counted.
window.__CATMAP_ENV__ = window.__CATMAP_ENV__ || {};
