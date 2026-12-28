Unicode true
Name "Anime Archive"
OutFile "..\dist\Anime-Archive-2.2.0-x64-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\Anime Archive"
RequestExecutionLevel user
Icon "icon.ico"
UninstallIcon "icon.ico"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\AnimeArchiveTauri"
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section
  SetOutPath "$INSTDIR"
  File "/oname=Anime Archive.exe" "${APP_DIR}\anime-archive.exe"
  File "${APP_DIR}\WebView2Loader.dll"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$SMPROGRAMS\Anime Archive.lnk" "$INSTDIR\Anime Archive.exe"
  CreateShortcut "$DESKTOP\Anime Archive.lnk" "$INSTDIR\Anime Archive.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "Anime Archive"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "2.2.0"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\Anime Archive.exe"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  Delete "$DESKTOP\Anime Archive.lnk"
  Delete "$SMPROGRAMS\Anime Archive.lnk"
  Delete "$INSTDIR\Anime Archive.exe"
  Delete "$INSTDIR\Uninstall.exe"
  Delete "$INSTDIR\WebView2Loader.dll"
  DeleteRegKey HKCU "${KEY}"
  RMDir "$INSTDIR"
SectionEnd


