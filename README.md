# Anime Archive

A personal anime library that runs in a single HTML file. Track episodes and seasons, rate shows, and find something to watch next. Each browser profile starts with an empty library. No account, build step, or server is required.

## Start in a browser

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
