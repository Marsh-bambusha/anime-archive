$ErrorActionPreference='Stop'
$root=(Resolve-Path "$PSScriptRoot/..").Path
Set-Location $root
python native/assets.py
if($LASTEXITCODE){throw "Icon generation failed"}
python -m PyInstaller --noconfirm --windowed --onedir --name AnimeArchive --icon "$root/native/archive.ico" --workpath .build/windows --specpath .build --distpath dist --collect-all flet_desktop --exclude-module flet_web --exclude-module flet_cli --collect-all certifi --hidden-import flet_desktop native/src/main.py
if($LASTEXITCODE -ne 0){throw "Windows packaging failed"}
Compress-Archive -Path dist/AnimeArchive -DestinationPath dist/Anime-Archive-Windows.zip -Force
