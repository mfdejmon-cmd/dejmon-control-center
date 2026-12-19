# Dejmon Control Center – 1.0.1 (19. 12. 2026)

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
