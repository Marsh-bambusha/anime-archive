# Anime Archive for Windows

Install the x64 setup from GitHub Releases. It creates Desktop and Start menu shortcuts for the current user. Right-click the app in Start to pin it. Microsoft Edge WebView2 Runtime is required.

## Connect a library

On the website, check that the account panel reports **Synced**. Browser guest titles stay in that browser until you explicitly copy them into your account. Export a JSON backup first.

Choose **Sign in** in the Windows app. Enter the code from that window on the Anime Archive pairing page in your browser. Only do this on the same computer when you started the request. Allow the Google pop-up and local network access if prompted. Select the same Google account, then check the count next to **Synced** in the app. The code expires after three minutes. Restart sign-in for a new code if necessary.

The app uses the same Drive app folder and merge logic as the site. With **Stay signed in** enabled, Windows Credential Manager stores the temporary token and pairing key. The paired browser stores a matching key and account ID. On expiry the app opens that browser to renew access automatically. Clearing browser data, changing browsers or revoking access can require pairing again. Sign out in Windows to delete the Windows credential. Leave the option unchecked on shared PCs. Pending edits remain in the local WebView profile. Old Python and browser guest libraries are separate. Use JSON export and import to bring guest titles over. Keep backups before uninstalling or clearing local data.

## Build from the repository root

Use Rust stable with the x86_64-pc-windows-gnu toolchain, MinGW-w64 GCC and NSIS 3.11. The Tauri frontend is embedded from website. Keep that folder free of personal files. The root index.html is a deployment copy for the existing Pages URL.

~~~powershell
Copy-Item website/index.html index.html
$env:CARGO_TARGET_DIR = "$PWD/.build/target"
cargo test --locked --release --manifest-path windows/Cargo.toml
cargo build --locked --release --manifest-path windows/Cargo.toml
New-Item -Force -ItemType Directory dist
makensis "/DAPP_DIR=$env:CARGO_TARGET_DIR\release" windows/setup.nsi
~~~

Run python windows/test_sync.py with Playwright and Edge installed. This uses an isolated browser with simulated authorization and Drive responses. Live testing requires a Google account. Check that a rating made in the app appears on the site and vice versa. The deployed pairing page requires the website OAuth origin and client. Forks must update the origin in Rust, the web client in both HTML pages and the website callback.

## Verify GitHub language statistics

Run `python windows/check_languages.py` from the repository root with GitHub CLI installed. The check compares the committed Rust source sizes with GitHub’s language API on the same revision. GitHub [refreshes the report asynchronously](https://github.com/github-linguist/linguist/blob/main/docs/how-linguist-works.md#how-linguist-works-on-githubcom). A mismatch just after a push can mean the report is still cached.

The Windows application starts in [src/main.rs](src/main.rs). [build.rs](build.rs) runs Tauri’s build helper. Only Rust source files count toward the Rust total.
