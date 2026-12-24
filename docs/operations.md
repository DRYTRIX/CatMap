# Operations

## Database backups

`.github/workflows/backup.yml` runs nightly (03:00 UTC) and on-demand
(`workflow_dispatch`). It dumps the Postgres database with
`backend/scripts/backup_db.sh` and uploads the gzipped `.sql.gz` file as a
workflow artifact (30-day retention).

### Setup

1. In Render, open `catmap-db` → **Connect** and copy the **External
   Connection String** (the internal one isn't reachable from GitHub
   Actions).
2. In the GitHub repo, go to **Settings → Secrets and variables → Actions**
   and add a secret named `BACKUP_DATABASE_URL` with that connection string.
3. (Optional) For longer-than-30-day retention, also copy backups to an
   S3-compatible bucket by adding these secrets:
   - `BACKUP_S3_BUCKET` — bucket name
   - `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`
   - `AWS_DEFAULT_REGION` (and `AWS_ENDPOINT_URL` for non-AWS providers like
     Backblaze B2, Cloudflare R2, etc.)

If `BACKUP_DATABASE_URL` isn't set, the workflow runs but skips the backup
step (visible as a warning in the run log) — it won't fail CI or alert
anyone.

### Restoring a backup

Download the artifact (or S3 object), then:

```bash
gunzip -c catmap-20260101T030000Z.sql.gz | psql "$DATABASE_URL"
```

Use a connection string for the target database (a fresh Render Postgres
instance, or a local Postgres for testing). Restoring into a database that
already has data will likely produce conflicts — restore into an empty
database, or drop and recreate it first.

After restoring, run `alembic upgrade head` (or let the app's startup
migration runner do it) if the backup predates the running app's migrations.

## Manual backup

You can also run the backup script directly against any database:

```bash
DATABASE_URL=postgresql://user:pass@host:5432/catmap ./backend/scripts/backup_db.sh ./backups
```

Requires `pg_dump` (the `postgresql-client` package).

## Missing-cat reminders

Owners of active missing-cat posts get a "Still missing?" inbox/push nudge
every `MISSING_REMINDER_DAYS` days (default 14) of inactivity. The job is the
admin-only `POST /api/admin/jobs/missing-reminders` (header `X-Admin-Token`),
run daily by `.github/workflows/reminders.yml`. To enable it, add the
`CATMAP_API_URL` (e.g. `https://catmap-backend.onrender.com`) and
`CATMAP_ADMIN_TOKEN` repository secrets. Reminders are throttled per post, so
running the job more often is harmless.

## Photo matching for missing cats

Every uploaded photo gets an appearance embedding: the cat is located with the
detection model and described by DINOv2-small (quantised ONNX, ~24 MB,
`models/dinov2-small-q.onnx`, downloaded by `scripts/fetch_model.py` at build
and start; set `CAT_MATCH_ENABLED=false` to turn it off). It powers:

- owner alerts — every sighting within 3 km, plus sightings whose photo looks
  like the missing cat up to 10 km ("A cat that looks like Luna was spotted");
- look-alikes first in "Spotted nearby since it went missing";
- "Could this be Luna?" on sightings that look like a missing cat nearby.

`/healthz` reports `cat_matching` (`ready`, `unavailable`, `disabled`). Without
the model everything works as before, just without photo matching. Older
photos are described in batches by the admin-only
`POST /api/admin/jobs/index-photos?limit=200`, which the daily reminders
workflow also calls. Memory: both models together peak around 360 MB.

## Area watches and the weekly digest

Users can watch up to 5 areas (centre + radius) from the Watching screen. New
cats posted inside an area create an inbox notification (and a push, if the
device is subscribed) — no push subscription required. Signed-in users with a
verified email can also opt in to a weekly digest of new cats in their areas
(Account → email preferences). The digest is sent by
`POST /api/admin/jobs/weekly-digest`, run Mondays by
`.github/workflows/digest.yml` with the same `CATMAP_API_URL` /
`CATMAP_ADMIN_TOKEN` secrets as the reminders job. It needs email configured
(Resend, below), skips users with nothing new, and won't send to the same user
twice within 6 days. Area watches are matched in Python against all watches on
each new post, which is fine into the thousands of watches; move the match into
a bounding-box SQL query if that grows.

## Push notifications

CatMap supports three notification channels:

1. **In-app inbox** — always available; polled via `/api/notifications`.
2. **Web Push (VAPID)** — browser PWA; requires VAPID keys on the backend.
3. **FCM (Android)** — native app via Capacitor; requires Firebase.

### Web Push (VAPID)

Generate a keypair:

```bash
npx web-push generate-vapid-keys
```

Set on the backend (Render → `catmap-backend` → Environment):

- `VAPID_PUBLIC_KEY` — the public key
- `VAPID_PRIVATE_KEY` — the private key
- `VAPID_SUBJECT` — e.g. `mailto:you@example.com`

The frontend service worker registers push subscriptions against
`/api/push/subscribe`.

### FCM (Android)

1. Create a Firebase project and add an Android app (`com.catmap.app` or your
   application id).
2. Download `google-services.json` into `frontend/android/app/`.
3. Create a Firebase service account with **Firebase Cloud Messaging API
   Admin** and paste the JSON into `FCM_SERVICE_ACCOUNT_JSON` on the backend
   (single-line JSON string).

Without Firebase configured, the app still works — inbox notifications remain;
native push is skipped gracefully.

### Nearby missing-cat alerts

Users opt in via **Settings → Alert me about missing cats nearby**. The
backend stores `alert_lat`, `alert_lng`, and `alert_radius_km` on each push
subscription and notifies matching devices when a new `kind=missing` post is
created.

## Accounts, email, and Google sign-in

Accounts are **optional**. Anonymous device-token usage continues to work.
Signing in links the current device token to the account so ownership,
hearts, and inbox sync across devices.

### Resend (email)

1. Create a [Resend](https://resend.com) account and API key.
2. Verify your sending domain (or use Resend's onboarding domain for tests).
3. Set on the backend:
   - `RESEND_API_KEY`
   - `EMAIL_FROM` — e.g. `CatMap <noreply@yourdomain.com>`
   - optional `EMAIL_REPLY_TO`
4. With the key unset, verification / reset / notification emails are no-ops
   (useful for local Docker).

### Google OAuth

1. In Google Cloud Console, create OAuth client IDs for **Web**, **Android**,
   and **iOS** (same project as Firebase if you already use FCM).
2. Set `GOOGLE_CLIENT_IDS` on the backend to the comma-separated list of all
   client IDs.
3. Set `VITE_GOOGLE_CLIENT_ID` on the frontend to the **web** client ID.
4. Native apps sign in through `@capacitor-firebase/authentication`, configured
   in `capacitor.config.json` with `providers: ["google.com"]` and
   `skipNativeAuth: true`. The plugin only fetches a Google ID token, which is
   posted to `/api/auth/google`; no Firebase session is created.
5. Firebase console → Authentication → Sign-in method: enable **Google**. This
   adds the OAuth clients to the Firebase config files, then re-download both.
6. Android: add the SHA-1 and SHA-256 fingerprints of the upload key **and** of
   the Play app-signing key to the Firebase Android app, then update
   `google-services.json` (and the `ANDROID_GOOGLE_SERVICES_JSON` secret). It
   must contain a web OAuth client (`client_type: 3`): Android tokens are
   issued for that web client ID, so it must be in `GOOGLE_CLIENT_IDS`.
   Without `google-services.json` the app crashes on launch.
7. iOS: `GoogleService-Info.plist` must contain `CLIENT_ID` and
   `REVERSED_CLIENT_ID`; iOS tokens are issued for that `CLIENT_ID`. The
   release workflow registers `REVERSED_CLIENT_ID` as a URL scheme in
   Info.plist; for local Xcode builds, add it under URL Types yourself.
8. Email/password remains available so App Store guideline 4.8 is satisfied
   without Sign in with Apple.
