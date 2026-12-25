# Anime Archive for Windows and Android

## First run

- Windows x64 users can extract the entire portable ZIP and open AnimeArchive.exe. Keep the adjacent _internal directory. No Python installation is required.
- Android users can install the signed universal APK on Android 6 or later. Use a device with Google Play services for sign-in.
- In Library, choose Add for manual entry. Discover searches Tenrai with Jikan as a fallback. Tap a title to add it or edit progress, rating, status, favourite, notes and artwork. Stats includes episodes from imported seasons.
- Profile offers Google Drive sync, JSON import, export and accent colours. Imports skip matching titles. Windows saves JSON to a file. Android copies private JSON to the clipboard, so paste into a private document and clear the clipboard afterward.

## Data and privacy

Guest mode works without Google. Sign into the same account as the website to open its Drive collection. Check the sync status before choosing Copy guest library. Local and online collections remain separate until you copy. You can also import your own exported JSON directly. Never share backups as public issues or commits.

The app requests openid and drive.appdata, with no general Drive file permission. The browser and Android system handle Google authentication. Windows uses a loopback callback with PKCE. Android uses Play services authorization and an app-only local socket. Android remembers a subject ID and asks Play services for access. Windows protects a remembered refresh credential with Windows DPAPI when provided. Sign out to forget the session. Local SQLite records and recovery copies persist after logout, so use separate OS profiles on shared machines.

Changes queue locally and sync immediately when connected. While the app is running it checks for remote updates every 45 seconds. If a session expires, reconnect in Profile. If two devices edit the same title offline, a detected conflict preserves the incoming version and adds an offline copy of the local edit. A remote change takes priority over an overlapping local delete. Simultaneous writes without prior visibility use the website’s revision and writer ordering. Export backups before bulk edits. Device accent settings remain local.

## Source and packaging

Run from the repository root. The local development environment and SDKs live in the ignored .build folder. The website remains standalone. Main application code is in native/src. MainActivity.kt is the narrow Android Google authorization adapter. No Google credentials or signing keys belong in source control.

Use Python 3.12 and PowerShell 7 on Windows. From the repository root, create an isolated environment.

~~~powershell
python -m venv .build/venv
./.build/venv/Scripts/Activate.ps1
python -m pip install "flet[all]==0.28.3" pyinstaller pillow
python native/test_archive.py
python native/src/main.py
~~~

Run `./native/windows.ps1` for the portable Windows build. It replaces the generated dist/AnimeArchive folder and ZIP. Keep personal files out of those paths.

### Android signing and packaging

Install Flutter 3.29.2, JDK 17 and Android SDK platform 35 with Build Tools 35.0.0. Put flutter on PATH and set JAVA_HOME and ANDROID_HOME. In native, run `flet build apk` to generate the Flutter template and site packages. The preliminary APK lacks the Google adapter. Return to the repository root and run `./native/android.ps1` to package the final APK with the adapter. Use the generated template for Flet 0.28.3.

Supply an absolute private keystore path in AA_KEYSTORE and its password in AA_PASS from private storage. Use a single signing key with the same key and store password. Keep the keystore for future upgrades. Independent builds need their own Android client matching the package and signing fingerprint, plus a desktop OAuth client in the same Google project as their website. Enable the Drive API. Set the desktop client ID in src/identity.py. If required, supply ANIME_ARCHIVE_DESKTOP_SECRET privately at runtime. Keep credentials out of source and release files.

The native apps currently focus on collection management. The website remains available for advanced discovery, detailed season editing and appearance controls. The apps do not run a background service when closed.
