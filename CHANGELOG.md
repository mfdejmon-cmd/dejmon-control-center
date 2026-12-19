## 1.0.3 – 2026-12-19

### English

- Fixed system tray behavior after suspend and resume.
- Fixed diagnostic data preview.
- Improved diagnostic ZIP export and email preparation.
- Added optional hostname inclusion.
- Extended hardware diagnostics.
- Changed the license to GNU GPL v3 (GPL-3.0-only).

### Česky

- Opraveno chování Systray po uspání a probuzení.
- Opraven náhled diagnostických údajů.
- Vylepšen export diagnostiky do ZIP a příprava e-mailu.
- Přidána možnost zahrnutí názvu počítače.
- Rozšířena diagnostika hardwaru.
- Přechod na licenci GNU GPL v3 (GPL-3.0-only).

# Dejmon Control Center – 1.0.2 (19. 12. 2026)

## Čeština
- Nová funkce Nastavení → Zpětná vazba a diagnostika: místní ZIP s úplným náhledem JSON, technickými údaji, omezenou historií událostí a nepovinným popisem.
- Bez automatického odesílání; uživatel může ZIP ručně přiložit k e-mailu. Vlastní popis před sdílením zkontrolujte.
- Diagnostický ZIP s popisem úspěšně ověřen v TEST 1 na G15 5530 / Zorin OS 18.2. Finální sestava zachovává funkční kód; 108 automatických testů prošlo.
- Známý problém: po probuzení/odemčení se na Zorinu okno stále samovolně zobrazuje. Desetisekundová tolerance dočasné ztráty systray problém nevyřešila. Příčina zatím není známá. Na E6410 s dřívější RC1 nastala prodleva obnovení okna; 1.0.2 na E6410 netestována.
- Chlazení, nezávislá ochranná služba a SMART beze změny oproti 1.0.1; žádné změny BIOSu.
- Před instalací obnovte automatické chlazení BIOS a ukončete DCC. Ve složce s DEB: `sudo apt install ./dejmon-control-center_1.0.2_all.deb`.

## English
- New Settings → Feedback and diagnostics feature: local ZIP with full JSON preview, technical data, bounded event history and an optional description.
- No automatic sending; the user may manually attach the ZIP to an email. Review your description before sharing.
- The diagnostic ZIP and description were successfully verified in TEST 1 on G15 5530 / Zorin OS 18.2. Final build retains functional code; 108 automated tests passed.
- Known issue: on Zorin the window still appears unexpectedly after wake/unlock. The ten-second tray registration grace period did not resolve this. Cause unknown. Earlier RC1 on the E6410 showed delayed window restoration; 1.0.2 not tested on E6410.
- Cooling, independent safety guard and SMART unchanged from 1.0.1; no BIOS changes.
- Restore automatic BIOS cooling and quit DCC before installation. In the directory containing the DEB: `sudo apt install ./dejmon-control-center_1.0.2_all.deb`.

## Deutsch
- Neu: Einstellungen → Feedback and diagnostics. Lokales ZIP mit vollständiger JSON-Vorschau, technischen Daten, begrenzten DCC-Ereignissen und optionaler Beschreibung.
- Kein automatischer Versand; ZIP bei Bedarf selbst per E-Mail anhängen. Eigene Beschreibung vor der Weitergabe prüfen.
- Diagnose-ZIP mit Beschreibung in TEST 1 am G15 5530 / Zorin OS 18.2 erfolgreich geprüft. Funktionscode unverändert, 108 automatische Tests bestanden.
- Bekanntes Problem: Nach Aufwachen/Entsperren erscheint das Fenster unter Zorin weiterhin unerwartet. Die Wartezeit von zehn Sekunden hat dies nicht behoben. Ursache unbestätigt. Beim E6410 mit früherer RC1 erschien das Fenster verzögert; 1.0.2 am E6410 ungeprüft.
- Kühlung, unabhängiger Schutzdienst und SMART bleiben gegenüber 1.0.1 unverändert; keine BIOS-Änderungen.
- Vor der Installation automatische BIOS-Kühlung wiederherstellen und DCC beenden. Im Verzeichnis der DEB-Datei: `sudo apt install ./dejmon-control-center_1.0.2_all.deb`.

---

## Historie / History – 1.0.1 (19. 12. 2026)

## Čeština
- Ruční řízení ventilátorů 5–100 % pro podporovaný Dell G15 5530 (alienware_wmi, podporovaný profil, aktivní místní správce).
- Přepínání mezi ručním požadavkem boost a automatickým řízením BIOS; nejde o přesné RPM.
- Nezávislá služba se pokouší obnovit automatické chlazení při ztrátě spojení, přehřátí nebo nedostupnosti snímačů.
- Zachováno měření, SMART na vyžádání, systray, spouštěč nástrojů a uživatelská konfigurace.
- Na G15 / Zorin OS 18.2 ověřen TEST 1: regulace, přepnutí na BIOS a návrat při běžném ukončení. Nouzové scénáře ověřeny simulací, nikoli fyzicky. Ostatní modely pouze měří.
- Před instalací obnovte automatické řízení a ukončete DCC. Instalujte DEB ze složky se souborem: `sudo apt install ./dejmon-control-center_1.0.1_all.deb`.

## English
- Manual 5–100% fan requests on supported Dell G15 5530 (alienware_wmi, supported profiles, active local administrator).
- Switch between manual boost requests and automatic BIOS cooling; percentages are not exact RPM.
- Independent service attempts automatic cooling on connection loss, overheating or unavailable sensors.
- Monitoring, on-demand SMART, tray, tool launcher and user settings retained.
- TEST 1 verified on G15 / Zorin OS 18.2 for manual control, switching to BIOS and automatic return on normal exit. Emergency scenarios tested in simulation, not physically. Other models remain monitoring-only.
- Restore automatic cooling and quit DCC before installing. Install from the directory containing the DEB: `sudo apt install ./dejmon-control-center_1.0.1_all.deb`.

## Deutsch
- Manuelle Lüfteranforderungen 5–100 % am unterstützten Dell G15 5530 (alienware_wmi, unterstützte Profile, aktiver lokaler Administrator).
- Umschaltung zwischen manueller Boost-Anforderung und automatischer BIOS-Kühlung; keine exakten Drehzahlen.
- Unabhängiger Dienst versucht bei Verbindungsverlust, Übertemperatur oder fehlenden Sensoren die automatische Kühlung wiederherzustellen.
- Messung, SMART auf Anfrage, Infobereich, Programmstarter und Benutzereinstellungen bleiben erhalten.
- TEST 1 am G15 / Zorin OS 18.2 geprüft: manuelle Regelung, Umschaltung auf BIOS, Rückkehr beim normalen Beenden. Notfälle nur simuliert, nicht am Gerät geprüft. Andere Modelle nur Messung.
- Vor der Installation automatische Kühlung wiederherstellen und DCC beenden. Im Verzeichnis der DEB-Datei installieren: `sudo apt install ./dejmon-control-center_1.0.1_all.deb`.
