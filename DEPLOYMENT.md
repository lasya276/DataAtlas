# ModelMind deployment

## Environment variables

### Main Vercel project (frontend and backend Services)

Set these in the main Vercel project. Its Root Directory must be the repository
root so it can load the root `vercel.json` and both service directories:

- `CRON_SECRET`: Random server-side secret used to authorize scheduled cleanup requests.
- `BLOB_STORE_ID`: Blob store identifier. Vercel normally injects this after connecting the store.
- `VERCEL_OIDC_TOKEN`: Vercel-provided short-lived credential when running on Vercel; normally supplied automatically.
- `BLOB_READ_WRITE_TOKEN`: Optional fallback or local credential for the Blob SDK.
- `VERCEL_BLOB_READ_WRITE_TOKEN`: Optional alternate read-write credential name accepted by the backend.
- `VITE_BLOB_UPLOAD_SERVICE_URL`: Public URL of the upload-service `/api/upload` endpoint. Set this in the main project's Production and Preview environments because Vite embeds it at build time.

Do not set real secrets in `.env.example`.

### Blob upload service

Create a separate Vercel project with Root Directory `blob-upload-service`.
Set these in that project:

- `UPLOAD_AUTH_SECRET`: Random HMAC secret of at least 32 bytes.
- `FRONTEND_ORIGIN`: Comma-separated exact public frontend origins allowed to create uploads. Add preview origins if preview uploads are needed.
- `BLOB_STORE_ID`: Normally supplied by connecting the private Blob store to this project.
- `VERCEL_OIDC_TOKEN`: Normally supplied by Vercel; use a read-write token only where a manual credential is required.
- `BLOB_READ_WRITE_TOKEN` or `VERCEL_BLOB_READ_WRITE_TOKEN`: Optional manual credentials for local or non-Vercel access.

The upload service must use the same private Blob store connected to the main project.

## Two-project Vercel architecture

This repository is configured for a two-project deployment:

1. The **main application project**, rooted at the repository root, builds two Vercel Services:
   - Frontend service root: `frontend/`; framework: Vite; build command: `npm run build`; output: `dist/`.
   - Backend service root: `backend/`; FastAPI entrypoint: `app.main:app`.
2. The **upload service project**, rooted at `blob-upload-service/`, serves `api/upload.js` at `/api/upload`.

The root [vercel.json](./vercel.json) defines the Services, routing and scheduled cleanup. Set the main project's Vercel Root Directory to the repository root; the service roots in that file are relative to it. Do not set the main project Root Directory to `frontend/` or `backend/`.

Vercel builds each service using dependencies and settings in its own root. The frontend package manifest defines its Vite build. The backend dependencies are in `backend/requirements.txt`.

Connect both Vercel projects to the same private Blob store. Vercel can provide the store ID and OIDC credentials through each project's store connection. Confirm both connections point to the same store; do not use a public store for datasets.

The main project routes `/api/*` to FastAPI and strips the `/api` prefix using the documented backend service `request.path` transform, since FastAPI route definitions do not have that prefix. `/cron/cleanup` is routed directly to FastAPI without changing the path. All other paths go to the Vite frontend; its service-level rewrite to `/index.html` supports React `BrowserRouter` deep links.

The upload service is a separate origin. Its CORS allowlist must include the exact frontend origin(s) in `FRONTEND_ORIGIN`. Main-project frontend-to-FastAPI traffic is same-origin and does not require backend CORS.

This architecture remains public/no-login. `UPLOAD_AUTH_SECRET` protects upload reservations, and `CRON_SECRET` protects scheduled cleanup; neither is application user authentication.

## Scheduled Blob cleanup

FastAPI exposes `GET /cron/cleanup`. The main project's root `vercel.json`
configures a static Vercel Schedule to invoke it hourly:

```json
{
  "schedules": {
    "blob-cleanup": {
      "schedule": "0 * * * *",
      "path": "/cron/cleanup",
      "requestMethod": "GET"
    }
  }
}
```

The hourly expression is UTC. Hobby Schedules have a 15-minute scheduling
window; executions can be delayed or overlap. A failed or partial execution
is not guaranteed an automatic retry, though remaining eligible objects can
be handled by a later successful run. Cleanup is not guaranteed to run at the
exact hour or at an object's expiry time. The standalone backend configuration in
`backend/vercel.json` uses the same Schedule if deployed with `backend/` as its
project root. Do not run both deployment configurations for the same
environment, or cleanup may be invoked twice.

Set `CRON_SECRET` in the Vercel project running the FastAPI service. Vercel
sends it as `Authorization: Bearer <secret>`, and arbitrary requests without
the exact value receive `401`. The Schedule specifies `requestMethod: "GET"`
because the cleanup endpoint accepts GET.

Registered datasets become logically expired after 48 hours and are no longer
available through the application, independently of when Blob deletion runs.
The hourly cleanup removes registered dataset Blobs after the 48-hour
retention threshold; unfinalized CSVs without matching metadata become
eligible for deletion after the 1-hour orphan grace period. Physical deletion
is eventual, not guaranteed at the exact expiration or eligibility time: it
waits for a successful scheduled run, which may be delayed, and partial
deletion failures are reported for a later cleanup attempt.

## Vercel and Hobby-plan limitations

Vercel Services and Schedules are currently Beta and available on all plans.
Hobby supports hourly Schedules, with a 15-minute scheduling window. Hobby
allows up to 100 static schedules per deployment, 1,000 schedules per team,
and 5,000 scheduled/manual runs per billing period. This cleanup schedule uses
about 720 runs in a 30-day month; other schedules and manual runs count toward
the same run limit. Scheduled invocations also use the target Function's
included Hobby usage.

The private Blob store is available on Vercel plans, subject to current storage and usage limits. A private store must be connected to both projects or both projects must receive credentials for the same store. A public Blob store must not be used for ModelMind datasets.

The current Vite proxy in [frontend/vite.config.js](./frontend/vite.config.js)
is for local development only. Production routing is defined by the root
Services configuration. Vercel sends scheduled requests with
`Authorization: Bearer <CRON_SECRET>`; the FastAPI route rejects missing or
incorrect values.
