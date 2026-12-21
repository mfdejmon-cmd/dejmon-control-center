# Composants tiers

La licence GPL-3.0-only de DCC ne s’applique pas aux composants tiers. Le DEB contient le code Python, son propre utilitaire SMART limité, les fichiers de lancement et de configuration, la documentation et les graphismes. Il n’inclut pas les programmes et bibliothèques ci-dessous ; APT installe les dépendances séparément. DCC utilise Python système et des bibliothèques GI chargées dynamiquement, remplaçables par des versions modifiées compatibles. Voir COPYING et LGPL-2.1.txt.

| Composant système | Aperçu de la licence |
| --- | --- |
| Python | Python Software Foundation license et licences historiques — https://docs.python.org/3/license.html |
| PyGObject (python3-gi) | LGPL-2.1-or-later; certains fichiers Expat — https://pygobject.gnome.org/ |
| GTK 4 | LGPL-2.1-or-later pour la bibliothèque ; autres fichiers sous licences distinctes — https://gitlab.gnome.org/GNOME/gtk |
| GLib/Gio | LGPL-2.1-or-later pour la bibliothèque — https://gitlab.gnome.org/GNOME/glib |
| Graphene | MIT/Expat — https://github.com/ebassi/graphene |
| smartmontools | GPL-2.0-or-later et autres licences propres aux fichiers — https://www.smartmontools.org/ |
| pciutils | GPL-2.0-or-later — https://mj.ucw.cz/sw/pciutils/ |
| util-linux | Diverses licences GPL, LGPL, BSD et MIT — https://github.com/util-linux/util-linux |
| polkit / pkexec | LGPL-2.0-or-later, avec des licences permissives propres aux fichiers — https://gitlab.freedesktop.org/polkit/polkit |
| xdg-utils, xdg-user-dirs | Voir les mentions de licence des paquets — https://www.freedesktop.org/ |
| wmctrl, sudo, dmidecode, flatpak, apt | Outils système distincts sous leurs propres licences ; voir les mentions des paquets installés. |

Les licences et mentions exactes des versions installées sont fournies par les paquets de distribution dans /usr/share/doc/<paquet>/copyright. Les sources sont disponibles auprès des projets d’origine et dans les paquets sources de la distribution. Ce tableau ne remplace pas les textes complets. DCC ne modifie pas les licences de ces composants. DCC est indépendant de Dell ; les noms indiquent la compatibilité, non le parrainage. Les anciennes captures montrent l’interface historique.

[COPYING](../COPYING) · [LGPL-2.1.txt](../LGPL-2.1.txt) · [LICENSE.md](../LICENSE.md) · [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
