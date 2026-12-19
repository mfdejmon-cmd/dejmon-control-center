# Dejmon Control Center — 1.0.1

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Funktionsumfang und Kompatibilität
Temperaturen, Lüfterdrehzahlen, Akku, Systeminformationen, Laufwerke, SMART auf Anfrage, Programmstarter und Infobereich. Oberfläche auf Tschechisch und Englisch. V57 am Dell G15 5530 / Zorin OS 18.2 (X11) einschließlich Neustart-Autostart getestet; das Symbol öffnet ein Menü zum Anzeigen/Ausblenden/Beenden. DEB Test 1 erfolgreich am Dell Latitude E6410 / Linux Mint 22.3 installiert: 8 Temperaturmessungen, 1 Lüfter, Akku, System, SATA-SSD-SMART nach Authentifizierung, Starter und Infobereich (direkter Klick zeigt Fenster). DEB-Autostart nicht getestet. RC1 wurde erfolgreich am E6410 installiert; ein lokaler aktiver Administrator konnte SATA-SSD-SMART ohne Passwort lesen. Version 1.0.0 wurde am G15 mit Installation, SMART ohne Passwort, Infobereich und benutzerkonfiguriertem Autostart geprüft. Am 19.12.2026 wurden am G15 mit der Testversion 1.0.1 die Regelung 5–100 %, die Umschaltung auf BIOS und die automatische Rückkehr beim normalen Beenden geprüft. Der geprüfte Steuerungscode bleibt in 1.0.1 unverändert. Version 1.0.1 wurde am E6410 nicht getestet.

## Installation und Start
Benötigt eine Debian-/Ubuntu-basierte Distribution, Python ≥ 3.10, GTK ≥ 4.8 und APT-Abhängigkeiten. Bei laufender ursprünglicher G15-Anwendung zuerst automatische BIOS-Kühlung wiederherstellen und die alte Anwendung beenden. Als normaler Benutzer starten.

```bash
sudo apt install ./dejmon-control-center_1.0.1_all.deb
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
DCC Non-commercial License 1.0: kostenlose nichtkommerzielle Nutzung und Weitergabe unveränderter Kopien unter Erhalt der Urheberangabe und Lizenz; Weitergabe geänderter Fassungen und kommerzielle Nutzung erfordern schriftliche Zustimmung. Externe Komponenten behalten ihre Lizenzen. Siehe LICENSE.md und THIRD_PARTY_NOTICES.md. DCC ist unabhängig und wird nicht von Dell gebilligt. Feedback mit Modell, Distribution, Kernel, Version und Ergebnis; keine Passwörter oder Seriennummern.
