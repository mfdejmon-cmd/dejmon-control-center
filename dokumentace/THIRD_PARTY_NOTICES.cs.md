# Externí součásti

Licence DCC GPL-3.0-only se nevztahuje na externí součásti. DEB obsahuje kód v Pythonu, vlastní omezený pomocník SMART, spouštěcí a konfigurační soubory, dokumentaci a grafiku. Níže uvedené programy a knihovny nejsou přibalené; APT instaluje závislosti samostatně. DCC používá systémový Python a dynamicky načítané knihovny GI, které lze nahradit kompatibilními upravenými knihovnami. Viz COPYING a LGPL-2.1.txt.

| Systémová součást | Přehled licence |
| --- | --- |
| Python | Python Software Foundation license a historické licence — https://docs.python.org/3/license.html |
| PyGObject (python3-gi) | LGPL-2.1-or-later; některé soubory Expat — https://pygobject.gnome.org/ |
| GTK 4 | LGPL-2.1-or-later pro knihovnu; další soubory mají samostatné licence — https://gitlab.gnome.org/GNOME/gtk |
| GLib/Gio | LGPL-2.1-or-later pro knihovnu — https://gitlab.gnome.org/GNOME/glib |
| Graphene | MIT/Expat — https://github.com/ebassi/graphene |
| smartmontools | GPL-2.0-or-later a další licence jednotlivých souborů — https://www.smartmontools.org/ |
| pciutils | GPL-2.0-or-later — https://mj.ucw.cz/sw/pciutils/ |
| util-linux | Různé licence GPL, LGPL, BSD a MIT — https://github.com/util-linux/util-linux |
| polkit / pkexec | LGPL-2.0-or-later, s doplňkovými permisivními licencemi jednotlivých souborů — https://gitlab.freedesktop.org/polkit/polkit |
| xdg-utils, xdg-user-dirs | Viz licenční oznámení balíčků — https://www.freedesktop.org/ |
| wmctrl, sudo, dmidecode, flatpak, apt | Samostatné systémové nástroje s vlastními licencemi; viz oznámení instalovaných balíčků. |

Přesné licence a autorská oznámení instalovaných verzí poskytují distribuční balíčky v /usr/share/doc/<balíček>/copyright. Zdrojové kódy jsou dostupné v původních projektech a distribučních zdrojových balíčcích. Tento přehled nenahrazuje úplná licenční znění. DCC licence těchto součástí nemění. DCC je nezávislý na společnosti Dell; názvy označují kompatibilitu, nikoli podporu výrobce. Historické snímky ukazují starší rozhraní.

[COPYING](../COPYING) · [LGPL-2.1.txt](../LGPL-2.1.txt) · [LICENSE.md](../LICENSE.md) · [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
