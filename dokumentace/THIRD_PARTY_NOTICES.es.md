# Componentes de terceros

La licencia GPL-3.0-only de DCC no se aplica a componentes externos. El DEB contiene código Python, su propio asistente SMART limitado, archivos de inicio y configuración, documentación y gráficos. No incluye los programas y bibliotecas enumerados; APT instala las dependencias por separado. DCC utiliza Python del sistema y bibliotecas GI cargadas dinámicamente que pueden sustituirse por versiones modificadas compatibles. Véanse COPYING y LGPL-2.1.txt.

| Componente del sistema | Resumen de licencia |
| --- | --- |
| Python | Python Software Foundation license y licencias históricas — https://docs.python.org/3/license.html |
| PyGObject (python3-gi) | LGPL-2.1-or-later; algunos archivos Expat — https://pygobject.gnome.org/ |
| GTK 4 | LGPL-2.1-or-later para la biblioteca; otros archivos tienen licencias propias — https://gitlab.gnome.org/GNOME/gtk |
| GLib/Gio | LGPL-2.1-or-later para la biblioteca — https://gitlab.gnome.org/GNOME/glib |
| Graphene | MIT/Expat — https://github.com/ebassi/graphene |
| smartmontools | GPL-2.0-or-later y otras licencias específicas por archivo — https://www.smartmontools.org/ |
| pciutils | GPL-2.0-or-later — https://mj.ucw.cz/sw/pciutils/ |
| util-linux | Diversas licencias GPL, LGPL, BSD y MIT — https://github.com/util-linux/util-linux |
| polkit / pkexec | LGPL-2.0-or-later, con licencias permisivas específicas por archivo — https://gitlab.freedesktop.org/polkit/polkit |
| xdg-utils, xdg-user-dirs | Consulte los avisos de licencia de los paquetes — https://www.freedesktop.org/ |
| wmctrl, sudo, dmidecode, flatpak, apt | Herramientas independientes con sus propias licencias; consulte los avisos de los paquetes instalados. |

Las licencias y avisos exactos de las versiones instaladas se incluyen en los paquetes de la distribución en /usr/share/doc/<paquete>/copyright. El código fuente está disponible en los proyectos originales y los paquetes fuente de la distribución. Este resumen no sustituye los textos completos. DCC no cambia las licencias de estos componentes. DCC es independiente de Dell; los nombres indican compatibilidad, no patrocinio. Las capturas históricas muestran la interfaz anterior.

[COPYING](../COPYING) · [LGPL-2.1.txt](../LGPL-2.1.txt) · [LICENSE.md](../LICENSE.md) · [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
