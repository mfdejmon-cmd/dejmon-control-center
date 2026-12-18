# Dejmon Control Center for Linux
**Benutzer- und technische Dokumentation – V53**  
Revision 0.4 | 18.12.2026  
Autor: **Miroslav Fotyi (Dejmon)** | Entwickelt mit ChatGPT

[Čeština](README.cs.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md)

## 1. Einführung
Inoffizielles Linux-Bedienfeld zur Hardwareüberwachung, Kühlung und zum Starten von Arbeitswerkzeugen. Ursprünglich für den Dell G15 5530 entwickelt. V53 ist eine Entwicklungsversion, keine öffentliche Version 1.0. Das unabhängige Projekt ist kein Produkt von Dell. Der neue Projektname lautet Dejmon Control Center (DCC). V53 und die Originalbilder tragen weiterhin die frühere Bezeichnung G15 Control Center; die Umbenennung der Anwendung ist geplant.

## 2. Voraussetzungen und Kompatibilität
V53 wurde praktisch auf einem Dell G15 5530 mit Zorin OS 18.2, x86_64 und X11 erprobt. Bei anderen Modellen ist nur die Überwachung entsprechend der Linux-Treiberunterstützung verfügbar. Wayland und andere Distributionen wurden noch nicht praktisch geprüft.

| Pakete | Zweck |
|---|---|
| python3 (>= 3.10), python3-gi | Python und PyGObject |
| gir1.2-gtk-4.0, gir1.2-graphene-1.0 | Grafische Oberfläche |
| pciutils, util-linux | PCI, Laufwerke |
| xdg-utils, xdg-user-dirs | Öffnen von Benutzerordnern |
| wmctrl | Fensterpositionierung unter X11 |
| sudo, pkexec | Ausgewählte privilegierte Vorgänge |
| smartmontools | SMART |
| dmidecode | Zusätzliche Hardwareinformationen |
| apt, flatpak | Arbeitsanwendungen |

Die ersten vier Zeilen enthalten die Abhängigkeiten des vorgesehenen DEB-Pakets. Die übrigen Werkzeuge unterstützen bestimmte Funktionen. Alle 15 Pakete wurden auf dem Zorin-Testsystem gefunden; die Verfügbarkeit im Paketarchiv beweist keine Kompatibilität.

## 3. Start und Installation
In der bereits eingerichteten Entwicklungsumgebung:
```bash
python3 ~/G15-Control-Center/main_upraveny_v53_panel.py
```
Für einen minimierten Start `--minimized` ergänzen. Grafische Grundabhängigkeiten unter Debian/Ubuntu:
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-graphene-1.0
```
Dies ist keine vollständige Neuinstallation. Ein DEB-Entwurf ausschließlich zur Überwachung existiert; die saubere Neuinstallation wurde noch nicht praktisch geprüft. Ein öffentlicher Installer und eine endgültige öffentliche Lizenz liegen noch nicht vor. Das gesamte GUI nicht als root starten. In der Entwicklungsinstallation verweisen Starter und Autostart auf V53.

## 4. Bedienfeld und Einstellungen
Tschechisch oder Englisch (nach Programmneustart), Auswahl der Werkzeuge, Standardwerte und Fensteranpassung. Einstellungen werden lokal gespeichert. Anzeigeintervalle: Standard (Temperaturen und Lüfter 2 s, Akku und System 5 s), 2 s, 5 s oder 10 s. Die Kühlungsschutzprüfung bleibt bei 2 s. Die Hardwareinventarisierung hat ein eigenes Intervall. SMART wird nicht periodisch gelesen; eine regelmäßige Messhistorie auf Datenträger gehört nicht zu V53.

## 5. Lüfter und Sicherheit
Manuelle Steuerung nur bei erkanntem Dell G15 5530 mit Treiber `alienware_wmi`, beiden Schnittstellen `fan*_boost` und Hilfsprogrammen `g15-fan-mode`, `g15-fan-set`. In der Paketinstallation ist sie absichtlich deaktiviert. Bei ungeprüften Modellen nur Überwachung.

Der Schalter wählt manuelle Steuerung oder BIOS-Regelung. Vorgaben: 5, 10, 15, 25, 50, 75 und 100 %. Schieberegler: 5–100 % in Schritten von 1 %, mit Übernehmen bestätigen. Prozentwerte sind Boost-Anforderungen für beide Lüfter, keine Anteile der tatsächlichen maximalen Drehzahl.

Bei gefährlichen oder nicht verfügbaren CPU/GPU-Temperaturen versucht die Schutzfunktion, die BIOS-Regelung wiederherzustellen. Sie funktioniert nur bei laufendem Programm mit funktionsfähigen Sensoren und Hilfsprogrammen und ersetzt keinen Hardwareschutz. Das Schließen ändert die Lüftereinstellungen nicht. Zum Beenden des manuellen Modus auf BIOS umschalten und Zustand prüfen. Modellbeschränkungen nicht umgehen.

## 6. Temperaturen, Akku und System
Temperaturen stammen von Linux-Sensoren; mehrere Einträge können denselben Sensor darstellen. Akku: Ladung, Status, Kapazität, Zustand, Zyklen, Spannung und Temperatur je nach Geräteunterstützung. Fehlende Werte lassen sich nicht zuverlässig errechnen.

Systeminformationen: Hersteller, Modell, Hauptplatine, BIOS, CPU, GPU, RAM, Laufwerke, Netzwerk, Stromversorgung, Betriebssystem und Laufzeit. Der Service Tag wird einzeln nach Systemauthentifizierung angezeigt und beim Sammelkopieren ausgelassen. Vor der Weitergabe vertrauliche Angaben und Pfade prüfen.

## 7. Laufwerke und SMART
In den Systeminformationen die detaillierte Laufwerksdiagnose öffnen. Das Systemlaufwerk wird anhand des Wurzeldateisystems `/` erkannt. Weitere Laufwerke und eingehängte Dateisysteme werden angezeigt. USB bestimmt nicht den Medientyp; ungeprüfte Typen werden gekennzeichnet.

SMART lesen führt eine begrenzte einmalige Abfrage aus, keinen Test, keine Reparatur und keine Formatierung. Das Laufwerk kann dabei aufgeweckt werden. Angezeigt werden verfügbare Zustandsdaten, Temperaturen, Betriebsstunden, Zyklen, Lebensdauerschätzung, gelesene/geschriebene Daten und Fehler. Ein erfolgreiches SMART-Ergebnis garantiert kein fehlerfreies Laufwerk. NVMe-Fehlerprotokolleinträge sind nicht mit Datenintegritätsfehlern gleichzusetzen. Lebensdauerschätzungen sind keine Garantie; zusätzliche Temperatursensoren sind herstellerabhängig.

Ergebnisse werden im Arbeitsspeicher gespeichert. Beim Trennen wird der Datensatz entfernt; nach erneutem Anschluss ist eine neue Abfrage erforderlich. V53 unterscheidet Gerätewechsel auch bei erneutem /dev/sda, sofern das System die nötigen Identitätsdaten liefert. USB-Unterstützung hängt vom Adapter ab; SATA über SAT wurde in V51 und JMicron-NVMe in V53 geprüft. Die Belegung bezieht sich auf Dateisysteme, nicht das physische Laufwerk.

In der Entwicklungsumgebung wurde das optionale Hilfsprogramm einmal installiert:
```bash
sudo bash ~/G15-Control-Center/install_g15_smart_v52.sh
```
Benötigt Python, smartmontools, sudo/visudo. Erstellt `/usr/local/bin/g15-smart-read-v52` und `/etc/sudoers.d/g15-smart-read-v52`. Bei bereits funktionierender passender Version nicht erneut installieren. Herkunft des Skripts prüfen; ohne Hilfsprogramm ist gegebenenfalls Systemauthentifizierung möglich.

## 8. Arbeitswerkzeuge
Thonny, Geany, Okteta, Terminal, Skriptordner, Taschenrechner, Bluefish, Inkscape, GIMP, SVG-Konvertierung, Gpick, Lineal, Meld, SQLite, Gitg. Nicht mitgeliefert; abhängig von der Systeminstallation. Nachinstallation erfordert Bestätigung. Verfügbarkeitsprüfungen bestätigen weder Funktion noch Berechtigungen.

## 9. Deinstallation und Fehlerbehebung
Die vollständige automatische Deinstallation ist noch nicht geprüft. Auf BIOS-Regelung umschalten, Bedienfeld beenden und Starter entfernen. Privilegierte Hilfsprogramme und sudoers-Regeln erst nach Prüfung von Eigentümer und Zweck entfernen. Gemeinsame Pakete und Benutzerdaten nicht unüberlegt löschen.

Bei Fehlern im Terminal starten und Fehlermeldung, Modell, Distribution, Kernel, Programmversion und Treiber angeben. Nicht verfügbares SMART bedeutet keinen Laufwerksdefekt. Einschränkungen der manuellen Steuerung nicht umgehen.

## 10. Prüfstatus und Planung
| Funktion | Status |
|---|---|
| V53-Desktopstart | Praktisch geprüft |
| V53-Autostart | Eingerichtet, Neustart nicht geprüft |
| Internes NVMe, externes JMicron-NVMe, USB-Wechsel | Praktisch in V53 geprüft |
| SATA-SSD/HDD über USB | In V51 geprüft |
| Manuelle G15-Steuerung | In früheren Versionen geprüft |
| V53 Englisch, weitere Distributionen, saubere DEB-Installation | Neue praktische Prüfung ausstehend |

Audit vom 17.12.2026: 55/55 simulierte Tests, keine Tests auf physischer Hardware. Dell Latitude E6410 wurde mit V37 nur zur Überwachung erprobt. Bekannter kleiner Fehler: tschechische Formulierung „2 snímačů otáček“. Planung: System-Tray, optionale Historie mit abschaltbaren Schreibvorgängen, erweiterte Dell-Kompatibilität, BIOS/UEFI-Informationen ohne automatisches Flashen, endgültiges DEB, später eventuell RPM, GitHub und öffentliche Webseite.

## 11. Urheberschaft, Lizenz und Rückmeldungen
© 2026 Miroslav Fotyi (Dejmon) – Konzept, Anforderungen und Tests. Entwickelt mit ChatGPT. Ziel: eigener Code kostenlos für nichtkommerzielle Nutzung unter Erhalt der Urheberangabe; eine endgültige öffentliche Lizenz ist noch nicht genehmigt. Externe Bibliotheken und Werkzeuge haben eigene Lizenzen. Vor Veröffentlichung müssen Lizenzbedingungen, Herkunft verteilter Bestandteile und Installationssicherheit geklärt werden. Keine Billigung durch Dell.

Kontakt: [dcc.dejmon@gmail.com](mailto:dcc.dejmon@gmail.com). Auch positive Erfahrungsberichte sind willkommen. Bitte Modell, Distribution/Kernel, Programmversion, funktionierende und nicht funktionierende Funktionen sowie Schritte zur Fehlerreproduktion angeben. Keine Passwörter, Seriennummern, Service Tags oder personenbezogenen Daten senden.

## 12. Dokumentationspflege
Alle fünf Sprachversionen bei jeder wesentlichen Programmänderung gemeinsam aktualisieren. Version, Datum, Änderung und Prüfstatus angeben.

| Revision | Datum | Änderung |
|---|---|---|
| 0.1 | 2026-12-17 | Erste V53-Dokumentation |
| 0.3 | 2026-12-18 | Fünf synchronisierte Sprachen, Audit, Lizenz und Planung |
| 0.4 | 2026-12-18 | Neuer Projektname, Website V6 (Anwendung weiterhin V53) |
