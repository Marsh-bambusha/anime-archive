# Anime Archive for Android

## Android 1.4.0

Install the [signed APK](https://github.com/Marsh-bambusha/anime-archive/releases/download/v1.4.0/Anime-Archive-Android-1.4.0.apk) over the previous version to keep your on-device library. Avoid uninstalling or clearing app storage.

- Discover loads one AniList page at a time. Tap **Load more recommendations** to extend the grid. The minus icon on a poster marks it **Not interested** on this device for the current profile. Tap **Undo** to restore it. Search still finds hidden titles.
- Tap the heart on a library poster to toggle a favourite. Open the sort menu beside **+** for alphabetical or personal rating order. Unrated titles come last.
- Discover recommendations exclude known anime linked to saved titles, even with **Hide sequels** off. Direct searches can still find related entries. Relationship coverage depends on AniList.
- Completing a title fills the watched count. For an unknown total, Android checks the catalogue for aired episodes. Save again to update an older completed entry. A title without a catalogue ID may be looked up by name when saving.
- Scroll continuously in Library. Small phones show two posters per row. Larger screens fit three or more.
- Search Library by title or genre. Discover searches online after you pause typing. Tap the clear button to return to the grid.
- Tap **+** to enter an anime manually, or type a title and choose **Find details and cover**. Tap a result to review and save it. Discover excludes your saved titles and seasons. Use Library to find titles you already own.
- Tap a library title for its details, synopsis, catalogue links and season checklist. Choose **Edit anime** to change ratings, progress or notes.
- Swipe the Discover filters horizontally to select a genre. Switch between top rated and newest within the current results, or refresh to browse another batch. **Hide sequels** checks AniList for an anime prequel regardless of the title. Recommendation checks send public catalogue IDs to AniList and compare them with the library locally. Unverified entries stay hidden until you tap the retry notice or turn off the filter. Direct searches still show sequels.
- In the full-screen editor, scroll to the fields you need. **Save** stays at the top. Use the arrow to cancel.

## First run

- Android users can install the signed universal APK on Android 6 or later. Use a device with Google Play services for sign-in.
- In Library, choose Add for manual entry. Discover searches Tenrai with Jikan as a fallback. Tap a title to see details, then add it or edit progress, rating, status, favourite, notes and artwork. Stats includes episodes from imported seasons.
- Profile offers Google Drive sync, JSON import, export and accent colours. Imports skip matching titles. Android copies private JSON to the clipboard, so paste into a private document and clear the clipboard afterward.

## Data and privacy

Guest mode works without Google. Sign into the same account as the website to open its Drive collection. Check the sync status before choosing Copy guest library. Local and online collections remain separate until you copy. You can also import your own exported JSON directly. Never share backups as public issues or commits.

The app requests openid and drive.appdata, with no general Drive file permission. The browser and Android system handle Google authentication. Android uses Play services authorization and an app-only local socket. Android remembers a subject ID and asks Play services for access. Sign out to forget the session. Local SQLite records and recovery copies persist after logout, so use separate OS profiles on shared machines.

Changes queue locally and sync immediately when connected. While the app is running it checks for remote updates every 45 seconds. If a session expires, reconnect in Profile. If two devices edit the same title offline, a detected conflict preserves the incoming version and adds an offline copy of the local edit. A remote change takes priority over an overlapping local delete. Simultaneous writes without prior visibility use the website’s revision and writer ordering. Export backups before bulk edits. Device accent settings remain local.

## Source and packaging

Run from the repository root. The local development environment and SDKs live in the ignored .build folder. The website remains standalone. Main application code is in phone/src. MainActivity.kt is the narrow Android Google authorization adapter. No Google credentials or signing keys belong in source control.

Use Python 3.12 and PowerShell 7 on Windows. From the repository root, create an isolated environment.

~~~powershell
python -m venv .build/venv
./.build/venv/Scripts/Activate.ps1
python -m pip install "flet[all]==0.28.3" pyinstaller pillow
python phone/test_archive.py
python phone/src/main.py
~~~


### Android signing and packaging

Install Flutter 3.29.2, JDK 17 and Android SDK platform 35 with Build Tools 35.0.0. Put flutter on PATH and set JAVA_HOME and ANDROID_HOME. In phone, run `flet build apk` to generate the Flutter template and site packages. The preliminary APK lacks the Google adapter. Return to the repository root and run `./phone/android.ps1` to package the final APK with the adapter. Use the generated template for Flet 0.28.3.

Supply an absolute private keystore path in AA_KEYSTORE and its password in AA_PASS from private storage. Use a single signing key with the same key and store password. Keep the keystore for future upgrades. Independent builds need their own Android client matching the package and signing fingerprint in the same Google project as their website. Enable the Drive API.

The native apps currently focus on collection management. The website remains available for advanced discovery, detailed season editing and appearance controls. The apps do not run a background service when closed.
