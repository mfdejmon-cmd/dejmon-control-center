# Externí součásti / Third-party notices

DCC's GPL-3.0-only license does not apply to third-party components. The DEB contains Python application code, its own limited SMART helper, launch/configuration files, documentation and artwork; it does not bundle the external programs or shared libraries listed below. APT installs dependencies separately. The application uses system Python and dynamically loaded GI libraries; compatible modified libraries can be substituted. See COPYING and LGPL-2.1.txt; third-party terms remain unchanged.

| System component | Upstream license overview |
| --- | --- |
| Python | Python Software Foundation license and historical licenses — https://docs.python.org/3/license.html |
| PyGObject (python3-gi) | LGPL-2.1-or-later; some files Expat — https://pygobject.gnome.org/ |
| GTK 4 | LGPL-2.1-or-later for the library; other included files have separate licenses — https://gitlab.gnome.org/GNOME/gtk |
| GLib/Gio | LGPL-2.1-or-later for the library — https://gitlab.gnome.org/GNOME/glib |
| Graphene | MIT/Expat — https://github.com/ebassi/graphene |
| smartmontools | GPL-2.0-or-later and other file-specific licenses — https://www.smartmontools.org/ |
| pciutils | GPL-2.0-or-later — https://mj.ucw.cz/sw/pciutils/ |
| util-linux | Various GPL, LGPL, BSD and MIT licenses — https://github.com/util-linux/util-linux |
| polkit / pkexec | LGPL-2.0-or-later, with file-specific permissive licenses — https://gitlab.freedesktop.org/polkit/polkit |
| xdg-utils, xdg-user-dirs | See package copyright notices — https://www.freedesktop.org/ |
| wmctrl, sudo, dmidecode, flatpak, apt | Separate system tools with their own licenses; see installed package notices. |

Exact license terms and copyright notices for the installed versions are supplied by their respective distribution packages in /usr/share/doc/<package>/copyright. A copy of LGPL 2.1 accompanies DCC (LGPL-2.1.txt). The external component source code is available from the upstream projects and distribution source packages. DCC does not change the licenses of those separately installed components. The table is an overview, not a replacement for their complete licenses and file-specific notices.

DCC is independent of Dell. Product and distribution names identify hardware/software compatibility, not sponsorship. Historical screenshots show the earlier development interface.

[COPYING](../COPYING) · [LGPL-2.1.txt](../LGPL-2.1.txt) · [LICENSE.md](../LICENSE.md) · [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
