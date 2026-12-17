# auth.selaa.fi: riippuvuusilmoitus, Telegram, Louhi-liikenne, pollaus

Integraation rakenne ja turvapäätökset: projektin muisti `project_bluexdev_auth_integration.md`.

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

## Telegram ja authin avaimet (Juha 2026-12-17, ehdoton)
- Sovellus ei lähetä mitään omaan Telegram-bottiin eikä lue `telegram_bot_token`ia (auth ei palauta sitä configissa). Kriittiset virheet ja tietoturva vain `POST /api/v1/logs` (`_bluex_excepthook`). Kehittäjäviesti muuhun kuin tietoturvaan: `POST /api/v1/agent/telegram/send`. Authin hallinnoimia avaimia ei asennuksiin.

## Louhi-liikennesääntö (Juha 2026-11-30, ehdoton)
- Kaikki AUTOMAATTISET kutsut Louhelle (auth.selaa.fi, *.selaa.fi, jetteile.com, FTP/SSH/IMAP) max 1/vrk per palvelu; lisenssi-, versio-, tietoturva-/riippuvuushaut max 1/vko. Porrastus: asennuskohtainen pysyvä satunnaisviive 0-6 h (`_bluex_sched.delay` asetuksissa) + jitter, tehtävät peräkkäin 20-60 s välein, ei taustapollausta. Virheessä backoff 6 h -> 24 h (+jitter). Käyttäjän oma toiminto (kirjautuminen, "tarkista uudelleen", lisenssiavain) saa mennä heti. Ei Louhi-testikutsuja eikä curlia; käytä `bt-louhi run -- <komento>`.
- Toteutus: `ai_voice_app.py` `_bluex_sched_*` (yksi yksilaukauksinen ajastin, ei käynnistyskutsuja). Heartbeat 1/vrk (max(86400, `next_heartbeat_seconds`)); versio, flags, config, ilmoitukset, tiedotteet, piece-sync, access ja lisenssi 1/vko. Access/lisenssi välimuistissa (`_bluex_access_cache`, `_bluex_license_cache`, voimassa 14 vrk) jotta kirjautuminen ei lukitu odottaessa. Arvio ~2 pyyntöä/vrk/asennus (ennen ~8 käynnistyksessä + 3/vrk).

## Pollausväli (auth.selaa.fi, 2026-11-29)
- **Kova sääntö:** ei-reaaliaikainen sovellus kutsuu auth.selaa.fi:ta max ~3 kertaa/vrk. Väliä EI kovakoodata: heartbeat käynnistyksessä, sitten ajastus vastauksen `next_heartbeat_seconds`-kentällä (min 30 s, oletus 28800 s). Komentoja haetaan vain kun heartbeat kertoo `pending_commands` (`commands_poll_seconds` vastaavasti). Ei jaksollisia QTimer-pollauksia. Reaaliaikainen väli: kysy auth-selaa-fi-sessiolta (INTEGRATION_GUIDE.md 0.46). Toteutus: `_bluex_send_heartbeat` -> jono `hb_next` -> yksilaukauksinen `_bluex_heartbeat_timer` (v1.3.120).
