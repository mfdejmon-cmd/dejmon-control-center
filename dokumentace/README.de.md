# Dejmon Control Center — 1.0.3

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Funktionsumfang und Kompatibilität
Temperaturen, Lüfterdrehzahlen, Akku, Systeminformationen, Laufwerke, SMART auf Anfrage, Programmstarter und Infobereich. Oberfläche auf Tschechisch und Englisch. V57 am Dell G15 5530 / Zorin OS 18.2 (X11) einschließlich Neustart-Autostart getestet; das Symbol öffnet ein Menü zum Anzeigen/Ausblenden/Beenden. DEB Test 1 erfolgreich am Dell Latitude E6410 / Linux Mint 22.3 installiert: 8 Temperaturmessungen, 1 Lüfter, Akku, System, SATA-SSD-SMART nach Authentifizierung, Starter und Infobereich (direkter Klick zeigt Fenster). DEB-Autostart nicht getestet. RC1 wurde erfolgreich am E6410 installiert; ein lokaler aktiver Administrator konnte SATA-SSD-SMART ohne Passwort lesen. Version 1.0.0 wurde am G15 mit Installation, SMART ohne Passwort, Infobereich und benutzerkonfiguriertem Autostart geprüft. Am 19.12.2026 wurden am G15 mit der Testversion 1.0.1 die Regelung 5–100 %, die Umschaltung auf BIOS und die automatische Rückkehr beim normalen Beenden geprüft. Der geprüfte Steuerungscode bleibt in 1.0.1 unverändert. Version 1.0.1 wurde am E6410 nicht getestet.

## Installation und Start
Benötigt eine Debian-/Ubuntu-basierte Distribution, Python ≥ 3.10, GTK ≥ 4.8 und APT-Abhängigkeiten. Bei laufender ursprünglicher G15-Anwendung zuerst automatische BIOS-Kühlung wiederherstellen und die alte Anwendung beenden. Als normaler Benutzer starten.

```bash
sudo apt install ./dejmon-control-center_1.0.3_all.deb
dejmon-control-center
```

## Sicherheit
Manuelle Lüfteranforderungen nur beim Dell G15 5530 mit alienware_wmi und aktivem lokalem sudo-Administrator. Start mit 100 % Boost, keine exakte Drehzahl. Ein unabhängiger Dienst versucht bei Übertemperatur, fehlenden Sensoren oder ausbleibender Bestätigung nach 10 Sekunden die automatische Kühlung (balanced) wiederherzustellen. Bei Fehler Last stoppen. Notfallrückkehr bei Absturz, Übertemperatur oder Sensorverlust wurde simuliert, nicht am echten Gerät. Vor Update oder Entfernung BIOS-Steuerung wiederherstellen und DCC beenden. Andere Modelle nur Messung. SMART nur auf Anfrage; Laufwerke können aufwachen. Eingeschränfter Helfer mit eigener Polkit-Aktion: lokale aktive Administratoren der Gruppe sudo ohne Passwort, andere gemäß Systemauthentifizierung. Kernel-diskseq erforderlich; nur ganze SATA/SCSI-sd*- und NVMe-Laufwerke mit verfügbaren Treibern. Besondere USB-Brücken funktionieren möglicherweise nicht. SMART garantiert keine Zuverlässigkeit; bei Fehlern können gekennzeichnete ältere Daten angezeigt werden.

## Entfernen und Einstellungen
Einstellungen unter ~/.config/dejmon-control-center-test/ (oder XDG_CONFIG_HOME). --minimized blendet nur bei bestätigter Registrierung im Infobereich aus. DEB aktiviert keinen Autostart. Entfernen löscht auch SMART- und Kühlungshelfer, Dienst und Polkit-Dateien; Benutzereinstellungen bleiben erhalten.
Der Name des Konfigurationsverzeichnisses bleibt zur Übernahme der RC1-Einstellungen erhalten.

```bash
sudo apt remove dejmon-control-center
```

## Lizenzstatus
GNU GPL v3.0 (GPL-3.0-only): freie Software, auch für kommerzielle Nutzung, Änderungen und Weitergabe gemäß GPL v3. Vollständige Lizenz in COPYING; externe Komponenten behalten eigene Lizenzen (THIRD_PARTY_NOTICES.md). Autor Miroslav Fotyi (Dejmon), entwickelt mit Unterstützung von ChatGPT. Unabhängig von Dell.

## Feedback und Diagnose
Unter Einstellungen **Feedback and diagnostics** wählen. Die vollständige Vorschau vor der Weitergabe prüfen. Das ZIP enthält nur diagnostics.json mit öffentlichen Hardware- und Systemdaten, Temperaturen, Akkuwerten, Laufwerksanzahl, Kühlungsstatus, bis zu 50 vordefinierten DCC-Ereignissen und optionaler Beschreibung (max. 4000 Zeichen). Neu: dauerhafte zufällige DCC-Profil-ID, zufällige Bericht-ID, Computermodell und Zeitstempel mit UTC-Offset. Der Rechnername ist optional (standardmäßig deaktiviert; kann personenbezogene Daten enthalten). ZIP-Name und E-Mail-Betreff werden automatisch erzeugt. **Save ZIP…** oder **Prepare email…** wählen, die Anlage speichern und den geöffneten Entwurf, Empfänger und Anlage prüfen. Wenn das Mailprogramm die Anlage nicht übernimmt, das gespeicherte ZIP manuell an dcc.dejmon@gmail.com anhängen. DCC sendet nichts selbst. Keine Seriennummern, IP-/MAC-Adressen, Passwörter oder rohen Systemprotokolle; keine zusätzliche SMART-Abfrage, Root-Rechte oder Änderungen der Kühlung. Fehlende Werte sind null oder leere Listen.
1.0.3 behält die kompakteren Werkzeugschaltflächen und den E-Mail-Entwurf aus TEST 1. Diagnose (Schema 3): Akkudaten, Laufwerksmodelle und Größen, zuvor manuell gelesene SMART-Werte, Grafiknamen und Zeitstempel der letzten 50 Ereignisse. Der Akkuzustand ist eine Schätzung der Vollkapazität im Verhältnis zur Nennkapazität, nicht der Ladezustand. SMART enthält den Messzeitpunkt; keine neue Abfrage.

Bei Verlust des Tray-Symbols bleiben zehn Sekunden Wartezeit. Kehrt das Symbol zurück, bleibt das Fenster verborgen. Bei dauerhaftem Verlust fordert 1.0.3 ein minimiertes Fenster in der Taskleiste ohne present() an; schlägt die Wiederherstellung fehl, wird das Fenster angezeigt, damit DCC erreichbar bleibt. Das Verhalten hängt vom Fenstermanager ab; der Fehler nach dem Entsperren unter Zorin ist noch nicht praktisch überprüft. Die ursprüngliche Ursache ist unbestätigt. Manuelles Anzeigen und Schutzwarnungen bleiben erhalten. Kühlung, Schutzdienst, SMART-Berechtigungen und BIOS bleiben unverändert.

**Prepare email…** öffnet einen Entwurf; eine bereits gespeicherte unveränderte ZIP-Datei wird wiederverwendet. Empfänger und Anlage prüfen, manuell senden. Startstatus ist keine Zustellbestätigung.
