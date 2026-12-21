# Dejmon Control Center — 1.0.6

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Funktionsumfang und Kompatibilität
Temperaturen, Lüfterdrehzahlen, Akku, Systeminformationen, Laufwerke, SMART auf Anfrage, Programmstarter und Infobereich. Oberfläche auf Tschechisch und Englisch. V57 am Dell G15 5530 / Zorin OS 18.2 (X11) einschließlich Neustart-Autostart getestet; das Symbol öffnet ein Menü zum Anzeigen/Ausblenden/Beenden. DEB Test 1 erfolgreich am Dell Latitude E6410 / Linux Mint 22.3 installiert: 8 Temperaturmessungen, 1 Lüfter, Akku, System, SATA-SSD-SMART nach Authentifizierung, Starter und Infobereich (direkter Klick zeigt Fenster). DEB-Autostart nicht getestet. RC1 wurde erfolgreich am E6410 installiert; ein lokaler aktiver Administrator konnte SATA-SSD-SMART ohne Passwort lesen. Version 1.0.0 wurde am G15 mit Installation, SMART ohne Passwort, Infobereich und benutzerkonfiguriertem Autostart geprüft. Am 19.12.2026 wurden am G15 mit der Testversion 1.0.1 die Regelung 5–100 %, die Umschaltung auf BIOS und die automatische Rückkehr beim normalen Beenden geprüft. Der geprüfte Steuerungscode bleibt in 1.0.1 unverändert. Version 1.0.1 wurde am E6410 nicht getestet.

## Installation und Start
Benötigt eine Debian-/Ubuntu-basierte Distribution, Python ≥ 3.10, GTK ≥ 4.8 und APT-Abhängigkeiten. Bei laufender ursprünglicher G15-Anwendung zuerst automatische BIOS-Kühlung wiederherstellen und die alte Anwendung beenden. Als normaler Benutzer starten.

```bash
sudo apt install ./dejmon-control-center_1.0.6_all.deb
dejmon-control-center
```

## Sicherheit
Manuelle Lüfteranforderungen nur beim Dell G15 5530 mit alienware_wmi und aktivem lokalem sudo-Administrator. Start mit 100 % Boost, keine exakte Drehzahl. Bei hoher Temperatur fordert der unabhängige Dienst maximale Kühlung an; bei Sensor- oder Treiberfehlern sowie Verbindungsverlust versucht er die automatische Kühlung wiederherzustellen. Bei Fehler Last stoppen. Notfallrückkehr bei Absturz, Übertemperatur oder Sensorverlust wurde simuliert, nicht am echten Gerät. Vor Update oder Entfernung BIOS-Steuerung wiederherstellen und DCC beenden. Andere Modelle nur Messung. SMART nur auf Anfrage; Laufwerke können aufwachen. Eingeschränfter Helfer mit eigener Polkit-Aktion: lokale aktive Administratoren der Gruppe sudo ohne Passwort, andere gemäß Systemauthentifizierung. Kernel-diskseq erforderlich; nur ganze SATA/SCSI-sd*- und NVMe-Laufwerke mit verfügbaren Treibern. Besondere USB-Brücken funktionieren möglicherweise nicht. SMART garantiert keine Zuverlässigkeit; bei Fehlern können gekennzeichnete ältere Daten angezeigt werden.

## Entfernen und Einstellungen
Einstellungen unter ~/.config/dejmon-control-center-test/ (oder XDG_CONFIG_HOME). --minimized blendet nur bei bestätigter Registrierung im Infobereich aus. DEB aktiviert keinen Autostart. Entfernen löscht auch SMART- und Kühlungshelfer, Dienst und Polkit-Dateien; Benutzereinstellungen bleiben erhalten.
Der Name des Konfigurationsverzeichnisses bleibt zur Übernahme der RC1-Einstellungen erhalten.

```bash
sudo apt remove dejmon-control-center
```

## Lizenzstatus
GNU GPL v3.0 (GPL-3.0-only): freie Software, auch für kommerzielle Nutzung, Änderungen und Weitergabe gemäß GPL v3. Vollständige Lizenz in COPYING; externe Komponenten behalten eigene Lizenzen (THIRD_PARTY_NOTICES.md). Autor Miroslav Fotyi (Dejmon), entwickelt mit Unterstützung von ChatGPT. Unabhängig von Dell.

## Feedback und Diagnose
Unter Einstellungen **Feedback and diagnostics** wählen. Die vollständige Vorschau vor der Weitergabe prüfen. Das ZIP enthält nur diagnostics.json mit öffentlichen Hardware- und Systemdaten, Temperaturen, Akkuwerten, Laufwerksanzahl, Kühlungsstatus, bis zu 50 vordefinierten DCC-Ereignissen und optionaler Beschreibung (max. 4000 Zeichen). Neu: dauerhafte zufällige DCC-Profil-ID, zufällige Bericht-ID, Computermodell und Zeitstempel mit UTC-Offset. Der Rechnername ist optional (standardmäßig aktiviert; kann personenbezogene Daten enthalten). ZIP-Name und E-Mail-Betreff werden automatisch erzeugt. **Save ZIP…** oder **Prepare email…** wählen, die Anlage speichern und den geöffneten Entwurf, Empfänger und Anlage prüfen. Wenn das Mailprogramm die Anlage nicht übernimmt, das gespeicherte ZIP manuell an dcc.dejmon@gmail.com anhängen. DCC sendet nichts selbst. Keine Seriennummern, IP-/MAC-Adressen, Passwörter oder rohen Systemprotokolle; keine zusätzliche SMART-Abfrage, Root-Rechte oder Änderungen der Kühlung. Fehlende Werte sind null oder leere Listen.
1.0.3 behält die kompakteren Werkzeugschaltflächen und den E-Mail-Entwurf aus TEST 1. Diagnose (Schema 3): Akkudaten, Laufwerksmodelle und Größen, zuvor manuell gelesene SMART-Werte, Grafiknamen und Zeitstempel der letzten 50 Ereignisse. Der Akkuzustand ist eine Schätzung der Vollkapazität im Verhältnis zur Nennkapazität, nicht der Ladezustand. SMART enthält den Messzeitpunkt; keine neue Abfrage.

Bei Verlust des Tray-Symbols bleiben zehn Sekunden Wartezeit. Kehrt das Symbol zurück, bleibt das Fenster verborgen. Bei dauerhaftem Verlust fordert 1.0.3 ein minimiertes Fenster in der Taskleiste ohne present() an; schlägt die Wiederherstellung fehl, wird das Fenster angezeigt, damit DCC erreichbar bleibt. Das Verhalten hängt vom Fenstermanager ab; der Fehler nach dem Entsperren unter Zorin ist noch nicht praktisch überprüft. Die ursprüngliche Ursache ist unbestätigt. Manuelles Anzeigen und Schutzwarnungen bleiben erhalten. Kühlung, Schutzdienst, SMART-Berechtigungen und BIOS bleiben unverändert.

**Prepare email…** öffnet einen Entwurf; eine bereits gespeicherte unveränderte ZIP-Datei wird wiederverwendet. Empfänger und Anlage prüfen, manuell senden. Startstatus ist keine Zustellbestätigung.


## 1.0.4 – Wiederherstellung und Diagnose
Nach bestätigter manueller Lüfterregelung speichert **After restart ⚠** den Prozentwert und richtet einen eigenen Benutzer-Autostart ein. DCC startet nach der Anmeldung und versucht höchstens einmal pro Linux-Start die Wiederherstellung bei unterstützter Hardware, Automatikprofil und sicheren Temperaturen. Vor der Anmeldung oder bei beendetem DCC bleibt die manuelle Regelung nicht aktiv. Unabhängiger Schutz, Berechtigungen und Temperaturgrenzen bleiben unverändert. Bei erkanntem Schutzeingriff, Rückkehr zum BIOS oder fehlgeschlagener Wiederherstellung wird die gespeicherte Einstellung gelöscht. Deaktivierung entfernt nur den DCC-eigenen Autostart. 5–100 % sind Anforderungen, keine exakten Drehzahlen.
Der Rechnername ist in der Diagnosevorschau standardmäßig ausgewählt und abwählbar. Er steht am Anfang von ZIP-Name und E-Mail-Betreff, zusammen mit Modell, Zeitstempel und Zufalls-IDs. Kein automatischer Versand.
Am 21. Dezember 2026 wurde die Vorversion 1.0.4~test1 auf einem Dell G15 5530 mit Zorin OS 18.2 geprüft: Wiederherstellung der 25-%-Anforderung nach Neustart, aktiver Schutzdienst, identifizierte Diagnose-ZIP-Datei und zugestellte E-Mail mit richtigem Betreff und Anhang. Die finale 1.0.4 ändert nur die Beschriftung (kontrastreiche weiße Schrift), Versionsangabe und Dokumentation; Regelung und Schutz bleiben unverändert. Notfallszenarien wurden simuliert, nicht auf physischer Hardware geprüft. Die Lesbarkeit der korrigierten weißen Beschriftung After restart wurde am 21. Dezember 2026 auf dem Dell G15 bestätigt. Kein BIOS-Update.

## 1.0.5 – Dokumentation und Katalogmetadaten
Diese Version deklariert GPL-3.0-only in AppStream und enthält Dokumentation und Katalogbeschreibungen auf Tschechisch, Englisch, Deutsch, Spanisch und Französisch. Lüfterregelung, Schutz und Diagnose bleiben gegenüber 1.0.4 unverändert; kein BIOS-Update. Die Anzeige der AppStream-Daten hängt vom jeweiligen lokalen Installationsprogramm ab.

Entwicklung: Führen Sie im entpackten Quellarchiv `./build-and-test.sh` aus. Das Skript führt simulierte Tests aus und erstellt das DEB-Paket; reale Lüfter werden nicht angesteuert. Das Archiv enthält den vollständigen Installationsbaum und die Testskripte.

## Lizenz und Hinweise zu Drittkomponenten
Der ursprüngliche DCC-Code und die Grafiken stehen unter der GNU GPL ausschließlich Version 3 (GPL-3.0-only). Nutzung, Änderungen und kommerzielle Nutzung sind nach ihren Bedingungen erlaubt. Bei Weitergabe gelten die GPL-v3-Bedingungen einschließlich der vorgeschriebenen Bereitstellung des entsprechenden Quellcodes. Keine Gewährleistung im gesetzlich zulässigen Umfang.

Der maßgebliche Lizenztext steht in COPYING. LGPL-2.1.txt enthält den Originaltext der LGPL 2.1 für externe Bibliotheken. Drittkomponenten werden separat durch das System installiert; Liste und Projektlinks stehen in THIRD_PARTY_NOTICES.md. Die ursprünglichen Lizenztexte und Hinweise bleiben maßgeblich.

Unabhängig von Dell. Produkt- und Distributionsnamen bezeichnen Kompatibilität, keine Unterstützung durch Hersteller. Nur die AppStream-Metadaten stehen unter CC0-1.0.

[THIRD_PARTY_NOTICES.de.md](THIRD_PARTY_NOTICES.de.md)

## Neuerungen in 1.0.6
Die Taste 100 % fordert auch bei hoher Temperatur direkt aus dem BIOS-Modus die maximale manuelle Kühlung an. Der unabhängige Dienst erhöht bei Hitze auf Boost 255 und verhindert geringere Anforderungen bis zum Abkühlen. Bei Sensor- oder Treiberfehlern, Null-Drehzahl nach Anlaufzeit bei Maximum oder Ablauf der 10-Sekunden-Verbindung wird die automatische Kühlung versucht. Boost garantiert keine Drehzahl. Bei kritischer Temperatur Last beenden und sicher herunterfahren; Hardwareschutz bleibt unverändert. Unter X11 startet das Hauptfenster oben mittig und speichert die manuelle Position; unter Wayland entscheidet der Compositor. Das absichtlich verborgene Fenster bleibt bei Tray-Verlust verborgen; über Symbol oder Anwendungsmenü öffnen. Beim ersten Start mit --minimized ohne bestätigtes Tray erscheint das Fenster. GPL-3.0-only steht auch in der DEB-Beschreibung; die Lizenzanzeige hängt vom Installer ab. 

DCC 1.0.6 wurde auf einem Dell G15 5530 mit Zorin OS 18.2 unter anhaltender Rechenlast bei gleichzeitigem Betrieb weiterer Anwendungen erfolgreich getestet. Die Praxistests bestätigten die manuelle Lüfterregelung, die automatische Erhöhung der Kühlung und den Wechsel zwischen manueller und BIOS-Steuerung. Alle 84 automatisierten Tests bestanden. Notfallszenarien und extreme Temperaturen wurden nur simuliert; gezieltes Erhitzen der Hardware wird nicht empfohlen. Zorin kann weiterhin „Unbekannte Lizenz“ anzeigen; die tatsächliche Lizenz bleibt GPL-3.0-only.
