$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
Set-Location $root
if(!$env:ANDROID_HOME -or !$env:JAVA_HOME){throw "Set ANDROID_HOME and JAVA_HOME first"}
if(!$env:AA_KEYSTORE -or !$env:AA_PASS){throw "Supply AA_KEYSTORE and AA_PASS from private storage"}
$project="$root\phone\build\flutter"
$dest="$project\android\app\src\main"
Copy-Item phone/MainActivity.kt "$dest\kotlin\io\github\marshbambusha\anime_archive\MainActivity.kt" -Force
$gradle="$project\android\app\build.gradle"
$g=(Get-Content $gradle -Raw).Replace('dependencies {}','dependencies { implementation "com.google.android.gms:play-services-auth:21.3.0" }').Replace('minSdkVersion flutter.minSdkVersion','minSdkVersion 23').Replace('signingConfig signingConfigs.debug','signingConfig null')
Set-Content $gradle $g -NoNewline
$m=Get-Content "$dest\AndroidManifest.xml" -Raw
if($m -notmatch 'allowBackup'){$m=$m.Replace('<application','<application android:allowBackup="false"')}
Set-Content "$dest\AndroidManifest.xml" $m -NoNewline
if(Test-Path "$project/linux"){Rename-Item -LiteralPath "$project/linux" -NewName unused_linux}
if(Test-Path "$project/windows"){Rename-Item -LiteralPath "$project/windows" -NewName unused_windows}
New-Item -Type Directory -Force dist|Out-Null
python phone/assets.py
if($LASTEXITCODE){throw "Assets failed"}
$env:SERIOUS_PYTHON_SITE_PACKAGES="$root\phone\build\site-packages"
Set-Location $project
# Release builds exclude dev-only plugins, but the registrant calls the splash plugin.
$spec=Join-Path $project 'pubspec.yaml'
$yaml=(Get-Content $spec -Raw).Replace("`r`n","`n")
if($yaml -match '(?m)^  flutter_native_splash: [^\r\n]+'){
    $plugin=$Matches[0]
    $yaml=$yaml.Replace($plugin+"`n",'').Insert("dependencies:".Length,"`n$plugin")
    Set-Content $spec $yaml -NoNewline
}
flutter pub get --offline
if($LASTEXITCODE -or !(Test-Path 'android/app/src/main/java/io/flutter/plugins/GeneratedPluginRegistrant.java')){throw "Plugin registration failed"}
flutter build apk --build-name=1.2.1 --build-number=4 --release --no-pub --target-platform android-arm,android-arm64,android-x64
if($LASTEXITCODE){throw "Flutter build failed"}
$unsigned=(Get-ChildItem build/app/outputs/apk/release/*unsigned.apk|Select-Object -First 1).FullName
if(!$unsigned){throw 'Missing unsigned APK'}
# Flutter can reuse the previous Python bundle when only the app sources changed.
$embedded='assets/flutter_assets/app'
$staging=Join-Path $project 'build/python-release'
New-Item -ItemType Directory -Force "$staging/$embedded"|Out-Null
Copy-Item app/app.zip,app/app.zip.hash "$staging/$embedded" -Force
$bundle="$staging/bundle.apk"
Copy-Item $unsigned $bundle -Force
& "$env:JAVA_HOME/bin/jar.exe" uf $bundle -C $staging assets
if($LASTEXITCODE){throw 'Bundling Python sources failed'}
$aligned="$staging/aligned.apk"
& "$env:ANDROID_HOME/build-tools/35.0.0/zipalign.exe" -P 16 -f 4 $bundle $aligned
if($LASTEXITCODE){throw 'APK alignment failed'}
python -c "import zipfile,sys; from pathlib import Path; z=zipfile.ZipFile(sys.argv[1]); assert all(z.read('$embedded/'+n)==Path('app',n).read_bytes() for n in ('app.zip','app.zip.hash'))" $aligned
if($LASTEXITCODE){throw 'Python bundle verification failed'}
$unsigned=$aligned
$signer="$env:ANDROID_HOME/build-tools/35.0.0/apksigner.bat"
& $signer sign --ks "$env:AA_KEYSTORE" --ks-pass env:AA_PASS --out "$root/dist/Anime-Archive.apk" $unsigned
if($LASTEXITCODE){throw 'Signing failed'}
& $signer verify --print-certs "$root/dist/Anime-Archive.apk"
