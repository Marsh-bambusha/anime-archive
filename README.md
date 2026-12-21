# Anime Archive

**[Open Anime Archive in your browser](https://marsh-bambusha.github.io/anime-archive/)**

A personal anime library that runs in a single HTML file. Track episodes and seasons, rate shows, and find something to watch next. Each browser profile starts with an empty library. No account, build step, or server is required.

![Anime Archive desktop library in Midnight Sakura with title cards, ratings, status filters and genre chips](screenshots/library.jpg)

**[Download the latest ZIP](https://github.com/Marsh-bambusha/anime-archive/archive/refs/heads/main.zip)** · [Themes](#themes) · [Screenshots](#screenshots) · [Backup and restore](#back-up-and-restore) · [Code guide](CODE_GUIDE.md)

## Start online

[Launch the live app](https://marsh-bambusha.github.io/anime-archive/) and choose **Add anime**. No download or sign-in is required. Bookmark the site and return in the same browser profile to keep using your library.

The website and a downloaded copy store their libraries separately. To move your collection, export JSON from the original copy, then open **Library tools → Merge new titles → Choose file** on the website. Keep a separate backup before clearing browser data.

## Run a downloaded copy

1. Download the repository from **Code → Download ZIP** and extract it.
2. Open [index.html](index.html) in a modern desktop browser. Chrome or Edge is recommended for automatic JSON file backups.
3. Choose **Add anime**, enter a title, and select a catalogue result or save your own details. Use **Add many** to paste one title per line.
4. Open **Library tools** and export a JSON copy before moving to another browser, profile, or computer.

Keep the HTML file at a stable location. Browser storage for local files can vary by browser and file location. Renaming or moving the app can make an existing library appear empty. Return to the original file and profile to export your data.

## Everyday use

| Goal | How to do it |
| --- | --- |
| Track progress | Start a watchlist title and use **+1 ep**. A known episode total lets the app mark it completed. |
| Manage a franchise | Open **Options → Edit** and add parts with their own format, status, progress, year, and rating. |
| Find a title | Press **/** to focus search. Try `rating:>=8 #action`, `is:unrated`, or `"space travel" -horror`. |
| Browse a large collection | Search and filters cover the entire library. The grid displays up to 48 titles per page. |
| Get suggestions | Open **Discover** and choose a category or genre. Ratings and favourites help prioritize related genres. |
| Review activity | Open **Statistics**. Watch time is estimated at 24 minutes per episode. Logged increases include manual corrections. |

## Screenshots

**Discover in Cyberpunk** · Browse recommendations, filter by genre, hide sequels, and add a title straight to your watchlist. Choose a category such as Trending, This season, Airing now, or Upcoming.

![Discover in Cyberpunk with a featured title and a row of recommendations](screenshots/discover.jpg)

<table>
<tr><th>Mobile library · Spirited Garden</th><th>Appearance settings · Washi Paper</th></tr>
<tr>
<td width="33%" valign="top"><img src="screenshots/mobile.jpg" alt="Two-column phone layout with bottom navigation" width="100%"></td>
<td width="67%" valign="top"><img src="screenshots/appearance.jpg" alt="Theme preset, accent picker, background URL and live preview" width="100%"></td>
</tr>
</table>

The screenshots use a demonstration library with sample ratings and catalogue artwork from [AniList](https://anilist.co/). Your library starts empty. Click an image to inspect it at full size.

## Themes

Open **Appearance** in the sidebar or bottom navigation. Pick one of **20 presets**, preview it, then choose **Save appearance**. You can also set an accent colour and an optional background image URL. Settings stay in the current browser. A custom background needs a reachable image host.

| Style | Presets |
| --- | --- |
| Dark | Midnight Sakura, Crimson Night, Obsidian Gold, Void Eclipse |
| Light | Japanese Minimal, Pastel Dream, Washi Paper, Solar Commons |
| Nature | Koi Pond (A Silent Voice), Summer Sketchbook, Spirited Garden, Anemone Sunshine |
| Neon | Cyberpunk, Pixel Dusk, Neon Synthwave, Phosphor Terminal |
| Decorative | Haveli & Sarson, Aurora Glass, Brass & Steam, Festival Night |

## More ways to use the archive

- **Surprise me** picks a random title from your watchlist. **Favourites** keeps your picks together across watch statuses.
- Switch between **Grid** and **List**, sort by title or rating, or choose **My list order** to drag cards in the unfiltered collection. Use **Select** for bulk actions.
- Use **On hold** to pause a series or **Dropped** to keep a record of shows you stopped watching.
- Open **Library tools** to check upcoming episodes for titles you are watching, exclude genres from recommendations, or reset dismissed titles.
- Open **More** to look up missing genres, retry posters, or detect media types. Catalogue matches can be incomplete, so check details before relying on them.

## Back up and restore

**Browser recovery** runs automatically when the library changes. In **Library tools → Local recovery copies**, download a snapshot to inspect or import it. Clearing site data can erase both the library and these copies. Keep a separate file backup.

**Automatic JSON backup** is optional. Under **Library tools**, choose an automatic backup file outside the project. Use a new filename for the first backup. The app remembers the file in supported browsers and checks write access on reopening. If prompted, choose **Allow updates**. If the file changed elsewhere, compare the two copies before choosing a new destination.

**Manual export** creates a portable JSON copy. **Merge new titles** skips recognized duplicates and preserves existing entries. **Restore entire library** replaces the collection after confirmation. Export first and check the title count afterward. Supported imports include Archive JSON, MyAnimeList XML, and AniList MediaListCollection JSON.

**Shared-folder sync** is a separate manual action. Use one device at a time and wait for your folder provider to finish syncing. Avoid using one file for both automatic backup and manual sync.

## Privacy and offline use

- The HTML includes the application and theme artwork. Library entries, personal ratings, notes, file permissions, and cached posters stay outside the source file.
- Browsing and editing saved entries work offline. Posters cache as you browse. New artwork, catalogue lookups, recommendations, and release dates need a connection.
- Online features can send titles, search terms, identifiers, and image requests to AniList, Kitsu, Tenrai, Jikan, image hosts, or the AllOrigins proxy. Some lookups run automatically for missing metadata. JSON backups include personal notes and poster URLs.
- The repository allowlist excludes exports, backups, and other unlisted files. Never paste real library data into the app source or force-add personal files.

## Development

Edit [index.html](index.html) directly. See the [code guide](CODE_GUIDE.md) for the storage model, main functions, and a regression checklist. Use a separate test browser profile so experiments cannot modify your personal library.
