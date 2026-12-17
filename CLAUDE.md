# One Voice Royale — Claude Code context

## Projekti

Windows-työpöytäsovellus (PyQt6): mikrofoni → Whisper → käännös (Google/DeepL/OpenAI) → TTS.

```bat
python ai_voice_app.py          # kehitys
build_app.bat                   # PyInstaller + Inno Setup + signing → installer_output\
```

## Tiedostot

| Tiedosto | Kuvaus |
|---|---|
| `ai_voice_app.py` | Koko sovellus, ~5600 riviä |
| `credentials.env` | API-avaimet (OPENAI_API_KEY, ELEVEN_API_KEY, VOICE_ID) |
| `.env` | Signing-muuttujat (SIGN_CERT_PATH, SIGN_CERT_PASSWORD) — ei githubiin |
| `app_settings.json` | Käyttäjäasetukset |
| `speech_history.json` | Historia + suosikit |
| `build_app.bat` | PyInstaller + Inno Setup + signtool |
| `installer.iss` | Inno Setup -skripti |
| `certs/juha-signing.pfx` | Self-signed cert — ei githubiin |

## Arkkitehtuuri (ai_voice_app.py)

- `install_deps()` — automaattinen pip-asennus käynnistyksessä
- `LANGS`, `LANG_FLAG_CODES`, `EDGE_VOICES`, `_GOOGLE_LANG_MAP`, `_DEEPL_LANG_MAP` — kielidictit
- `create_flag_icon(country_code)` — lippuikonit
- `WakeListener` — wake-word kuuntelija (Porcupine tai Whisper VAD fallback)
- `App(QWidget)` — pääluokka koko UI:lla
- `SoundboardButton` — soundboard-nappi, `_edit_mode` on luokkatason flag
- `translate_text(text, lang, backend, deepl_key)` — käännös, backend default "Google (free)"
- `VoiceEffectProcessor` — real-time DSP, `set_monitor(device, enabled)` = Hear Myself
- `SetupWizard` — 4-vaiheinen: Welcome / API key / Enter key / VB-Cable / Devices
- `open_settings_dialog()` — 6-välilehtinen asetusikkuna (Käännös, Wake Word, Kielet, Pikavalinnat, Stream Deck, Asennukset)

## Aiheet (`docs/`, lue tarvittaessa)
- `docs/stream-deck.md`: Stream Deck HTTP API (port 17842, endpointit, action-nimet, thread-safety `queue.Queue`, CORS) ja plugin (manifest, CategoryIcon, asennus).
- `docs/julkaisu-ja-nimenmuutos.md`: julkaisuprosessi, versio kolmeen paikkaan, bt-remote build/install -työt, code signing, Voice Royale -> One Voice Royale -migraatio.
- `docs/auth-selaa-fi.md`: riippuvuusilmoitus (kesken), Telegram/authin avaimet, Louhi-liikennesääntö, pollausväli.
- `docs/arkisto-ennen-jakoa/`: vanha CLAUDE.md sellaisenaan.

**Stream Deck, lyhyesti:** `QTimer.singleShot(0, cb)` bg-threadista EI toimi PyQt6:ssa: käytä `queue.Queue` + QTimer-drain. Fetch POST ilman bodya/headereita (ei preflightia).

## Kriittiset säännöt

**Lippuikonit:** `create_flag_icon()` käyttää VAIN `fillRect` — ei `setBrush/drawEllipse`. PyQt6 strict-mode kaatuu muuten.

**Thread-safety:** Ei suoria widget-kutsuja bg-threadista — käytä signaaleja.

**Uuden kielen lisääminen:** Päivitä kaikki viisi paikkaa: `LANGS`, `LANG_FLAG_CODES`, `EDGE_VOICES`, `_GOOGLE_LANG_MAP`, `_DEEPL_LANG_MAP`, ja `create_flag_icon()` elif-ketju. Huom: Hebrew = `"iw"` Google-mapissa (ei `"he"`). Hindi/Hebrew/Croatian = `None` DeepL-mapissa (ei tueta).

**Soundboard:** `_sb_play_id` (int) counter estää concurrent play -kaatumisen. `SoundboardButton._edit_mode` on classmethod `set_edit_mode(bool)`.

## Tuetut kielet

28 built-in + käyttäjän omat (tallennetaan `app_settings.json` → `custom_languages`).

## Käyttäjäasetukset (app_settings.json)

`hotkey`, `wake_keyword`, `picovoice_access_key`, `default_target_lang`, `default_tts_backend`, `wake_command_seconds`, `translation_backend`, `deepl_api_key`, `custom_languages`, `voice_fx_output_device`, `voice_fx_monitor_device`, `voice_fx_hear_myself`.

## Kriittinen: Settings-ikkuna exe-tilassa

`_pkg_status()` asetusikkunan Asennukset-välilehdellä käyttää `sys.modules` frozen-tilassa (`getattr(sys, "frozen", False)`). ÄLÄ käytä `importlib.import_module` frozen-tilassa valinnaisten natiivi-kirjastojen (pvporcupine, pyrubberband) kanssa — ne voivat kaataa prosessin muulla kuin `ImportError`-poikkeuksella.

## Hear Myself — Voice FX -monitorointi

`VoiceEffectProcessor.set_monitor(device, enabled)` käynnistää/pysäyttää erillisen `_monitor_stream` OutputStream-virran. Prosessori kirjoittaa käsitellyn audion sekä FX-outputtiin (VB-Cable) että monitor-outputtiin (kuulokkeet) kun `_hear_myself=True`. Asetetaan myös `start()`:ssa jos `_monitor_device` on asetettu.

## Julkaisu (tarkemmin `docs/julkaisu-ja-nimenmuutos.md`)
- EI GitHub Actions -buildeja; älä pushaa `v*`-tagia (`release.yml` vanhentunut). Build-tulokset eivät CT 117:n levylle: build-työt julkaisevat asentimen koneelta projektin GitHub-releaseen ja install-työt hakevat sen sieltä.
- Julkaisu molemmille: `bt-remote run ship-one-voice-royale --all` (build+install Win ja Mac rinnakkain kun molemmat online, muuten se puoli joka on online). Erikseen: `build-/install-one-voice-royale` (Win, juhapp25), `build-/install-/ship-one-voice-royale-mac` (macbook, DMG -> /Applications, vanha talteen). Kestot n. Win build 4 min + install 45 s, Mac build 2 min + install 22 s; aja taustalle lokiin.
- Mac-asennuksen jälkeen sovellus ei välttämättä jää käyntiin (ad-hoc-allekirjoitus): Juha avaa kerran käsin ja hyväksyy luvat.
- Versio KOLMEEN paikkaan: `ai_voice_app.py` APP_VERSION, `installer.iss` (AppVersion + OutputBaseFilename), `build_app.bat` VERSION.
- **Windows-buildin suojat (`build_app.bat`), älä poista:** asentaa `requirements.txt`:n build-Pythoniin ja tarkistaa pakolliset importit; savutesti käynnistää valmiin exen `OVR_SMOKE_TEST=1`-tilassa (lohko `ai_voice_app.py`:n alussa) ja pysäyttää buildin ennen asenninta, jos import kaatuu. Uusi ylätason import -> lisää savutestin listaan (ja requirements-tarkistukseen). `rthook_no_simplejson.py` + `--exclude-module simplejson`: vajaa simplejson kaatoi `requests`in exessä (v1.3.123). Savutesti ei kata Qt-käynnistystä: Juha kokeilee.
- Kysy aina ennen julkaisua ("Julkaisenko?"), kerää korjaukset (muisti feedback_release_pace).
- Allekirjoitusvarmenne ja sen salasana eivät koskaan githubiin (ks. docs).

## Palvelin ja työpaikka
- Projekti on palvelimella `/srv/BluexDEV/one-voice-royale` (BluexDEV-kontti, Debian), GitHub `JuhaFIN1/one-voice-royale` (`main`). Käytä yhdestä paikasta kerrallaan; tarkista `git status` ja `bt-sessions` ennen isoja muutoksia. Lopettaessa commit (push vain luvalla).
- **Buildit, allekirjoitus ja testit äänilaitteilla ajetaan Juhan koneella (Windows/Mac), ei GitHub Actionsissa** (PyInstaller, Inno Setup, signtool, DMG): ei tällä palvelimella (6 GB RAM, hidas HDD). Täällä muokataan koodi ja dokumentit. Ei UAC-/asennusnappien klikkausta testeissä.
- Seuraamattomat `plan.md`, `project.md`, `ui_mockup.html`, `AUTH_INTEGRATION_*` pysyvät poissa gitistä (projektin oma sääntö); älä `git add -A`.
- `D:\BluexDEV`-polut vanhoissa dokumenteissa/kommenteissa ovat historiaa (vendoroidut SDK-tiedostot jätetty koskematta).

## Salaisuusholvi
- Salasanat, avaimet ja tokenit vain holvissa (`bt-secret`, projekti `one-voice-royale`); et koskaan näe etkä tulosta niitä. Käyttö: `bt-secret run one-voice-royale -- <komento>`; `bt-secret status one-voice-royale` näyttää vain nimet. Arvon asettaa vain Juha. Salaisuuksien tarkistuksessa raportoi vain tiedosto, tyyppi ja määrä.
- Salaisuusskannaus 2026-11-07: gitin historiassa ei ole koskaan ollut salaisuus-, varmenne- tai tunnustiedostoja (vain `credentials.env.example`); koodin osumat ovat viittauksia asetuksiin. Palvelimen levyllä on gitignorettuja salaisuustiedostoja (tunnus- ja ympäristötiedostot, `bluexdev_auth.json`, `bluexdev_secure.bin`, `certs/`, `app_settings.json`): älä lue tai tulosta. Holvi on luotu, avaimet tyhjiä.
- GitHub-salaisuudet release.yml:ssä: `BLUEXDEV_API_KEY`, `BLUEXDEV_APP_SECRET`, `SIGN_CERT_BASE64`, `SIGN_CERT_PASSWORD` (asetetaan GitHubissa, ei repossa).

## TEHTÄVÄT
- Riippuvuusilmoitus auth.selaa.fi:lle (PAKOLLINEN, kesken): ohje `docs/auth-selaa-fi.md`.
- Siirrä paikallisten salaisuustiedostojen arvot holviin Juhan kanssa (tunnus-/ympäristötiedostot, auth-tiedot, allekirjoitusvarmenteen salasana); ratkaise ensin varmennetiedoston sijainti (nyt vain `certs/`, ei varmuuskopiota).
- Päätös Juhalle: poistetaanko valmiit buildit `installer_output` (501 Mt) ja `dist-linux` (111 Mt) palvelimen HDD:ltä vai säilytetäänkö ne.
- v1.3.119:n RodeCaster-palautus on yhä vahvistamatta laitteella (muisti).

## Kirjautumisnappi
Nimi on LoginFI. Natiivi nappi `LoginFIButton` (ai_voice_app.py, QPainter, bluexdev-login.css v4 -ulkoasu: sininen kapseli, lukko + Suomen lipun risti, Login+FI, 48 px/370 px); ei QtSvg-riippuvuutta. Ei omia nappeja; käyttäjälle näkyvät tekstit "LoginFI" (BluexDEV vain yrityksen nimi). Ei verkkokutsuja napista; Louhi-säännöt ennallaan. Ulkoasun visuaalinen tarkistus Juhan koneella (palvelimella ei PyQt6:ta).

## auth.selaa.fi ja Louhi (tarkemmin `docs/auth-selaa-fi.md`)
- Ei omaa Telegram-lähetystä; kriittiset virheet/tietoturva vain `POST /api/v1/logs`.
- Automaattiset Louhi-kutsut max 1/vrk per palvelu, versio/lisenssi/tietoturva max 1/vko, porrastus `_bluex_sched_*`, ei taustapollausta, ei Louhi-testikutsuja (käytä `bt-louhi run --`).
