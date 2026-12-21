# Dejmon Control Center – 1.0.5 (21. 12. 2026)

## Čeština
- Volitelná obnova ručního požadavku po restartu až po přihlášení; nezávislá ochrana zachována.
- Čitelný bílý popisek Po restartu, ověřen v 1.0.4.
- Diagnostický ZIP a předmět e-mailu s volitelným názvem počítače; bez automatického odesílání.
- Metadata AppStream pro GPL-3.0-only, dokumentace v pěti jazycích. V instalátoru Zorin se může stále zobrazovat neznámá licence.
- Na G15/Zorin 18.2 byl v předchůdci potvrzen návrat požadavku 25 % po restartu a doručení diagnostického e-mailu. 70 automatických testů 1.0.5 prošlo; nouzové scénáře pouze simulovány.
- Bez aktualizace BIOSu. Před instalací obnovte automatické chlazení a ukončete DCC.

## English
- Optional saved manual fan request restoration after reboot and login; independent protection retained.
- Clear white After restart label, confirmed in 1.0.4.
- Diagnostic ZIP filename and email subject include optional hostname; no automatic sending.
- AppStream GPL-3.0-only metadata and documentation in five languages. Zorin installer may still report an unknown license.
- 25% restoration and diagnostic email delivery verified on G15/Zorin 18.2 in the predecessor. All 70 automated tests passed for 1.0.5; emergency tests were simulations only.
- No BIOS update. Restore automatic cooling and quit DCC before installing.

## Deutsch
- Optionale Wiederherstellung gespeicherter manueller Lüfteranforderungen nach Neustart und Anmeldung; unabhängiger Schutz bleibt.
- Gut lesbare weiße Beschriftung After restart, in 1.0.4 bestätigt.
- Diagnose-ZIP-Dateiname und E-Mail-Betreff mit optionalem Rechnernamen; kein automatischer Versand.
- AppStream-Metadaten GPL-3.0-only und Dokumentation in fünf Sprachen. Das Zorin-Installationsprogramm kann weiterhin eine unbekannte Lizenz anzeigen.
- Wiederherstellung von 25 % und Zustellung der Diagnose-E-Mail am G15 mit Zorin 18.2 in der Vorversion bestätigt. Alle 70 automatischen Tests für 1.0.5 bestanden; Notfälle nur simuliert.
- Kein BIOS-Update. Vor Installation automatische Kühlung wiederherstellen und DCC beenden.

## Español
- Restauración opcional de la consigna manual guardada tras reiniciar e iniciar sesión; protección independiente conservada.
- Etiqueta blanca legible After restart, confirmada en 1.0.4.
- Nombre del ZIP de diagnóstico y asunto del correo con nombre de equipo opcional; sin envío automático.
- Metadatos AppStream GPL-3.0-only y documentación en cinco idiomas. El instalador de Zorin puede seguir mostrando licencia desconocida.
- Restauración del 25 % y recepción del correo de diagnóstico verificadas en G15/Zorin 18.2 con la versión anterior. Las 70 pruebas automatizadas de 1.0.5 pasaron; emergencias solo simuladas.
- Sin actualización del BIOS. Restablezca la refrigeración automática y cierre DCC antes de instalar.

## Français
- Restauration facultative de la consigne manuelle enregistrée après redémarrage et connexion ; protection indépendante conservée.
- Libellé blanc lisible After restart, confirmé en 1.0.4.
- Nom du ZIP de diagnostic et objet du courriel avec nom d’ordinateur facultatif ; aucun envoi automatique.
- Métadonnées AppStream GPL-3.0-only et documentation en cinq langues. L’installateur Zorin peut toujours indiquer une licence inconnue.
- Restauration de 25 % et réception du courriel de diagnostic vérifiées sur G15/Zorin 18.2 dans la version précédente. Les 70 tests automatisés de 1.0.5 ont réussi ; scénarios d’urgence uniquement simulés.
- Aucune mise à jour du BIOS. Rétablir le refroidissement automatique et quitter DCC avant installation.

---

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
