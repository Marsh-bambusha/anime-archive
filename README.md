# Anime Archive

Track episodes, rate anime and find your next series on **Windows, Android or the web**. Start in guest mode or use private Google Drive sync across devices.

**[Open the website](https://marsh-bambusha.github.io/anime-archive/)** · [Windows installer](https://github.com/Marsh-bambusha/anime-archive/releases/download/v2.1.0/Anime-Archive-2.1.0-x64-Setup.exe) · [Android APK](https://github.com/Marsh-bambusha/anime-archive/releases/download/v1.0.0/Anime-Archive.apk) · [Code guide](CODE_GUIDE.md)

![Desktop library in Midnight Sakura showing poster cards, ratings, watch status and genre filters](screenshots/library.jpg)

[Setup](#setup) · [Screenshots](#screenshots) · [Example results](#example-results) · [Architecture](#architecture) · [Backups](#backups) · [Development](#development)

## Setup

### Install the native apps

| Platform | Download | Install |
| --- | --- | --- |
| Windows x64 | [Download installer](https://github.com/Marsh-bambusha/anime-archive/releases/download/v2.1.0/Anime-Archive-2.1.0-x64-Setup.exe) | Run Setup, then open Anime Archive from Start. Requires Microsoft Edge WebView2 Runtime. |
| Android 6+ | [Signed APK](https://github.com/Marsh-bambusha/anime-archive/releases/download/v1.0.0/Anime-Archive.apk) | Open the APK on your device. Google sign-in needs Google Play services. |

The Windows installer is unsigned. Check its SHA-256 against the [release](https://github.com/Marsh-bambusha/anime-archive/releases/tag/v2.1.0).

On Windows, choose **Sign in**, enter the six digits in the browser on the same PC and allow local network access if prompted. Return to the app and wait for **Synced**. Leave **Stay signed in** checked to resume on restart. When access expires, your paired browser can open to renew it. On Android, in **Profile**, sign in with the same Google account as the website. Guest collections stay separate until you copy them. Keep a JSON backup before transferring data. Sync runs while the app is open. The shared file format has passed compatibility tests with sample records. Live Google account sync still needs end-to-end testing.

[Windows build](windows/README.md) · [Android build](phone/README.md) · [Google Drive sync](#google-drive-sync)

### Use the hosted app

1. [Open Anime Archive](https://marsh-bambusha.github.io/anime-archive/) and choose **Add anime**.
2. Enter a title. Choose a catalogue match or fill in the details yourself. Use **Add many** to paste several titles, one per line.
3. Save a title to **Watchlist**, select **Start**, then use **+1 ep** as you watch. With a known episode total, the final increment marks the title completed.

Use [Google Drive sync](#google-drive-sync) to access your library across devices, or return to the same browser profile for guest mode. To bring an existing library across, use [JSON import](#backups).

### Run a local copy

[Download the ZIP](https://github.com/Marsh-bambusha/anime-archive/archive/refs/heads/main.zip), extract it, and open **index.html** in a modern browser. Only that file is required. Chrome or Edge is recommended for automatic JSON file backups.

> [!IMPORTANT]
> The hosted site and a downloaded copy use separate browser storage. Moving a local HTML file can also change which library the browser opens. Export your collection before moving files, switching profiles, or clearing site data.

## Screenshots

### Native apps

Windows uses Rust and Tauri with the same interface as the website. Android uses Python and Flet.



<p align="center"><img src="screenshots/android-edit.png" alt="Android editor with episode counts, ratings, notes and favourite controls" width="300"></p>

On Android, tap a title to update your progress, rating, notes or favourites. The screenshot above shows the signed APK running on an emulator with sample data. The remaining screenshots show the website.

### Google Sign-In and Cloud Sync

| Google Sign-In | Cloud Sync |
| --- | --- |
| Choose whether to stay signed in on this device. | Check the last sync time, sync now or copy guest titles. |
| ![Sign-in panel explaining private Drive storage with Stay signed in selected](screenshots/google-sign-in.png) | ![Account panel showing three synced titles, Sync now, Copy guest library and Sign out](screenshots/cloud-sync.png) |

These screenshots use a sample library and simulated Google responses. [Learn how to set up sync](#google-drive-sync).

### Discover

Filter by genre, hide sequels, and browse trending, seasonal, or upcoming titles. Favourites and highly rated shows help rank suggestions. The featured recommendation and results below use the **Cyberpunk** theme.

![Discover with a featured recommendation, category controls and a row of anime posters](screenshots/discover.jpg)

### Mobile and appearance

<table>
<tr><th>Mobile library · Spirited Garden</th><th>Appearance · Washi Paper</th></tr>
<tr>
<td width="33%" valign="top"><img src="screenshots/mobile.jpg" alt="Mobile library with two columns and bottom navigation" width="100%"></td>
<td width="67%" valign="top"><img src="screenshots/appearance.jpg" alt="Appearance controls for the theme, accent colour and background image" width="100%"><p>Open <strong>Appearance</strong> to preview a preset, choose an accent colour, or enter a background image URL. Select <strong>Save appearance</strong> to keep the settings in this browser.</p></td>
</tr>
</table>

The gallery uses a demonstration library with sample ratings and artwork from [AniList](https://anilist.co/). A new library starts empty.

### Themes

<details>
<summary>Browse all 20 presets</summary>

| Style | Presets |
| --- | --- |
| Dark | Midnight Sakura, Crimson Night, Obsidian Gold, Void Eclipse |
| Light | Japanese Minimal, Pastel Dream, Washi Paper, Solar Commons |
| Nature | Koi Pond (A Silent Voice), Summer Sketchbook, Spirited Garden, Anemone Sunshine |
| Neon | Cyberpunk, Pixel Dusk, Neon Synthwave, Phosphor Terminal |
| Decorative | Haveli & Sarson, Aurora Glass, Brass & Steam, Festival Night |

</details>

## Example results

Try these three fictional entries in an empty library. Enter the genre as a tag and leave Lantern Run unrated.

| Title | Genre | Status | Episodes watched | Rating |
| --- | --- | --- | ---: | ---: |
| Orbit Express | Action | Completed | 12 / 12 | 9 |
| Paper Planets | Drama | Watching | 3 / 10 | 8 |
| Lantern Run | Action | Watchlist | 0 / 6 | — |

<img align="right" width="245" src="screenshots/statistics.jpg" alt="Statistics for the sample library showing 15 episodes, 6.0 hours and 33% completion">

### Search the collection

Select **All titles**, clear other filters, then press **/** to focus search. Try each query separately.

| Query | Matching title |
| --- | --- |
| `rating:>=8 #action` | Orbit Express |
| `status:watching` | Paper Planets |
| `is:unrated` | Lantern Run |
| `-#action` | Paper Planets |

### Read the statistics

Open **Statistics** to see **15 episodes** and **6.0 estimated hours**. The app counts 12 completed episodes plus 3 in progress and estimates 24 minutes per episode.

**33% completion** means one of three titles is finished. The yearly recap counts recorded progress changes, so entries added with existing progress can contribute to the total without appearing in the recap.

<br clear="right">

## Architecture

GitHub Pages serves the same [index.html](index.html) that you can open locally. The browser handles editing, filtering, statistics, and persistence.

```mermaid
flowchart TD
    Pages["GitHub Pages"] --> App["Anime Archive · index.html"]
    File["Local HTML file"] --> App
    State <-->|"Signed in on Pages"| Drive["Google Drive · private app data"]
    subgraph Browser["Browser"]
        App --> UI["Library · Discover · Statistics"]
        UI <--> State["Collection and filters"]
        State <-->|"Load and save"| Storage["localStorage · guest library, settings and pending edits"]
        State -->|Snapshots| DB["IndexedDB · recovery, covers and file handles"]
        UI <-->|"Cached artwork"| DB
    end
    State <-->|"Import and export"| JSON["User-selected JSON file"]
    UI <-->|"Online lookups"| APIs["Anime catalogues and image hosts"]
```

- **Library** applies search and filters across the full collection before rendering up to 48 cards per page. Each season can have its own progress, rating, and format under **Options → Edit**.
- **Offline use** supports browsing and editing in an open app or downloaded copy. Posters cache as you browse. Loading the hosted page for the first time, fetching new artwork, and checking upcoming episodes require a connection.
- **Network requests** can send titles, identifiers, search terms, and image URLs to AniList, Kitsu, Tenrai, Jikan, image hosts, or the AllOrigins proxy. Some lookups run automatically for missing metadata.

## Backups

| Task | What to do |
| --- | --- |
| Move a library | Export JSON from the original copy. In the destination, open **Library tools → Merge new titles → Choose file**. Verify the title count. Recognized duplicates are skipped. |
| Recover an earlier version | Download a snapshot from **Library tools → Local recovery copies**. Export the current library before using **Restore entire library**, which replaces existing entries after confirmation. |
| Keep an external backup | Choose an automatic JSON backup file in **Library tools**. Use a new filename and check the saved status. Supported browsers remember the file and may ask you to **Allow updates** again. |
| Use a shared folder | Sync manually, one device at a time. Wait for the folder provider to finish syncing. Keep the sync file separate from the automatic backup. |

Imports support Anime Archive JSON, MyAnimeList XML, and AniList MediaListCollection JSON. Archive exports include notes and poster URLs. Keep them private. Clearing browser data can erase both the library and its local recovery copies.

## Development

```sh
git clone https://github.com/Marsh-bambusha/anime-archive.git
cd anime-archive
python -m http.server 8000 --bind 127.0.0.1
```

Open [the local preview](http://127.0.0.1:8000/) and edit [website/index.html](website/index.html), then copy it to the root index.html for GitHub Pages. Python is optional for the website. See the [native build guide](phone/README.md) for Python and Flet development. Use an isolated browser profile for tests. The [code guide](CODE_GUIDE.md) maps the main functions and includes a regression checklist.

GitHub Pages publishes the repository root from `main`. Keep personal exports, backups, and test profiles out of Git.

## Google Drive sync

1. Open the [hosted app](https://marsh-bambusha.github.io/anime-archive/), select **Sign in**, choose Google and allow access to Anime Archive’s private app data.
2. To bring over your existing collection, choose **Copy guest library** on the device where it appears. Make sure you chose the intended Google account before confirming. This adds missing titles and keeps the original guest library. For a collection in a downloaded HTML file, export JSON there and use **Library tools → Merge new titles → Choose file** while signed in on the website.
3. Wait for **Synced** in the account panel. On another device, use the same Google account. Changes sync automatically while connected. **Account → Sync now** checks immediately.

Anime Archive requests a stable account ID and permission for its own hidden Drive data. It skips the email and profile permissions. Google may still list permissions granted to an earlier version.

Your ratings, progress, notes and other title data travel together. Theme, local artwork cache and guest file backups stay on the device. The downloaded app works in guest mode. Google Drive sync uses hidden application storage and cannot browse ordinary Drive files.

**Stay signed in on this device** remembers your account ID. On refresh or browser restart, the site briefly redirects to Google and resumes sync if Google still authorizes your account. Choose **Reconnect** if Google needs confirmation or access expires during use. Uncheck the option on shared devices. Sign out to stop automatic restoration. Pending changes stay in that browser until the same account reconnects. Avoid editing the same title on two devices at once. If both devices write before either sees the other, one complete title record wins. Keep independent JSON exports, especially before a restore or clearing site data. Sign out on shared devices. Browser caches, guest data and pending edits can remain accessible locally. See the [privacy policy](https://marsh-bambusha.github.io/anime-archive/?privacy).
