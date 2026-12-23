# Anime Archive

Track episodes, rate seasons, and find your next series in a personal anime library that runs entirely in the browser. The app ships as one HTML file and works without an account or build step.

**[Launch Anime Archive](https://marsh-bambusha.github.io/anime-archive/)** · [Download ZIP](https://github.com/Marsh-bambusha/anime-archive/archive/refs/heads/main.zip) · [Code guide](CODE_GUIDE.md)

![Desktop library in Midnight Sakura showing poster cards, ratings, watch status and genre filters](screenshots/library.jpg)

[Setup](#setup) · [Screenshots](#screenshots) · [Example results](#example-results) · [Architecture](#architecture) · [Backups](#backups) · [Development](#development)

## Setup

### Use the hosted app

1. [Open Anime Archive](https://marsh-bambusha.github.io/anime-archive/) and choose **Add anime**.
2. Enter a title. Choose a catalogue match or fill in the details yourself. Use **Add many** to paste several titles, one per line.
3. Save a title to **Watchlist**, select **Start**, then use **+1 ep** as you watch. With a known episode total, the final increment marks the title completed.

Return in the same browser profile to see your collection. To bring an existing library across, use [JSON import](#backups).

### Run a local copy

[Download the ZIP](https://github.com/Marsh-bambusha/anime-archive/archive/refs/heads/main.zip), extract it, and open **index.html** in a modern browser. Only that file is required. Chrome or Edge is recommended for automatic JSON file backups.

> [!IMPORTANT]
> The hosted site and a downloaded copy use separate browser storage. Moving a local HTML file can also change which library the browser opens. Export your collection before moving files, switching profiles, or clearing site data.

## Screenshots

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
    subgraph Browser["Browser"]
        App --> UI["Library · Discover · Statistics"]
        UI <--> State["Collection and filters"]
        State <-->|"Load and save"| Storage["localStorage · library and settings"]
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

Open [the local preview](http://127.0.0.1:8000/) and edit [index.html](index.html). Python 3 is optional and only used here to serve the static files. Use an isolated browser profile for tests. The [code guide](CODE_GUIDE.md) maps the main functions and includes a regression checklist.

GitHub Pages publishes the repository root from `main`. Keep personal exports, backups, and test profiles out of Git.

## Optional Google sign-in

On the [hosted app](https://marsh-bambusha.github.io/anime-archive/), choose **Sign in** to personalize your account panel. **Account → Sign out**, reloading the page or session expiry clears your greeting. The downloaded HTML works as a guest.

All users of the same browser profile share its local library. Signing in provides no access control, separate libraries or cloud sync. Keep your JSON backups. See the [privacy policy](https://marsh-bambusha.github.io/anime-archive/?privacy).
