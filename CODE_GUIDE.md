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

Review git status and git diff --cached --name-only before pushing. The root allowlist includes only index.html, README.md, CODE_GUIDE.md, and .gitignore, plus five named JPEG images under screenshots/. Capture those images with synthetic library records in a clean profile. Review any new allowlist entry individually. Keep private exports, local paths, and test browser profiles outside version control.

## Google profile

The final closure in index.html adds the profile button only on the configured GitHub Pages origin. Opening it loads Google Identity Services on demand. The callback uses Web Crypto and Google public keys to verify the signature, issuer, audience, subject presence, expiration and per-attempt nonce. Closing the dialog invalidates pending callbacks. The greeting stays in memory until logout, reload or expiry.

This is a display feature. Never use the browser state to authorize access to protected resources. Future server features must verify credentials on the server. The library and backup paths are independent of identity.

For another deployment, register its exact HTTPS origin in a Google Web client and replace the origin guard, public client ID and privacy contact. Never embed a client secret. Check the privacy view with ?privacy, guest access while offline, cancellation, a valid login and sign-out. Verify that each leaves library contents unchanged.
