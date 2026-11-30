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

## Stream Deck HTTP API (ai_voice_app.py — sessio 8)

`StreamDeckHttpServer` käynnistyy aina appin mukana, **port 17842**.

| Endpoint | Kuvaus |
|---|---|
| `GET /health` | `{"ok": true}` |
| `GET /state` | JSON: recording, listening, language, fx_preset, tts_backend, soundboard_page, soundboard_pages[].slots[].{name,has_file,has_image,image_path} |
| `GET /actions` | Lista kaikista toiminnoista |
| `POST /action/{name}` | Suorita toiminto (no body, no Content-Type) |
| `GET /soundboard/image/{page}/{slot}` | `{"image": "data:image/png;base64,..."}` tai `{"image": null}` |

**Thread-safety — kriittinen:** `QTimer.singleShot(0, cb)` bg-threadista EI toimi PyQt6:ssa. Käytä `queue.Queue`:

```python
self._sd_action_queue = queue.Queue()
self._sd_action_timer = QTimer(self)           # 50ms — nopea nappivaste
self._sd_action_timer.timeout.connect(self._drain_sd_action_queue)
self._sd_action_timer.start(50)
self._sd_state_timer = QTimer(self)            # 1500ms — tila-pollaus
self._sd_state_timer.timeout.connect(self._refresh_sd_state)
self._sd_state_timer.start(1500)
```

`do_POST` laittaa action-nimen jonoon; `_drain_sd_action_queue()` kutsuu `_handle_sd_action_impl()` pääthreadissa.

**CORS:** POST ilman bodya/Content-Typea = simple request, ei OPTIONS-preflight. Älä lisää headereita fetchiin.

## Stream Deck Plugin (streamdeck-plugin/)

`streamdeck-plugin/com.onevoiceroyale.sdPlugin/` — virallinen Elgato-plugin.

- `manifest.json` — v1.2.7, **`CategoryIcon` vaaditaan SD 7.x:ssä** (puuttuva → "unable to install")
- `plugin.html` — HTML-pohjainen plugin (native WebSocket + fetch, ei Node.js); `CodePath: "plugin.html"`
- `propertyinspector/soundboard.html` — SD WebSocket API: `getSettings`/`setSettings`/`didReceiveSettings`, lataa nimimuuttujat `/state`-endpointista
- `propertyinspector/lang.html`, `propertyinspector/fx.html` — vastaavat
- `icons/plugin.png` (72×72), `icons/plugin@2x.png` (144×144)
- `build-plugin.bat` — pakkaa `.streamDeckPlugin`-tiedostoksi

**Asennus (manuaalinen):** pura zip → `%APPDATA%\Elgato\StreamDeck\Plugins\com.onevoiceroyale.sdPlugin\`

**Action-nimet** (POST /action/{name}):
`record_toggle`, `wake_listen_toggle`, `speak`, `stop_recording`, `settings`, `tts_toggle`,
`sb_page_next`, `sb_page_prev`, `lang_{language}`, `fx_{preset}`, `soundboard_{page}_{slot}`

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

## Code Signing

Self-signed cert kehityskäyttöön (ei luotettu SmartScreenissä).

- Paikallinen build: `build_app.bat` lukee `.env`:stä `SIGN_CERT_PATH` + `SIGN_CERT_PASSWORD`, ajaa signtool automaattisesti
- CI/GitHub Actions: secretit `SIGN_CERT_BASE64` + `SIGN_CERT_PASSWORD` GitHubin Settings → Secrets → Actions
- **Ei koskaan githubiin:** `.env`, `certs/`, `*.pfx`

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
- Siirrä paikallisten salaisuustiedostojen arvot holviin Juhan kanssa (tunnus-/ympäristötiedostot, auth-tiedot, allekirjoitusvarmenteen salasana); ratkaise ensin varmennetiedoston sijainti (nyt vain `certs/`, ei varmuuskopiota).
- Päätös Juhalle: poistetaanko valmiit buildit `installer_output` (501 Mt) ja `dist-linux` (111 Mt) palvelimen HDD:ltä vai säilytetäänkö ne.
- v1.3.119:n RodeCaster-palautus on yhä vahvistamatta laitteella (muisti).

## Raskaat buildit Juhan koneella (pakollinen)
- Raskasta buildia (npm run build, vite, cargo/tauri, gradle, docker) EI ajeta palvelimella. Aja itse: `bt-remote run build-<projekti>` (Win11 ensin, Mac varalla; loki livenä; tulos `/srv/builds/<projekti>/build`). Sama kuin deploy: Juha odottaa että osaat käyttää tätä itse.
- Jos projektille ei ole manifestia (`bt-build-manifest --list`): `SendMessage` bluexdev-term-sessiolle (nimi `ListAgents`:sta): "lisää build <projekti>: kansio .., tulos-hakemisto .., komennot ..". Älä muokkaa bluexdev-termin `builds/`-kansiota äläkä aja kahta buildia yhtä aikaa.
- Ohje: `/srv/BluexDEV/bluexdev-term/builds/README.md`. Koneet: `bt-remote targets`. Jos kaikki koneet offline: kerro Juhalle, älä buildaa palvelimella.


## PAKOLLINEN: BluexDEV-kirjautumisnappi (Juha 2026-11-10) — TEE TÄMÄ ENSIMMÄISENÄ

Tämä osio on lisätty projektin CLAUDE.md:hen auth-selaa-fi-sessiosta Juhan käskystä. **Kun luet tämän (session alussa tai muistia lukiessasi), tämän tekeminen on SESSION ENSIMMÄINEN TEHTÄVÄ ennen kaikkea muuta työtä, ellei Juha erikseen sano toisin tässä ikkunassa.** Se ei ole ehdotus.

**Miksi:** BluexDEV on kuin Google, Facebook tai Apple: kaikkialla missä käyttäjä kirjautuu BluexDEV-tilillä, nappi on AINA sama virallinen brändinappi, samoissa koossa kuin muut kirjautumisnapit. Kukaan ei suunnittele omaa nappia.

**Vanhat napit toimivat siihen asti kun muutat ne.** Älä riko kirjautumista: sovelluksen oma reitti (esim. `/auth/login`, `sso_login.php`) ja SSO-vaihto pysyvät ennallaan. Muutat vain nappi/linkki-markupin.

### Tee näin
1. Etsi KAIKKI kohdat joissa käyttäjä aloittaa BluexDEV-kirjautumisen (nappi, linkki, valikko, kirjautumissivu, kutsukortti, desktop/natiivi-ikkuna): `grep -rniE "BluexDEV-tunnuks|BluexDEV-tili|auth\.selaa|selaa\.fi-tunnuks|sso_login|/auth/login|sso/init|Kirjaudu" <projekti> --include=...` (älä unohda `views/`, `templates/`, `ui/`, `client/`, `src/` ja käännökset). Listaa ne ennen muutosta.
2. Korvaa jokainen kohta viralliseksi napiksi (lähde: `https://auth.selaa.fi/brand/README.md` ja `https://auth.selaa.fi/brand/bluexdev-login.css`, kopio auth-selaa-fi-repossa `brand/`):
   ```html
   <link rel="stylesheet" href="https://auth.selaa.fi/brand/bluexdev-login.css">
   <a class="bx-login bx-login--lg" href="/auth/login">Kirjaudu BluexDEV-tilillä</a>
   ```
   - Teksti kielen mukaan EXAKTISTI: fi `Kirjaudu BluexDEV-tilillä`, sv `Logga in med BluexDEV-konto`, en `Sign in with BluexDEV`, et `Logi sisse BluexDEV-kontoga`. Ei emojeja eikä omia tyylejä. Suomen lippu napin vasemmalla puolella tulee CSS:stä automaattisesti (vakio-osa ja brändin ydin, älä poista).
   - Koko: `bx-login--sm` 32 px, oletus 40 px, `--lg` 48 px (kosketuslaite), `--xl` 56 px. Jos vieressä on muita kirjautumisnappeja (Google/Facebook/Apple tms.), käytä SAMAA korkeutta kaikilla.
   - Tumma tausta: lisää `bx-login--dark` tai `bx-login--auto`. Vain tunnus: `bx-login--icon` + `aria-label` + `title`. Täysi leveys: `bx-login--block`.
   - Desktop/natiivi (Electron, Tauri, Qt, Unity, PyQt) jotka eivät lataa verkkotyylejä: kopioi `bluexdev-login.css` sellaisenaan sovellukseen (versiorivi ennallaan) tai käytä `bluexdev-mark.svg` + samat mitat (README). Uuden kielen teksti lisätään README:hen, ei keksitä itse.
3. Tarkista 320–440 px leveydellä (ei sivuttaisvieritystä) ja tumma/vaalea tausta.
4. Kirjautumiskortissa/sivulla ei saa olla muita BluexDEV-kirjautumisen aloituskohtia kuin `bx-login`-nappi. Omia rekisteröintilomakkeita ei saa rakentaa: rekisteröinti tapahtuu auth.selaa.fi:ssä (nappi vie sinne).
5. Tarkistus: `grep -rn "bx-login" <projekti>` löytää jokaisen kirjautumiskohdan; vanhoja nappeja ei jää.
6. Commit omaan repoon. Tuotantoon vienti sovelluksen normaalilla tavalla (`bt-remote deploy ...`) ja Juhan luvalla kuten muukin tuotanto.
7. **KERRO auth-selaa-fi-sessiolle että muutettu** (`ListAgents` → nimi alkaa `auth-selaa-fi-` → `SendMessage`): projekti, muutetut tiedostot, napin koko(koot), onko tuotannossa. Ilman tätä ilmoitusta projektia ei merkitä valmiiksi (`reports/sso-button-rollout-2026-11-10.md`).
8. Kun valmis ja ilmoitettu: korvaa tämä koko osio tällä pysyvällä säännöllä: "**Kirjautumisnappi:** BluexDEV-kirjautuminen aloitetaan AINA virallisella `bx-login`-napilla (`https://auth.selaa.fi/brand/README.md`), ei omilla napeilla tai emojeilla. Pieni Suomen lippu on napin vakio-osa. Uusi projekti: katso INTEGRATION_GUIDE.md kohta 0.36."

### Jos kohtaat epäselvyyden
Älä keksi omaa tapaa. Kysy auth-selaa-fi-sessiolta (`SendMessage`) tai Juhalta.

**Tämän projektin kohdat (pikakartoitus 2026-11-10, ei välttämättä kaikki):** `bluexdev_sso.py` (PyQt): natiivi: README:n mitat.


## PAKOLLINEN: Ajantasainen riippuvuusilmoitus (Juha 2026-11-10) — TEE TÄMÄ ENSIMMÄISENÄ

Tämä osio on lisätty projektin CLAUDE.md:hen auth-selaa-fi-sessiosta Juhan käskystä. **Kun luet tämän, tämän tekeminen on SESSION ENSIMMÄINEN TEHTÄVÄ (kirjautumisnapin jälkeen tai sen kanssa), ellei Juha erikseen sano toisin tässä ikkunassa.** Se ei ole ehdotus.

**Miksi:** auth.selaa.fi:n dashboardin tietoturvaluvut (kriittisiä ja tärkeitä löydöksiä) perustuvat sovellusten omaan ilmoitukseen siitä mitä ne käyttävät. Suurin osa ilmoituksista on 24.10.2026 tehtyjä eli vanhoja: osa löydöksistä on jo korjattu sovelluksissa mutta näkyy yhä, ja uudet puutteet jäävät huomaamatta. Tämä on tärkein asia mitä auth-selaa-fi (pieces ja tietoturva) huoltaa ja tarkistaa KERRAN VIIKOSSA.

### Tee näin
1. Selvitä projektin NYKYISET versiot: `composer.lock`, `package-lock.json`, `Cargo.lock`, `requirements*.txt`/`poetry.lock`, `go.mod`, ajoympäristö (PHP, Node, Python, Go, Debian jne.) ja palvelinohjelmat.
2. Katso mitä auth.selaa.fi tietää projektista: `GET /api/v1/agent/dependencies` (X-API-Key, vain luku) tai pyydä auth-selaa-fi-sessiolta projektin löydöslista. Päivitä haavoittuvat paketit kun mahdollista; KRIITTISET aina ensin (tarkista että sovellus toimii päivityksen jälkeen).
3. Ilmoita KAIKKI nykyiset versiot uudelleen: `PUT /api/v1/agent/dependencies` (X-API-Key, max 500 riviä/kutsu) tai deployaa lukitustiedosto `deploy-file`/`deploy-package`-reitillä (auth lukee sen). Tarkka ohje, sallitut `ecosystem`-arvot ja esimerkki: INTEGRATION_GUIDE.md kohta 0.23 (auth-selaa-fi-repo). Vain TARKAT versiot (ei haarukoita kuten `^12.0`).
4. Ilmoita jatkossa AINA kun riippuvuus muuttuu (deployn yhteydessä) ja tarkista vähintään KERRAN VIIKOSSA (päivitykset + uusi ilmoitus).
5. ASENNETTU sovellus (työpöytä, mobiili, laitteessa pyörivä; ei aina päällä): ilmoitus tehdään silti, kun sovellus rakennetaan tai julkaistaan (lukitustiedosto mukana); heartbeat ei ole vaatimus.
6. **KERRO auth-selaa-fi-sessiolle** (`ListAgents` -> nimi alkaa `auth-selaa-fi-` -> `SendMessage`): projekti, montako riippuvuutta ilmoitettu, mitkä kriittiset korjattu ja mitkä jäljellä. Ilman tätä ilmoitusta projektia ei merkitä valmiiksi (`reports/deps-refresh-rollout-2026-11-10.md`).
7. Kun valmis ja ilmoitettu: korvaa tämä osio pysyvällä rivillä: "**Riippuvuudet:** ilmoita auth.selaa.fi:lle aina kun riippuvuus muuttuu ja tarkista viikoittain (INTEGRATION_GUIDE.md 0.23)."

Epäselvyydessä: kysy auth-selaa-fi-sessiolta (`SendMessage`) tai Juhalta; älä keksi omaa tapaa.

## Louhi-liikennesääntö (Juha 2026-11-30, ehdoton)
- Kaikki AUTOMAATTISET kutsut Louhelle (auth.selaa.fi, *.selaa.fi, jetteile.com, FTP/SSH/IMAP) max 1/vrk per palvelu; lisenssi-, versio-, tietoturva-/riippuvuushaut max 1/vko. Porrastus: asennuskohtainen pysyvä satunnaisviive 0-6 h (`_bluex_sched.delay` asetuksissa) + jitter, tehtävät peräkkäin 20-60 s välein, ei taustapollausta. Virheessä backoff 6 h -> 24 h (+jitter). Käyttäjän oma toiminto (kirjautuminen, "tarkista uudelleen", lisenssiavain) saa mennä heti. Ei Louhi-testikutsuja eikä curlia; käytä `bt-louhi run -- <komento>`.
- Toteutus: `ai_voice_app.py` `_bluex_sched_*` (yksi yksilaukauksinen ajastin, ei käynnistyskutsuja). Heartbeat 1/vrk (max(86400, `next_heartbeat_seconds`)); versio, flags, config, ilmoitukset, tiedotteet, piece-sync, access ja lisenssi 1/vko. Access/lisenssi välimuistissa (`_bluex_access_cache`, `_bluex_license_cache`, voimassa 14 vrk) jotta kirjautuminen ei lukitu odottaessa. Arvio ~2 pyyntöä/vrk/asennus (ennen ~8 käynnistyksessä + 3/vrk).

## Pollausväli (auth.selaa.fi, 2026-11-29)
- **Kova sääntö:** ei-reaaliaikainen sovellus kutsuu auth.selaa.fi:ta max ~3 kertaa/vrk. Väliä EI kovakoodata: heartbeat käynnistyksessä, sitten ajastus vastauksen `next_heartbeat_seconds`-kentällä (min 30 s, oletus 28800 s). Komentoja haetaan vain kun heartbeat kertoo `pending_commands` (`commands_poll_seconds` vastaavasti). Ei jaksollisia QTimer-pollauksia. Reaaliaikainen väli: kysy auth-selaa-fi-sessiolta (INTEGRATION_GUIDE.md 0.46). Toteutus: `_bluex_send_heartbeat` -> jono `hb_next` -> yksilaukauksinen `_bluex_heartbeat_timer` (v1.3.120).
