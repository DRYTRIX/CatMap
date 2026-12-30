# Changelog

All notable changes to this project are documented in this file. The format
is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [2.4.3] - 2026-12-30

### Fixed
- Android push notifications show the white CatMap pin in the status bar (lamp-yellow tint) instead of a white square, which is how Android draws an icon with no transparency. The launcher icon has a monochrome layer for Android 13+ themed icons, and the dark-mode splash logo is the same size as the light one. `npm run cap:assets` keeps both (`scripts/finish-app-icons.mjs`).
- Android release builds run R8 (shrinking, optimisation, obfuscation) and resource shrinking, which fixes Play Console's "DEX code optimisation: obfuscation 1%" warning: about 80% of classes and members are now obfuscated, and the APK is 20 MB instead of 33 MB. Stack traces keep line numbers. The AAB carries its R8 mapping for Play Console, and each GitHub release also gets `catmap-vX.Y.Z-mapping.txt`.

## [2.4.2] - 2026-12-30

### Fixed
- Android app matches the website's look: the status bar and navigation bar icons follow the app's light/dark theme (they were white on the cream header, so the clock and battery were invisible), using Capacitor's SystemBars with correct safe-area insets on every Android WebView. The Android 12+ splash screen, window background and launcher icon background are navy instead of the system default and white. The old StatusBar plugin is removed.
- The search box showed "search.placeholder" instead of "Search places or cats…" (and had no screen-reader label) in every language since the "Search together" texts replaced those keys. A new test fails when the code uses a translation key that doesn't exist.
- Dark mode: the "Couldn't refresh the map" banner, info toasts, the empty-map hint and the open map menu button had light text on a light background. They now use an inverse navy/cream pair that flips with the theme. Leftover old-palette colours on toasts and the "pending" badge are gone.

## [2.4.1] - 2026-12-30

Everything since 1.0.0. The 2.0.x–2.4.0 releases were tagged without their
own sections here; their GitHub release notes list the pull requests.
From now on each release gets its own section, and the release workflow checks
that the tag matches the version in the code.

### Changed
- Releases: one version for the whole app (`frontend/package.json` and `backend/app/__init__.py`, now 2.4.1). The API reports it in `/healthz` and in its OpenAPI docs, and a release tag that doesn't match the code is refused.
- New look ("Porch Light"): a new logo (a map pin with cat ears) used as the favicon, the app icons for the web, Android and iOS, the header, the posters and the map markers. Night navy, lamp yellow and cream replace the amber gradients and slate greys, in light and dark mode; Bricolage Grotesque headings and Inter text, self-hosted (no Google Fonts requests); fully rounded buttons with dark text on yellow for contrast. Map pins are the logo shape: blue sightings, red missing (with "!"), green found (with "✓"), so they differ by more than colour. Cat emoji in titles are gone, so the app looks the same on every phone. Town pages, About and Privacy follow the new palette. The admin console follows it too: logo with an "Admin" tag on the sign-in card and header, palette tints and darker gold icons.
- Location privacy: the map, lists, cat profiles, town pages, exports, area alerts and tip locations show every post up to 250 m (at least about 80 m) from where it was really posted, in a random direction chosen once per post, so nobody can walk up to a cat or a poster's home. The poster and moderators still see the exact spot, and missing-cat matching still uses it. Map queries and the search-map distance check use the public spot, so the real one can't be narrowed down with small boxes. `LOCATION_BLUR_METERS` (default 250, 0 = off); migration 0030 adds `public_lat`/`public_lng` and fills them for existing posts and comments. The location picker and the privacy page say so.
- The sitemap lists every language version of the *Lost and found cats* pages (`?lang=nl`, `fr`, `de`) with hreflang alternates, so search engines find the Dutch, French and German town pages, not only the English ones.
- Home page title and description name what people search for: a free cat map, for sightings and lost cats.
- Home page: the crawlable intro now links to *Lost and found cats by town* (`/lost-cats`), with a line for people looking for a missing cat, so search engines find the town pages from the home page and not only through the sitemap. The DryTrix links name Seam(De)Stress correctly and include PatternSoft.
- Smaller first load on the website (about 1,055 KB to 769 KB of JavaScript): the Capacitor geolocation plugin is loaded only inside the native app, and only the visitor's language is downloaded (English stays bundled as the fallback). The first paint is already in the right language.
- Privacy policy documents contact fields, comments, watches, push/FCM, and Sentry.
- de / fr / nl locales catch up with English (watches, private tips, onboarding).
- Mobile apps move to Capacitor 9: Android now needs 8.0+ (minSdk 26) and targets SDK 37 (AGP 9.4, Gradle 9); iOS boots from a SwiftUI app entry point.
- Dependency refresh: FastAPI 0.165, SQLAlchemy 2.1.9, Pillow 13, sentry-sdk 3, firebase 13, i18next 27, vite-plugin-pwa 2, and more. CI now tests the backend on Python 3.14, matching the Docker image.

### Added
- Android testers wanted: a "Help us launch CatMap on Android" screen at `/testers` (all four languages) that walks people through the Play closed test (join the tester Google Group, accept the invitation, install from Google Play, keep it 14 days), with a share button. Android phone browsers get a "become a tester" banner (hidden for 30 days with "Not now") instead of the web-app install prompt, and the footer links to it. Set `TESTER_GROUP_URL` on the frontend service to the tester group; without it the group step and the banner are off. Umami events `tester_page_view`, `tester_step`, `tester_banner_*`.
- Supporting CatMap, without ads: a "Welcome home!" screen right after an owner marks their cat as home (or a finder returns a found cat), with "Share the good news", a coffee prompt and "Keep them safe from now on" tips. The tips (GPS tracker, chip registration, microchip cat flap, ID tag) also appear on the owner's reunited post and on town pages, and can carry affiliate partner links (`PARTNER_TRACKER_URL`, `PARTNER_CATFLAP_URL`, `PARTNER_TAG_URL` and optional names on the backend; `GET /partners`), marked `rel="sponsored"` with a disclosure. Coffee prompts under "Your impact", on the Reunited tab (both with "Not now", hidden for 60 days), in the footer and on town pages. Donation prompts are web only: hidden in the Android/iOS apps, including the header button. Umami events `support_coffee` and `partner_click` with a placement. About page: "How CatMap is funded"; privacy page lists partner shops and Buy Me a Coffee. The footer now says visits are counted without cookies.
- Umami visit counting (self-hosted, cookieless, so no consent banner; respects Do Not Track) on the app, the About and Privacy pages and the town pages, next to the optional GA4. App events (`add_sighting_complete`, `donate_click`, `search_mark_add`, ...) go to Umami too, so Marketing-HUB can show CatMap's funnel. Set `UMAMI_WEBSITE_ID` on the frontend service; the script URL, CSP origin and domain default to the DryTrix Umami (`UMAMI_SCRIPT_URL`, `UMAMI_ORIGIN`, `UMAMI_DOMAINS`). Privacy page updated.
- "What to do now" checklist for owners on their own missing-cat post: nine steps that find most lost cats (search the house, ask neighbours to check sheds, check the chip registration, call vets and shelters, posters, share, search at dusk, familiar smells, keep checking sightings), grouped *Right away / Today / Keep going*, with progress. "Make a poster" and "Share" open directly. Kept on the device.
- "Search together" on missing-cat posts: a shared search map where anyone marks a spot they searched, put up a poster or asked the neighbours (with an optional note), around a dashed 500 m circle from the last-seen spot, so helpers spread out instead of all checking the same streets. Counts ("3 people helping · 2 posters"), the latest marks, and remove for your own marks (the owner can tidy any). The owner gets a `search_help` notification (at most one per post every 3 hours). Marks count toward "Your impact" (new stat and *Search party* badge) and toward reunions helped; they are in the account export and deleted with your content (migration 0029, `GET/POST /sightings/{id}/search`, `DELETE /sightings/{id}/search/{mark}`).
- Dependencies: workbox-build uses a patched `glob`/`minimatch` (npm audit is clean).
- "I found a cat" posts (kind `found`): for a cat that's safe with the finder while they look for its owner. Green 🏠 pin, "Found cat" badge, a Found tab and filter; the finder's contact (or private messages: "This is my cat!"), name from the collar/tag, a FOUND CAT poster. Owners of missing cats are alerted up to 10 km away whatever the photo looks like (with their own wording), missing posts list found cats in that range, and nearby/area alerts use a new `found_nearby` type. The finder closes the post as *Back with its owner* (counts as a reunion), *Brought to a shelter or vet* or *Found a new home*.
- Town pages for search engines: `/lost-cats/{town}` ("Lost and found cats in Mechelen") lists the cats missing there, recent sightings and shared reunion stories, with tips for owners, nearby towns and buttons into the app; `/lost-cats` lists all towns by country. Found cats get their own section ("Found in Mechelen, looking for their owner") and an "I found a cat" button. Server-rendered, in en/nl/fr/de (Accept-Language or `?lang=`), with hreflang, canonical and breadcrumb data; towns with fewer than 3 posts are `noindex`. The sitemap is now generated from live data (`/sitemap.xml`). Each post's town is looked up once with OSM Nominatim (migration 0028, daily `POST /admin/jobs/place-posts`, 1 request/s).
- App links `?at=lat,lng,zoom` (open the map there) and `?add=missing|found|sighting` (open the report wizard).
- Caretakers for community cats: signed-in users can say "I look after this cat" on a cat profile and keep a shared care log (fed, vet visit, neutered, vaccinated, medicine, note), with "last fed" shown to everyone. Caretakers follow the cat, and followers are alerted when a new sighting is added to it (`cat_sighting`). Care data moves along when profiles merge, is in the account export, and is anonymised or deleted with the account (migration 0027, `GET/POST/DELETE /cats/{id}/care`, `POST/DELETE /cats/{id}/care/log`).
- "Your impact" in the account screen: cats spotted, tips, confirmations, reunions helped, cats you care for and hearts received across all your devices, plus ten badges with progress (`GET /auth/impact`).
- Share cat profiles: a Share button (also for the owner) and `/c/{id}` links with a preview ("Luna is missing — can you help?" and the newest photo) in chat apps and social media.
- Active filters are shown on the map ("2 filters on", one tap to clear). Filters are remembered between visits, so the map no longer looks emptier without explanation; the empty-area message also says when filters hide cats.
- Swipe a bottom sheet down from its top to close it, as with native sheets. The handle is hidden for mouse users, who can't drag it.
- Push notifications and emails arrive in the recipient's language (en/nl/fr/de), using the same wording as the in-app inbox: each device remembers the app language (`X-CatMap-Language` header, `POST /preferences/language`) and each account stores one (migration 0022). Verification, password-reset, password-changed and weekly-digest emails are translated too; anything without a known language stays English.
- "Directions" on every sighting: walking directions in Apple Maps (Apple devices) or Google Maps (everything else).
- The map reopens where you last left it, without asking for your location again. First-time visitors who don't share a location see the area where most cats are instead of a world map.
- Missing-cat posts list every sighting within 3 km since the cat went missing ("Spotted nearby since it went missing"), newest first with distances, for owners and helpers (`GET /sightings/{id}/nearby-since`).
- Missing-cat owners are alerted automatically when someone posts a sighting within 3 km of their active report (last 90 days), in the inbox, by push and by email. No area watch needed. Owners get this specific alert (for their nearest report) instead of the generic "cat near you" one.
- Moderation upgrades: every audit-log entry can carry a reason and a self-declared moderator name (`reason` query param, `X-Admin-Label` header); cat-profile reports (`POST /cats/{id}/report`) and an admin cat list (`GET /admin/cats`); admin force-merge (`POST /admin/cats/{id}/merge`); bulk hide/unhide/delete (`POST /admin/sightings/bulk`); matching admin UI (migration 0021).
- Area watches (`POST /watches/areas`, up to 5 per identity): alerts for new cats near a place without needing push, shown in the Watching screen. Optional weekly email digest of new cats in watched areas (`POST /admin/jobs/weekly-digest`, opt-in preference, migration 0020).
- "Same cat?" duplicate handling: suggest that another cat profile is the same cat (`POST /cats/{id}/merge-suggestions`); once both owners approve, sightings, hearts and watches are merged into one profile (migration 0019).
- Statistics screen (Settings → Statistics) backed by `GET /stats/detail` (totals, missing/reunited, ear-tipped/stray share, sightings per day), and public `GET /sightings/export` (GeoJSON/CSV, bbox + filters, rate-limited, public fields only). The account export now includes confirmations, watches and photo counts. `GET /stats` is unchanged.
- Missing-cat reunion outcomes (returned home / found by others / deceased) with an optional story, `POST /sightings/{id}/relist` to put gone or found posts back on the map, and daily "still missing?" reminders (`POST /admin/jobs/missing-reminders`, migration 0018).
- Add-sighting drafts: unfinished forms (photos, text, pin) are saved locally and can be resumed.
- Distinct location error messages (denied / timed out / unavailable) and an "Add one here" action on empty map areas.
- "Load more" in the list view and notification inbox; `DELETE /notifications/{id}` and a delete button per notification.
- Offline reads: the service worker caches map data (network-first), cat thumbnails, and the app shell.
- `GET /sightings/clusters` returns each cluster's extent (`min_lat`/`max_lat`/`min_lng`/`max_lng`); clicking a cluster zooms to fit its cats.
- Persistent bottom navigation (Recent, Favorites, Watching) so these no longer require opening the map's hamburger menu first.
- "Watching" screen listing everything the current identity follows, with unwatch via the existing bell toggle.
- Cat directory: `GET /cats` (search by name, near-me radius) and a browse UI, so named cat profiles are discoverable without first finding a linked sighting.
- Identity backup reminder after posting, QR takeover warning, and copy-backup-code in Settings.
- Admin UI for comment moderation, the blocked-token list, and push tests.
- Skip link, named map markers, and focus traps on onboarding/install banners.
- Postgres service in CI; i18n completeness test; Playwright coverage for confirm/report, missing-cat, and share pages.

### Fixed
- Cat profiles showed the raw colour value ("orange") in every language and a trailing " · "; traits are translated and joined properly, and the buttons match the sighting page.
- The small maps on cat profiles and in comment tips hid the OpenStreetMap credit (their panel covers the footer); they show a small one now.
- The empty cat directory explains how to create a named cat profile; the empty Watching screen pointed to a bell icon that is now an eye.
- The privacy page lists the stored app language (for translated notifications) and the places saved by area watches.
- Place search finds what you are typing and what is near you: "antw" now suggests Antwerp first when you look at Belgium (it suggested a town in Malaysia). Search uses Photon (komoot), which is built for type-ahead, prefers places near the map centre and uses English, French or German names to match the app. Nominatim's usage policy forbids type-ahead search, so it is now only used for street names of pinned locations. The privacy page lists Photon.
- Add-a-cat flow: the location step shows the pin as a street name ("Near Kerkstraat, Ghent") instead of raw coordinates, and the small map's credit no longer takes up a line at full text size. A photo where no cat is detected showed a red "✗ No cat detected" although posting still works (it goes to moderator review); it is now an amber hint that says so.
- The "couldn't refresh the map" banner was squeezed into an oval on phones (its Retry button stuck out in Dutch and German); it now uses the full width, is announced to screen readers, and no longer comes with a duplicate red toast that covered the sighting buttons.
- Opening a shared sighting on a wide screen left the map on the world view, because the cat was technically "in view"; it now zooms to the cat.
- The confirmation counter next to "Still here? Confirm" was a bare number (including "0"); it now reads "3 confirmations" and is hidden at zero.
- The phone footer is shorter (no wrapped analytics sentence or dangling "·" separators).
- Watching uses an eye icon (nav item and Watch buttons), so it is no longer confused with the notifications bell when the bottom bar shows icons only.
- Accessibility checks now also run in dark mode.
- The sighting action buttons overflowed on narrow phones, pushing some (such as "Add photos") off-screen; they now wrap onto two rows.
- Dependabot: `css-what` and `domutils` (pulled in by `@capacitor/assets`) are overridden to patched versions.
- The notification inbox is shown in the user's language (it showed the server's English text), with plural forms and locale-formatted distances, and each notification now shows when it arrived.
- Relative times ("3 hours ago") follow the app's language instead of the browser's.
- A shared link to a removed or hidden sighting showed raw JSON (`{"detail": ...}`); it is now a small `noindex` 404 page that opens the app, which explains the cat is no longer listed.
- `manifest.webmanifest` is served as `application/manifest+json` instead of `application/octet-stream`.
- The "Continue with Google" button follows the app's language instead of Google's guess from the browser or location.
- The nightly database backup workflow never ran: it used `secrets` in a step `if:`, which GitHub rejects, so the whole file was invalid (and showed as a failed run on every push). The S3 check now happens in the step itself.
- Closing a sighting opened from a shared link (or pressing back) no longer leaves CatMap: the map is placed underneath the link in history. Shared links also centre the map on the cat instead of the visitor's own location.
- The add-sighting location picker opens on the area the main map shows instead of a world map, and follows a pin that arrives after it opened.
- Sighting addresses read "Near Sint-Michielsstraat, Ghent" in the user's language instead of the full multilingual Nominatim chain, and never include a house number.
- Correct singular/plural counts ("1 cat worldwide", "Filtrer (1 actif)") in all four languages, with locale number formatting.
- Password change, set-password and account deletion are rate-limited like login (each call runs Argon2), and push subscription shares the write limit.
- `GET /sightings/mine`, `/watches`, and `/hearts` accept `limit`/`offset` instead of silently truncating at a hardcoded cap.
- Bounding boxes that cross the antimeridian (Pacific / 180°) are accepted.
- Cat search uses the map center for proximity ranking.
- Rate limits on watches and cat-profile mutations; `ProxyHeadersMiddleware` so IP limits see the client.
- Native API host is configurable via `VITE_API_BASE_NATIVE`.
- Docker Python/Node images aligned with CI (3.12 / 20).
- CORS no longer allows every `*.onrender.com` origin by default.
- Sentry error reporting works with sentry-sdk 3 (the removed `send_default_pii` option crashed startup when `SENTRY_DSN` was set); user info, cookies and request bodies are still never sent.
- The language switcher's accessible name includes its visible language code, so voice-control users can activate it.
- "Sign in with Google" works on the website again: the Content Security Policy blocked Google's sign-in script and button frame.
- Native Google sign-in in the Android and iOS apps: the Firebase auth plugin was never registered (it sat in `optionalDependencies`, which Capacitor ignores) and the Google provider was not configured.
- The header fits phones and tablets in every language; "Add cat" was cut off on most phones (Donate goes icon-only and "Add cat" shortens on small screens). Donate and Add cat keep an accessible name when their labels are hidden.
- Lists and map markers show a cat's name when it has one, instead of only the description or a generic "Missing cat".
- The statistics chart says when there were no new sightings instead of showing an empty box.
- The search fields in Recent sightings, the cat directory and "Same cat?" share the app's input styling and have accessible labels.

## [1.0.0] - 2026-08-13

### Added
- Server-authoritative ownership (`is_mine`) on sighting/cat details; identity
  backup now includes created + confirmed IDs.
- My cats lists pending / gone / hidden posts; creators can open their own
  off-map posts.
- Nearby alert prefs load from `GET /api/push/alerts`; saving enables push when
  needed.
- Private tips to missing-cat owners (`POST /api/sightings/{id}/message`) with
  opt-in public contact (`contact_public`).
- Watch / follow sightings and cat profiles (`/api/watches`) with confirm alerts;
  favorites auto-watch.
- Cat profile rename (`PATCH /api/cats/{id}`), unlink UI, and timeline trail map.
- Missing-cat tip map (search-party pins) in the tips thread.
- Combined place + cat search; recent feed pagination; offline queue manager UI;
  multi-step onboarding; mark-individual notification read.

### Fixed
- Tipsters can delete their own comments (was gated on sighting ownership).
- Edit sighting now supports correcting the map pin location.

### Added (prior)
- Missing-cat posts: optional `cat_name` and `contact` fields; mark-as-found flow.
- Comment/tip threads on sightings (with optional location for missing cats).
- User notification inbox plus Web Push (VAPID) and Android FCM delivery.
- Nearby missing-cat alerts (opt-in radius around a location).
- Individual extra-photo deletion (creator/contributor + admin).
- Recent feed filters: kind tabs, text search, near-me, reunited (`found`) posts.
- Device-token blocklist for moderation (`/api/admin/blocked-tokens`).
- Device identity export/import (QR + JSON) in Settings.
- Offline sighting queue (IndexedDB) with auto-flush on reconnect.
- iOS Capacitor platform + CI IPA builds (`frontend/ios/`, release workflow).
- `PUBLIC_SITE_URL` setting wired into backend config (fixes a crash on the
  `/s/{id}` share page).
- Dependabot configuration for pip, npm, Docker base images, and GitHub
  Actions.
- `pip-audit` and `npm audit` checks in CI (non-blocking).
- Multi-photo sightings (up to 6 photos per sighting), with new endpoints to
  fetch additional photos/thumbnails.
- Optional sighting attributes: `color`, `is_ear_tipped`, `is_stray`.
- `/api/sightings` discovery query gains `since`, `until`, `color`,
  `is_ear_tipped`, `is_stray`, `min_confidence`, `limit`, and `offset`
  filters; `/api/admin/reports` gains pagination and sorting.
- `PATCH /api/sightings/{id}` lets a sighting's creator edit its description
  and attributes.
- Versioned API mounted at `/api/v1` (canonical), alongside the existing
  `/api` alias.
- Frontend: a map filter panel (date range, color, ear-tipped/stray status,
  min. cat-detection confidence), persisted to `localStorage`.
- `/api/sightings` list response now includes `description`, `created_at`,
  and `thumbnail_url` for each sighting.
- Frontend: a list/feed view toggle showing nearby sightings as a scrollable
  list alongside the map.
- Frontend: the "add sighting" wizard now supports capturing/selecting up to
  6 photos per sighting, and the detail sheet shows a thumbnail strip and a
  swipeable, keyboard-navigable lightbox gallery.
- Frontend: an "Edit" action for your own sightings, letting you update the
  description, color/pattern, ear-tipped, and stray status.
- Frontend: the share button now attaches the sighting's photo to the native
  share sheet when supported, falling back to link-only sharing, then
  clipboard copy.
- Frontend: a "Save" action on each sighting and a Favorites list, stored in
  `localStorage`.
- Frontend: a dark mode toggle in the header (persisted to `localStorage`,
  defaults to the OS preference), including a dark map tile filter.
- Frontend: a lightweight `/admin` UI (token-gated via `X-Admin-Token`,
  stored in `sessionStorage`) for reviewing reported sightings — sort,
  paginate, and hide/unhide/delete.
- Optional error tracking via Sentry: backend (`sentry-sdk`, gated by
  `SENTRY_DSN`) and frontend (`@sentry/react`, gated by `VITE_SENTRY_DSN` /
  runtime `env-config.js`), both disabled unless a DSN is configured.
- Backend: structured JSON request logging (method, path, status, duration,
  `request_id`), with the request ID echoed back as `X-Request-ID`.
  `LOG_LEVEL` controls verbosity.
- Moderation audit log: hide/unhide/delete actions are recorded in a new
  `admin_actions` table, exposed via `GET /api/admin/actions` and shown in
  the `/admin` UI.
- Nightly database backup workflow (`.github/workflows/backup.yml`) and
  `backend/scripts/backup_db.sh`, with setup/restore docs in
  `docs/operations.md`. Inert until the `BACKUP_DATABASE_URL` secret is set.
- `render-staging.yaml`: a separate Render Blueprint provisioning an
  isolated staging stack (own database, backend, and frontend services).
- Frontend unit/component tests (Vitest + React Testing Library) covering
  `api.js`, `deviceToken.js`, the filters/favorites/theme helpers, and the
  `Modal`/`Toast`/`SegmentedControl` components. Run with `npm test`.
- A Playwright end-to-end test (`npm run e2e`) covering the add-sighting
  wizard's photo-requirement validation, run as a new `e2e` job in CI.
- Accessibility checks (`@axe-core/playwright`) for the map page and the
  add-sighting modal, run as part of the `e2e` CI job.
- Backend: tests for EXIF GPS extraction edge cases (missing/invalid GPS,
  out-of-range coordinates, hemisphere signs, EXIF orientation handling),
  the rate limiter's device-token/IP key fallback, and the `min_confidence`
  discovery filter.

### Fixed
- Vite dev-server proxy rule for `/s/{id}` share links no longer shadows
  every `/src/*` module request (was breaking `npm run dev`).

## [0.2.0] - 2026-06-11
### Fixed
- Server-side upload cropping and cat detection improvements.
- Cat detection accuracy improvements.

## [0.1.0] - 2026-06-09
### Added
- Production readiness pass (Docker, Render deployment, Alembic migrations).
- Server-side cat-in-picture detection (ONNX COCO SSD).
- Google Analytics (GA4) support with consent banner.
- GitHub and website links in the footer.

### Fixed
- Vite dependency and CORS issues for the deployed site.

## [0.0.1] - 2026-06-08
### Added
- Initial release: anonymous world map for geotagging cat sightings, with
  EXIF GPS pin placement, confirmations, reports, and moderation.
