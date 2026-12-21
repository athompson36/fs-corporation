; FS-Corporation Windows x64 Setup Script (NSIS 3 Modern UI 2)
; Built reproducibly on macOS/Linux/Windows via makensis.

Unicode True
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "WinMessages.nsh"

!ifndef APP_VERSION
  !define APP_VERSION "0.3.92"
!endif
!ifndef STAGE_DIR
  !error "STAGE_DIR must be defined via -DSTAGE_DIR=..."
!endif
!ifndef ART_DIR
  !error "ART_DIR must be defined via -DART_DIR=..."
!endif
!ifndef OUT_FILE
  !error "OUT_FILE must be defined via -DOUT_FILE=..."
!endif

!define APP_NAME "FS-Corporation"
!define APP_PUBLISHER "FS-Corporation"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"

Name "${APP_NAME} ${APP_VERSION}"
OutFile "${OUT_FILE}"
InstallDir "$LOCALAPPDATA\Programs\${APP_NAME}"
InstallDirRegKey HKCU "${UNINST_KEY}" "InstallLocation"
RequestExecutionLevel user
SetCompressor /SOLID lzma
SetCompressorDictSize 32

; Modern UI 2 branding
!define MUI_ABORTWARNING
!define MUI_ICON "${ART_DIR}/FS-Corporation.ico"
!define MUI_UNICON "${ART_DIR}/FS-Corporation.ico"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "${ART_DIR}/nsis-header.bmp"
!define MUI_WELCOMEFINISHPAGE_BITMAP "${ART_DIR}/nsis-wizard.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "${ART_DIR}/nsis-wizard.bmp"

!define MUI_WELCOMEPAGE_TITLE "Welcome to ${APP_NAME} ${APP_VERSION}"
!define MUI_WELCOMEPAGE_TEXT "This wizard installs the self-contained ${APP_NAME} local control plane and Interactive Corporate Headquarters World on Windows 64-bit.$\r$\n$\r$\nNo separate Python installation is required. Your company database and owner recovery token are stored safely inside %LOCALAPPDATA%\FS-Corporation."

!define MUI_FINISHPAGE_TITLE "${APP_NAME} Installed"
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_FUNCTION LaunchApp
!define MUI_FINISHPAGE_RUN_TEXT "Launch ${APP_NAME} now"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\README-Windows.txt"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "View Quick Start Notes"

; Pages
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${STAGE_DIR}/LICENSE.txt"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"

Section "${APP_NAME} Core (Required)" SecCore
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "${STAGE_DIR}/*"

  ; Start Menu shortcuts
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" \
    "$SYSDIR\wscript.exe" '"$INSTDIR\Launch-FS-Corporation.vbs"' \
    "$INSTDIR\FS-Corporation.ico" 0
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\API Manager.lnk" \
    "$SYSDIR\wscript.exe" '"$INSTDIR\Launch-API-Manager.vbs"' \
    "$INSTDIR\API-Manager.ico" 0
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME} CLI.lnk" \
    "$SYSDIR\cmd.exe" '/K "set PATH=$INSTDIR;%PATH% && fs-corporation doctor"' \
    "$INSTDIR\FS-Corporation.ico" 0
  CreateShortcut "$SMPROGRAMS\${APP_NAME}\Uninstall ${APP_NAME}.lnk" \
    "$INSTDIR\Uninstall.exe" "" "$INSTDIR\FS-Corporation.ico" 0

  ; Write uninstaller + Add/Remove Programs metadata
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0

  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "${APP_PUBLISHER}"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\FS-Corporation.ico"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "EstimatedSize" "$0"
SectionEnd

Section "Desktop Shortcut" SecDesktop
  CreateShortcut "$DESKTOP\${APP_NAME}.lnk" \
    "$SYSDIR\wscript.exe" '"$INSTDIR\Launch-FS-Corporation.vbs"' \
    "$INSTDIR\FS-Corporation.ico" 0
  CreateShortcut "$DESKTOP\API Manager.lnk" \
    "$SYSDIR\wscript.exe" '"$INSTDIR\Launch-API-Manager.vbs"' \
    "$INSTDIR\API-Manager.ico" 0
SectionEnd

Section "Add fs-corporation CLI to User PATH" SecPath
  ReadRegStr $1 HKCU "Environment" "Path"
  StrCmp $1 "" 0 +3
    WriteRegExpandStr HKCU "Environment" "Path" "$INSTDIR"
    Goto done_path
  ; Avoid duplicating $INSTDIR
  Push $1
  Push "$INSTDIR"
  Call StrContains
  Pop $2
  StrCmp $2 "" 0 done_path
  WriteRegExpandStr HKCU "Environment" "Path" "$1;$INSTDIR"
  done_path:
  SendMessage ${HWND_BROADCAST} ${WM_WININICHANGE} 0 "STR:Environment" /TIMEOUT=2000
SectionEnd

Function LaunchApp
  ExecShell "open" "$INSTDIR\Launch-FS-Corporation.vbs"
FunctionEnd

Function StrContains
  Exch $R1 ; needle
  Exch 1
  Exch $R2 ; haystack
  Push $R3
  Push $R4
  Push $R5
  StrLen $R3 $R1
  StrCpy $R4 0
  loop:
    StrCpy $R5 $R2 $R3 $R4
    StrCmp $R5 $R1 found
    StrCmp $R5 "" notfound
    IntOp $R4 $R4 + 1
    Goto loop
  found:
    StrCpy $R1 $R5
    Goto done
  notfound:
    StrCpy $R1 ""
  done:
    Pop $R5
    Pop $R4
    Pop $R3
    Pop $R2
    Exch $R1
FunctionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecCore} "Self-contained Python 3.12 runtime, FS-Corporation control service, Interactive HQ World, and Start Menu shortcuts."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecDesktop} "Create a Desktop shortcut to launch FS-Corporation."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecPath} "Add the installation folder to your user PATH so 'fs-corporation' works from PowerShell and Command Prompt."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
  ; Remove shortcuts and installed program files (preserves %LOCALAPPDATA%\FS-Corporation user data)
  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$DESKTOP\API Manager.lnk"
  Delete "$DESKTOP\${APP_NAME} API Manager.lnk"
  RMDir /r "$SMPROGRAMS\${APP_NAME}"
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\python"
  Delete "$INSTDIR\Launch-FS-Corporation.vbs"
  Delete "$INSTDIR\Launch-API-Manager.vbs"
  Delete "$INSTDIR\fs-corporation.cmd"
  Delete "$INSTDIR\fs-corporation-api-manager.cmd"
  Delete "$INSTDIR\FS-Corporation.ico"
  Delete "$INSTDIR\API-Manager.ico"
  Delete "$INSTDIR\README-Windows.txt"
  Delete "$INSTDIR\LICENSE.txt"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${UNINST_KEY}"
SectionEnd
