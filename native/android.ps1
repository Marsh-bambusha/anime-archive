$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
Set-Location $root
if(!$env:ANDROID_HOME -or !$env:JAVA_HOME){throw "Set ANDROID_HOME and JAVA_HOME first"}
if(!$env:AA_KEYSTORE -or !$env:AA_PASS){throw "Supply AA_KEYSTORE and AA_PASS from private storage"}
$project="$root\native\build\flutter"
$dest="$project\android\app\src\main"
Copy-Item native/MainActivity.kt "$dest\kotlin\io\github\marshbambusha\anime_archive\MainActivity.kt" -Force
$gradle="$project\android\app\build.gradle"
$g=(Get-Content $gradle -Raw).Replace('dependencies {}','dependencies { implementation "com.google.android.gms:play-services-auth:21.3.0" }').Replace('minSdkVersion flutter.minSdkVersion','minSdkVersion 23').Replace('signingConfig signingConfigs.debug','signingConfig null')
Set-Content $gradle $g -NoNewline
$m=Get-Content "$dest\AndroidManifest.xml" -Raw
if($m -notmatch 'allowBackup'){$m=$m.Replace('<application','<application android:allowBackup="false"')}
Set-Content "$dest\AndroidManifest.xml" $m -NoNewline
if(Test-Path "$project/windows"){Rename-Item -LiteralPath "$project/windows" -NewName unused_windows}
New-Item -Type Directory -Force dist|Out-Null
python native/assets.py
if($LASTEXITCODE){throw "Assets failed"}
$env:SERIOUS_PYTHON_SITE_PACKAGES="$root\native\build\site-packages"
Set-Location $project
flutter pub get --offline
if($LASTEXITCODE -or !(Test-Path 'android/app/src/main/java/io/flutter/plugins/GeneratedPluginRegistrant.java')){throw "Plugin registration failed"}
flutter build apk --release --no-pub --target-platform android-arm,android-arm64,android-x64
if($LASTEXITCODE){throw "Flutter build failed"}
$unsigned=(Get-ChildItem build/app/outputs/apk/release/*unsigned.apk|Select-Object -First 1).FullName
if(!$unsigned){throw 'Missing unsigned APK'}
$signer="$env:ANDROID_HOME/build-tools/35.0.0/apksigner.bat"
& $signer sign --ks "$env:AA_KEYSTORE" --ks-pass env:AA_PASS --out "$root/dist/Anime-Archive.apk" $unsigned
if($LASTEXITCODE){throw 'Signing failed'}
& $signer verify --print-certs "$root/dist/Anime-Archive.apk"
