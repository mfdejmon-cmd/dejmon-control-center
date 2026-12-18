# Dejmon Control Center for Linux
**Documentación de usuario y técnica – V53**  
Revisión 0.4 | 18/12/2026  
Autor: **Miroslav Fotyi (Dejmon)** | Desarrollado con ChatGPT

[Čeština](README.cs.md) · [English](README.en.md) · [Deutsch](README.de.md) · [Français](README.fr.md) · [Español](README.es.md)

## 1. Introducción
Panel no oficial de Linux para supervisar hardware, refrigeración y abrir herramientas de trabajo. Desarrollado inicialmente para Dell G15 5530. V53 es una versión de desarrollo, no una versión pública 1.0. Este proyecto independiente no es un producto de Dell. El nuevo nombre del proyecto es Dejmon Control Center (DCC). V53 y las capturas originales aún llevan el nombre anterior G15 Control Center; está previsto cambiar el nombre de la aplicación.

## 2. Requisitos y compatibilidad
V53 se ha probado en la práctica en Dell G15 5530, Zorin OS 18.2, x86_64, X11. En otros modelos solo se permite la supervisión según la compatibilidad de los controladores Linux. Wayland y otras distribuciones todavía no se han probado en la práctica.

| Paquetes | Finalidad |
|---|---|
| python3 (>= 3.10), python3-gi | Python y PyGObject |
| gir1.2-gtk-4.0, gir1.2-graphene-1.0 | Interfaz gráfica |
| pciutils, util-linux | PCI, unidades |
| xdg-utils, xdg-user-dirs | Abrir carpetas de usuario |
| wmctrl | Colocación de ventanas X11 |
| sudo, pkexec | Operaciones privilegiadas seleccionadas |
| smartmontools | SMART |
| dmidecode | Información adicional del hardware |
| apt, flatpak | Aplicaciones de trabajo |

Las cuatro primeras filas son las dependencias del paquete DEB propuesto. Las demás herramientas admiten funciones concretas. Se encontraron los 15 paquetes en el sistema Zorin de pruebas; su disponibilidad en un repositorio no demuestra compatibilidad.

## 3. Inicio e instalación
En el entorno de desarrollo ya configurado:
```bash
python3 ~/G15-Control-Center/main_upraveny_v53_panel.py
```
Añadir `--minimized` para iniciar minimizado. Dependencias gráficas básicas en Debian/Ubuntu:
```bash
sudo apt install python3 python3-gi gir1.2-gtk-4.0 gir1.2-graphene-1.0
```
No es una instalación completa en un equipo nuevo. Existe un borrador de DEB limitado a la supervisión; una instalación limpia aún no se ha verificado en la práctica. No se ha publicado un instalador público ni una licencia pública definitiva. No ejecutar toda la interfaz como root. Los lanzadores y el inicio automático existentes apuntan a V53.

## 4. Panel y ajustes
Checo o inglés (tras reiniciar el programa), selección de herramientas, restauración de valores predeterminados y personalización de ventanas. Los ajustes se guardan localmente. Intervalos de visualización: predeterminado (temperaturas y ventiladores 2 s, batería y sistema 5 s), 2 s, 5 s o 10 s. La comprobación de protección de refrigeración permanece en 2 s. El inventario tiene su propio intervalo. SMART no se lee periódicamente; el historial periódico de mediciones en disco no forma parte de V53.

## 5. Ventiladores y seguridad
Control manual solo en un Dell G15 5530 reconocido con el controlador `alienware_wmi`, ambas interfaces `fan*_boost` y los auxiliares `g15-fan-mode`, `g15-fan-set`. Se desactiva de forma intencionada en la instalación mediante paquete. En modelos no verificados solo se permite supervisión.

El interruptor selecciona modo manual o control BIOS. Preajustes: 5, 10, 15, 25, 50, 75 y 100 %. Deslizador: 5–100 % en pasos de 1 %, confirmado con Aplicar. Los porcentajes son solicitudes de boost para ambos ventiladores, no porcentajes de las RPM máximas reales.

Ante temperaturas CPU/GPU peligrosas o no disponibles, la protección intenta restaurar el control BIOS. Solo funciona con el programa en ejecución y con sensores y auxiliares operativos; no sustituye la protección de hardware. Cerrar el programa no cambia los ajustes de ventilación. Para salir del modo manual, cambiar a BIOS y verificar el estado. No eludir las restricciones del modelo.

## 6. Temperaturas, batería y sistema
Las temperaturas proceden de sensores Linux; varias entradas pueden representar el mismo sensor. Batería: carga, estado, capacidad, salud, ciclos, tensión y temperatura según el dispositivo. Los datos ausentes no se pueden reconstruir de forma fiable.

Información del sistema: fabricante, modelo, placa, BIOS, CPU, GPU, RAM, discos, red, alimentación, sistema y tiempo de funcionamiento. El Service Tag se muestra por separado tras autenticación del sistema y queda excluido de la copia masiva. Revisar datos sensibles y rutas antes de compartirlos.

## 7. Unidades y SMART
Abrir el diagnóstico detallado de unidades desde Información del sistema. El disco del sistema se identifica mediante el sistema de archivos raíz `/`. Se muestran otras unidades y sistemas de archivos montados. USB no determina el tipo de soporte; se indican los tipos no verificados.

Leer SMART realiza una lectura puntual limitada, no una prueba, reparación ni formateo. Puede despertar la unidad. Muestra los datos disponibles de estado, temperaturas, horas de funcionamiento, ciclos, estimación de vida útil, datos leídos/escritos y errores. Un resultado SMART satisfactorio no garantiza una unidad sin fallos. Las entradas del registro de errores NVMe no equivalen a errores de integridad de datos. Una estimación de vida útil no es una garantía; los sensores adicionales dependen del fabricante.

Los resultados se guardan en memoria. Al desconectar se elimina el registro; al reconectar se requiere una nueva lectura. V53 distingue sustituciones aunque se reutilice /dev/sda si el sistema proporciona la identidad necesaria. La compatibilidad USB depende del adaptador; SATA mediante SAT se probó en V51 y NVMe JMicron en V53. La ocupación se refiere al sistema de archivos, no a la unidad física.

El auxiliar opcional se instaló una sola vez en el entorno de desarrollo existente:
```bash
sudo bash ~/G15-Control-Center/install_g15_smart_v52.sh
```
Requiere Python, smartmontools, sudo/visudo. Crea `/usr/local/bin/g15-smart-read-v52` y `/etc/sudoers.d/g15-smart-read-v52`. No es necesario reinstalar si ya funciona la versión correspondiente. Verificar el origen del script; sin auxiliar puede utilizarse la autenticación del sistema si está disponible.

## 8. Herramientas de trabajo
Thonny, Geany, Okteta, terminal, carpeta de scripts, calculadora, Bluefish, Inkscape, GIMP, conversión SVG, Gpick, regla, Meld, SQLite, Gitg. No están incluidas en el programa; dependen de la instalación del sistema. La instalación requiere confirmación. Comprobar disponibilidad no garantiza el funcionamiento ni los permisos.

## 9. Desinstalación y resolución de problemas
La desinstalación automática completa aún no se ha verificado. Cambiar a BIOS, cerrar el panel y eliminar sus lanzadores. Retirar auxiliares privilegiados y reglas sudoers solo tras comprobar su propietario y finalidad. No eliminar a ciegas paquetes compartidos ni datos del usuario.

Ante un error, iniciar desde un terminal y anotar mensaje, modelo, distribución, núcleo, versión del programa y controladores. SMART no disponible no implica un disco averiado. No eludir las restricciones del control manual.

## 10. Verificación y desarrollo previsto
| Función | Estado |
|---|---|
| Inicio de V53 desde el escritorio | Verificado en la práctica |
| Inicio automático V53 | Configurado, reinicio no verificado |
| NVMe interno, NVMe JMicron externo, sustitución USB | Verificado en V53 |
| SSD/HDD SATA mediante USB | Verificado en V51 |
| Control manual G15 | Verificado en versiones anteriores |
| Inglés V53, otras distribuciones, instalación DEB limpia | Nueva verificación práctica pendiente |

Auditoría del 17/12/2026: 55/55 pruebas simuladas, no pruebas en hardware físico. Dell Latitude E6410 se probó con V37 solo para supervisión. Defecto menor conocido: frase checa «2 snímačů otáček». Plan: bandeja del sistema, historial opcional con escritura en disco desactivable, mayor compatibilidad Dell, información BIOS/UEFI sin actualización automática de firmware, DEB definitivo, posiblemente RPM más adelante, GitHub y sitio web público.

## 11. Autoría, licencia y comentarios
© 2026 Miroslav Fotyi (Dejmon) – diseño, requisitos y pruebas. Desarrollado con ChatGPT. Objetivo: código propio gratuito para uso no comercial conservando la atribución; no se ha aprobado una licencia pública definitiva. Las bibliotecas y herramientas externas tienen licencias propias. Antes de publicar deben resolverse las condiciones de licencia, el origen de los componentes distribuidos y la seguridad de instalación. Sin aprobación oficial de Dell.

Contacto: [dcc.dejmon@gmail.com](mailto:dcc.dejmon@gmail.com). También se agradecen experiencias positivas. Indicar modelo, distribución/núcleo, versión del programa, funciones que funcionan o fallan y pasos para reproducir errores. No enviar contraseñas, números de serie, Service Tags ni datos personales.

## 12. Mantenimiento de la documentación
Actualizar juntas las cinco versiones lingüísticas con cada cambio importante del programa. Indicar versión, fecha, cambio y estado de verificación.

| Revisión | Fecha | Cambio |
|---|---|---|
| 0.1 | 2026-12-17 | Primera documentación V53 |
| 0.3 | 2026-12-18 | Cinco idiomas sincronizados, auditoría, licencia y plan |
| 0.4 | 2026-12-18 | Nuevo nombre del proyecto, web V6 (aplicación aún V53) |
