# Drittkomponenten

Die Lizenz GPL-3.0-only von DCC gilt nicht für Drittkomponenten. Das DEB enthält Python-Code, einen eigenen eingeschränkten SMART-Helfer, Start- und Konfigurationsdateien, Dokumentation und Grafiken. Die unten aufgeführten Programme und Bibliotheken sind nicht enthalten; APT installiert Abhängigkeiten separat. DCC verwendet System-Python und dynamisch geladene GI-Bibliotheken, die durch kompatible modifizierte Bibliotheken ersetzt werden können. Siehe COPYING und LGPL-2.1.txt.

| Systemkomponente | Lizenzübersicht |
| --- | --- |
| Python | Python Software Foundation license und historische Lizenzen — https://docs.python.org/3/license.html |
| PyGObject (python3-gi) | LGPL-2.1-or-later; einige Dateien Expat — https://pygobject.gnome.org/ |
| GTK 4 | LGPL-2.1-or-later für die Bibliothek; weitere Dateien haben eigene Lizenzen — https://gitlab.gnome.org/GNOME/gtk |
| GLib/Gio | LGPL-2.1-or-later für die Bibliothek — https://gitlab.gnome.org/GNOME/glib |
| Graphene | MIT/Expat — https://github.com/ebassi/graphene |
| smartmontools | GPL-2.0-or-later und weitere dateispezifische Lizenzen — https://www.smartmontools.org/ |
| pciutils | GPL-2.0-or-later — https://mj.ucw.cz/sw/pciutils/ |
| util-linux | Verschiedene GPL-, LGPL-, BSD- und MIT-Lizenzen — https://github.com/util-linux/util-linux |
| polkit / pkexec | LGPL-2.0-or-later, mit dateispezifischen freizügigen Lizenzen — https://gitlab.freedesktop.org/polkit/polkit |
| xdg-utils, xdg-user-dirs | Siehe Lizenzhinweise der Pakete — https://www.freedesktop.org/ |
| wmctrl, sudo, dmidecode, flatpak, apt | Separate Systemwerkzeuge mit eigenen Lizenzen; siehe Hinweise der installierten Pakete. |

Die genauen Lizenzen und Urheberrechtshinweise der installierten Versionen stehen in den Distributionspaketen unter /usr/share/doc/<Paket>/copyright. Quellcode ist bei den Originalprojekten und in Quellpaketen der Distribution verfügbar. Die Übersicht ersetzt nicht die vollständigen Lizenztexte. DCC ändert die Lizenzen dieser Komponenten nicht. DCC ist unabhängig von Dell; Produktnamen bezeichnen Kompatibilität, keine Unterstützung. Historische Bildschirmfotos zeigen die frühere Oberfläche.

[COPYING](../COPYING) · [LGPL-2.1.txt](../LGPL-2.1.txt) · [LICENSE.md](../LICENSE.md) · [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
