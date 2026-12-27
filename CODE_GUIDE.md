# Anime Archive code guide

## Source map

The runtime is [index.html](index.html). CSS, theme artwork, markup, and JavaScript ship together. Search for the function names below rather than relying on line numbers. There is no package manager or compilation step.

| Area | Entry points | Responsibility |
| --- | --- | --- |
| Startup | load, normalize, initializeFileBackup, render | Read browser data, normalize records, check saved file access, and draw the library. |
| Editor | openEditor, lookupAnime, applyLookupMatch, validProgress | Populate the form, match a title, and validate changes. Search requests can finish out of order. Keep the cancellation and serial checks. |
| Seasons | renderSeasons, relOf, attachSeasonTo | Maintain editable parts and suggest relationships from normalized names. Title matching is heuristic. |
| Views | filtered, compileQuery, drawGrid, updateDashboard | Apply search and sorting before slicing the page. Reuse cards only for the current page. |
| Images | queuePosterLookups, scanCovers, cacheOne, replacement | Find missing URLs, read cached images, download covers, and repair failed links. |
| Discovery | initDisc, fetchDiscBatch, renderDisc, affinity | Fetch online suggestions, filter candidates, and rank by shared genres. |
| Statistics | totalEp, report | Combine main and season progress and summarize recorded increases. |
| Appearance | applyAppearance, persistAppearance | Apply theme variables and save display preferences independently. |

## Follow a rating change

1. The grid change handler locates a title by its ID and updates its numeric rating. Zero means unrated.
2. save invalidates the search and relationship caches. flushSave compares the stored library with the baseline from the last successful read or write. A conflict pauses saving so another tab cannot silently overwrite changes.
3. The previous nonempty JSON becomes a recovery snapshot. The current library is serialized into localStorage and autoBackup schedules the latest snapshot and optional file update.
4. The edited card is invalidated. renderPreservingScroll reapplies sorting and filters, so the title may move to another page or leave the current results.

When adding a control, update the underlying record and use the same save path. Updating only the visible card loses the change on reload.

## Records and persistence

The portable archive is a JSON array. The following synthetic example illustrates a single entry.

~~~json
[
  {
    "id": "example-1",
    "title": "The Clockwork Orchard",
    "type": "TV",
    "status": "watching",
    "ep": 3,
    "eps": 12,
    "rating": 8,
    "favorite": true,
    "tags": ["Fantasy"],
    "notes": "",
    "poster": "",
    "seasons": [],
    "history": []
  }
]
~~~

Statuses are watchlist, watching, watched, hold, and dropped. A zero episode total means unknown. Optional fields include Japanese titles, catalogue IDs, custom poster flags, and timestamps. Keep legacy fields readable. Check normalize, EXTRA, the editor submit handler, and parseFile together when changing the schema.

| Store | Contents |
| --- | --- |
| localStorage key animeArchivePersonal_v2 | Primary library JSON. Keep this key stable across upgrades. |
| IndexedDB animeArchiveRecovery | Browser recovery copies, including latest and previous when available. |
| IndexedDB animeArchiveBackupDestinations | File handle and last known file data, keyed by the page pathname. |
| IndexedDB animeArchiveOfflineCovers | Image blobs keyed by original poster URL. |
| Other browser keys | Theme, view, recommendation preferences, and catalogue caches. |

Browser quotas apply. The full library is still parsed and serialized as one array. Pagination limits the rendered cards, but does not remove the storage limit. On a storage warning, export the in-memory library before refreshing.

## File backup lifecycle

The file picker requires a user action. destinationStore saves the chosen handle. On startup, resumeDestination checks permission. enqueueFile serializes writes and checks the stored baseline and destination contents. A denied permission or an external change pauses file updates. Browser snapshots remain independent.

A real file write is asynchronous. Wait for the active backup status before closing the browser. The backup contains records and source URLs. It excludes image blobs, permission handles, recovery history, and interface settings. Opening a different copy of the app may require choosing a destination again.

## Image lifecycle

Visible cards get priority. A local blob can be displayed without a network request. Otherwise the browser can preview a valid URL while the cache fills. Expired or inaccessible sources use a separate repair queue. scanCovers releases object URLs when their images leave the active view. Never persist a temporary blob URL in a library record.

## Regression checklist

Use an isolated browser profile and synthetic records. Keep all test exports outside the repository.

1. Open with empty storage, add a title offline, and reload. Check its notes, status, and progress.
2. Add more than 48 records. Search for a last-page title, rate it, change the sort, and clear the query. Verify the total and page controls.
3. Edit a season, try invalid episode counts, and undo a bulk removal. Verify custom ordering.
4. Browse posters online, revisit offline, and confirm previously cached artwork displays. Check failed requests leave the library usable.
5. Export JSON. Merge it twice and check duplicates are skipped. Restore into an empty test profile and compare fields.
6. Choose a disposable backup file. Restart the browser, change a rating, and inspect the JSON. Edit the file externally and confirm the app pauses before overwriting it.
7. Check narrow and wide layouts, keyboard navigation, and Discover hover behavior.

## Publishing safely

Review git status and git diff --cached --name-only before pushing. The root allowlist covers web and native source, documentation and named screenshots. Publish the signed APK, Windows installer and checksums as release assets. Keep caches, credentials, personal data, signing materials and build outputs out of Git. Use synthetic records for screenshots.

## Native app

The [Windows shell](windows/README.md) embeds website/index.html via Tauri. Keep the root Pages copy byte-identical. The desktop sign_in command opens website/pair.html on the hosted origin. Google Identity Services returns a temporary access token to the browser. The browser posts it to a short-lived local listener using a random path and a code from the app. The embedded interface calls connect, checks the account and runs the same Drive merge as the website. No desktop refresh token is stored. Optional session persistence keeps the expiring token and browser pairing key in Windows Credential Manager. The browser verifies signed renewal requests and attempts silent Google authorization at the existing website callback. The desktop verifies the account ID before syncing.

The [Android app](phone/README.md) uses phone/src/main.py for Flet, library.py for SQLite and Drive, and identity.py with MainActivity.kt for Android authorization. Run phone/test_archive.py before packaging.

## Google Drive sync

The final closure in index.html enables Google Identity Services on the configured Pages origin. The OAuth token client requests only openid and drive.appdata. Google userinfo supplies the stable subject ID. Keep include_granted_scopes false and use only sub, even if a previous grant returns additional fields. The app shows the storage explanation before opening the Google account chooser. The browser keeps the access token in memory, and Drive enforces access. With Stay signed in enabled, only the subject ID is remembered for sign-in. On startup restore uses a top-level Google OAuth redirect with prompt=none, a login hint and one-use session state. It clears the callback fragment, validates the state, scope, expiry and returned subject, then starts the normal sync path. Failed restoration offers Reconnect. Sign-out clears the remembered subject before reloading. No service credentials or refresh tokens ship with the app.

After sign-in, connect obtains a Web Lock for the account and switches flushSave to driveSave. The original guest array remains separate. Guest file writes, recovery and shared-folder controls stay out of the Drive path. Only an explicit guest copy or import adds local titles. Sign-out reloads the guest library.

- record compares the current array against the last displayed baseline and saves changed rows to localStorage under archiveQueue plus the Google subject. A separate writer key identifies this browser. Storage errors keep the unsaved warning active.
- run reads private appDataFolder files on login, after edits, on reconnect or visibility changes, and every 45 seconds. readFiles reuses unchanged versions. writeRows creates one file per writer with a multipart upload and updates its contents with PATCH. A successful write acknowledges only the rows sent.
- combine selects the highest logical counter per title ID, breaking ties by writer ID. A null row preserves a deletion. The empty ID carries custom order. Detected overlapping queued edits prompt for a choice. Truly simultaneous writes converge deterministically at title granularity. Different fields on one title do not merge independently. Old writer files can retain earlier data, so use Drive’s hidden app data removal for full deletion.
- The signed-in import path records the merged or restored library before rendering. Keep the guest STORE key and backup destinations separate. Browser storage quotas apply to the pending queue. Never clear it on a failed upload.

For another deployment, enable Google Drive API, configure the scopes above and authorize the exact HTTPS origin and register the full callback URL including its trailing slash in a Web OAuth client. Update the callback and pathname guard in restore. Replace the origin guard, public client ID and privacy contact. Never embed a client secret.

Test with disposable accounts and isolated browsers. Check empty-account login, copying a guest library, a rating on device A, offline edits on B, simultaneous changes, deletion, token expiry, JSON merge, sign-out and reopening. Compare the original guest JSON and verify a second account sees none of the first account’s library.
