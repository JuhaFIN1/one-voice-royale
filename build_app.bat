@echo off
REM ============================================================
REM  One Voice Royale â€” Full build: PyInstaller + Windows Installer
REM
REM  Output: installer_output\One_Voice_Royale_Setup_%VERSION%.exe
REM ============================================================

set NAME=One Voice Royale
set SCRIPT=ai_voice_app.py
set VENV_PYTHON=.venv\Scripts\python.exe
set VERSION=1.3.124
set ISCC="C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
set INNO_INSTALLER_URL=https://files.jrsoftware.org/is/6/innosetup-6.3.3.exe
set INNO_TEMP=%TEMP%\innosetup_installer.exe

echo ============================================================
echo  Step 1/3 â€” PyInstaller
echo ============================================================

REM Use venv python if available, else system python
if exist "%VENV_PYTHON%" (
    set PYTHON=%VENV_PYTHON%
) else (
    set PYTHON=python
)

echo Using Python: %PYTHON%
echo.

REM Varmista riippuvuudet build-Pythoniin (puuttuva pyttsx3/soco kaataa exen kaynnistyksessa)
%PYTHON% -m pip install --disable-pip-version-check -q -r requirements.txt pyinstaller faster-whisper
if errorlevel 1 (
    echo *** pip install -r requirements.txt FAILED ***
    if not defined BT_BUILD pause
    exit /b 1
)
%PYTHON% -c "import PyQt6, requests, dotenv, sounddevice, numpy, scipy, openai, pyttsx3, pyttsx3.drivers.sapi5, comtypes.stream, edge_tts, deep_translator, stftpitchshift, soco, xmltodict, keyboard, faster_whisper, ctranslate2"
if errorlevel 1 (
    echo *** Pakollinen moduuli puuttuu build-Pythonista ***
    if not defined BT_BUILD pause
    exit /b 1
)

%PYTHON% make_version_info.py %VERSION% version_info.txt
if errorlevel 1 (
    echo *** version_info.txt FAILED ***
    if not defined BT_BUILD pause
    exit /b 1
)

%PYTHON% -m PyInstaller ^
    --noconsole ^
    --onedir ^
    --name "%NAME%" ^
    --icon "iconimage.ico" ^
    --version-file "version_info.txt" ^
    --runtime-hook "rthook_no_simplejson.py" ^
    --exclude-module simplejson ^
    --add-data "juhalempiainensoftware.png;." ^
    --add-data "iconimage.ico;." ^
    --hidden-import scipy.signal ^
    --hidden-import stftpitchshift ^
    --hidden-import pyttsx3.drivers ^
    --hidden-import pyttsx3.drivers.sapi5 ^
    --hidden-import comtypes.stream ^
    --collect-all edge_tts ^
    --collect-all sounddevice ^
    --collect-all certifi ^
    --collect-all duckduckgo_search ^
    --collect-all faster_whisper ^
    --collect-all ctranslate2 ^
    --collect-all soco ^
    --collect-all ifaddr ^
    --hidden-import xmltodict ^
    --noconfirm ^
    %SCRIPT%

if errorlevel 1 (
    echo.
    echo *** PyInstaller FAILED â€” check errors above ***
    if not defined BT_BUILD pause
    exit /b 1
)

echo.
echo PyInstaller build complete.

REM Savutesti: kaynnista valmis exe testitilassa (tuo kriittiset moduulit ja lopettaa).
REM Estaa julkaisemasta exea, joka kaatuu kaynnistyksessa.
echo Smoke test: dist\%NAME%\%NAME%.exe
if exist "%TEMP%\ovr_smoke.txt" del "%TEMP%\ovr_smoke.txt"
set OVR_SMOKE_TEST=1
set OVR_SMOKE_OUT=%TEMP%\ovr_smoke.txt
powershell -NoProfile -Command "$p = Start-Process -FilePath 'dist\%NAME%\%NAME%.exe' -PassThru -WindowStyle Hidden; $null = $p.Handle; if (-not $p.WaitForExit(180000)) { Stop-Process -Id $p.Id -Force; exit 2 }; exit $p.ExitCode"
set SMOKE_RC=%errorlevel%
set OVR_SMOKE_TEST=
set OVR_SMOKE_OUT=
if exist "%TEMP%\ovr_smoke.txt" (
    type "%TEMP%\ovr_smoke.txt"
    del "%TEMP%\ovr_smoke.txt"
)
if not "%SMOKE_RC%"=="0" (
    echo *** Smoke test FAILED: exe ei kaynnisty ^(rc=%SMOKE_RC%^) ***
    if not defined BT_BUILD pause
    exit /b 1
)
echo Smoke test OK.

REM ============================================================
echo.
echo ============================================================
echo  Step 2/4 â€” Stream Deck Plugin Package
echo ============================================================

echo Building Stream Deck plugin...
powershell -NoProfile -Command ^
    "Compress-Archive -Path 'streamdeck-plugin\com.onevoiceroyale.sdPlugin' -DestinationPath 'streamdeck-plugin\_tmp.zip' -Force; Rename-Item 'streamdeck-plugin\_tmp.zip' 'com.onevoiceroyale.streamDeckPlugin'"

if not exist "streamdeck-plugin\com.onevoiceroyale.streamDeckPlugin" (
    echo.
    echo *** Stream Deck plugin build FAILED ***
    if not defined BT_BUILD pause
    exit /b 1
)
echo Stream Deck plugin built.

REM ============================================================
echo.
echo ============================================================
echo  Step 3/4 â€” Inno Setup (Windows Installer)
echo ============================================================

REM Check for Inno Setup; download and install if missing
if not exist %ISCC% (
    echo Inno Setup not found. Downloading...
    powershell -NoProfile -Command ^
        "Invoke-WebRequest -Uri '%INNO_INSTALLER_URL%' -OutFile '%INNO_TEMP%'" 2>nul
    if not exist "%INNO_TEMP%" (
        echo Download failed. Install Inno Setup manually from https://jrsoftware.org/isdl.php
        if not defined BT_BUILD pause
        exit /b 1
    )
    echo Installing Inno Setup silently...
    "%INNO_TEMP%" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
    del "%INNO_TEMP%"
    if not exist %ISCC% (
        echo Inno Setup install failed. Install it manually and re-run.
        if not defined BT_BUILD pause
        exit /b 1
    )
    echo Inno Setup installed.
)

echo Building installer...
if not exist installer_output mkdir installer_output

%ISCC% installer.iss

if errorlevel 1 (
    echo.
    echo *** Installer build FAILED â€” check errors above ***
    if not defined BT_BUILD pause
    exit /b 1
)

REM ============================================================
echo.
echo ============================================================
echo  Step 4/4 â€” Code Signing
echo ============================================================

set SIGNTOOL="C:\Program Files (x86)\Windows Kits\10\bin\10.0.26100.0\x64\signtool.exe"
set INSTALLER=installer_output\One_Voice_Royale_Setup_%VERSION%.exe

REM Load signing variables from .env if present
if exist .env (
    for /f "usebackq tokens=1,2 delims==" %%A in (".env") do (
        if "%%A"=="SIGN_CERT_PATH"     set SIGN_CERT_PATH=%%B
        if "%%A"=="SIGN_CERT_PASSWORD" set SIGN_CERT_PASSWORD=%%B
    )
)

if not defined SIGN_CERT_PATH (
    echo Skipping signing â€” SIGN_CERT_PATH not set in .env
    goto done
)
if not exist "%SIGN_CERT_PATH%" (
    echo Skipping signing â€” cert not found: %SIGN_CERT_PATH%
    goto done
)

echo Signing: %INSTALLER%
%SIGNTOOL% sign /f "%SIGN_CERT_PATH%" /p "%SIGN_CERT_PASSWORD%" /td sha256 /fd sha256 "%INSTALLER%"

if errorlevel 1 (
    echo *** Signing FAILED â€” check cert path and password in .env ***
    if not defined BT_BUILD pause
    exit /b 1
)
echo Signing complete.

REM ============================================================
:done
echo.
echo ============================================================
echo  Step 4/4 â€” Done!
echo.
echo  Installer: %INSTALLER%
echo.
echo  Distribute that single file.
echo  Users run it and follow the wizard.
echo  After install they must add their OPENAI_API_KEY
echo  to credentials.env in the installation folder.
echo ============================================================
if not defined BT_BUILD pause
