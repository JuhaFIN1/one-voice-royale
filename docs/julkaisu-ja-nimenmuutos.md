# Julkaisu, versiot ja nimenmuutos

Huom: globaali sääntö 2026-12-16: build-tuloksia EI viedä CT 117:n levylle (`/srv/builds`); tulokset jäävät koneelle ja julkaistaan koneelta GitHub-releaseksi. Alla olevat `/srv/builds`-polut ovat vanhentuneita (v1.3.121:stä alkaen tulos GitHub-releaseen). Ajokomennot: CLAUDE.md kohta Julkaisu.

## Nimenmuutos: Voice Royale → One Voice Royale (v1.3.92)

Sovellus nimettiin uudelleen "Voice Royale" → "One Voice Royale" (repo: `voice-royale` → `one-voice-royale`). Jo asennetuille käyttäjille päivitys hoitaa migraation automaattisesti:

- `get_base_path()` kopioi `%APPDATA%\Voice Royale` → `%APPDATA%\One Voice Royale` ensimmäisellä käynnistyksellä jos uutta kansiota ei vielä ole
- `_get_autostart_state()` migroi vanhan `Voice Royale`-nimisen autostart-rekisteriavaimen uudeksi `One Voice Royale`-avaimeksi lukuhetkellä
- `installer.iss`: `[InstallDelete]` siivoaa vanhan `Voice Royale.exe`:n, `AppId`-GUID pysyy samana jotta Inno Setup tunnistaa päivityksen (ei uutta rinnakkaista asennusta)
- Fedora RPM: `one-voice-royale.spec` sisältää `Obsoletes`/`Provides voice-royale` jotta `dnf` päivittää paikalleen

## Releases

**GitHub Actionsissa EI ajeta buildeja (Juha 2026-11-30).** Buildit ja julkaisupaketit tehdään Juhan omalla koneella, Windowsilla tai Macilla; älä pushaa `v*`-tagia (se käynnistäisi `.github/workflows/release.yml`:n) äläkä ehdota Actions-buildia.
- Windows: PyInstaller → Inno Setup → signtool (`build_app.bat`) → `installer_output\`
- macOS: PyInstaller → DMG → ad-hoc sign (Macilla)
- Palvelimelta: `bt-remote run build-one-voice-royale juhapp25` (Windows, tulos `/srv/builds/one-voice-royale/build/`), `bt-remote run install-one-voice-royale juhapp25` (hiljainen asennus; asentuu vanhaan kansioon `C:\Program Files (x86)\AI Voice Router\`), `bt-remote run build-one-voice-royale-mac macbook` (`tools/build_macos.sh`, arm64-DMG, tulos `/srv/builds/one-voice-royale-mac/build/`; kone annettava). Intel-DMG puuttuu. Pitkä ajo: ohjaa lokiin taustalle (foreground-raja 600 s). Manifestit hallitsee bluexdev-term-sessio.
- Julkaisussa päivitä versio KOLMEEN paikkaan käsin: `ai_voice_app.py` APP_VERSION, `installer.iss` (AppVersion + OutputBaseFilename), `build_app.bat` VERSION. `build_app.bat` ei pysähdy (`pause`) kun `BT_BUILD` on asetettu.
- Lähde haetaan palvelimen työkansiosta (ei gitistä), joten gitignorettu `bluexdev_secrets.py` tulee mukaan (SSO toimii; todettu 2026-11-30). Windows-asennin on allekirjoittamaton (varmenne ei ole koneella), Mac ad-hoc.
- `release.yml` on vanhentunut, ei käytössä.

## Code Signing

Self-signed cert kehityskäyttöön (ei luotettu SmartScreenissä).

- Paikallinen build: `build_app.bat` lukee `.env`:stä `SIGN_CERT_PATH` + `SIGN_CERT_PASSWORD`, ajaa signtool automaattisesti
- CI/GitHub Actions: secretit `SIGN_CERT_BASE64` + `SIGN_CERT_PASSWORD` GitHubin Settings → Secrets → Actions
- **Ei koskaan githubiin:** `.env`, `certs/`, `*.pfx`

