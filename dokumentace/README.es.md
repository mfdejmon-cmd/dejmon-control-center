# Dejmon Control Center — Documentación de la versión 1.0.0

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Funciones y compatibilidad
Temperaturas, velocidad de ventiladores, batería, sistema, discos, SMART a petición, lanzador y bandeja del sistema. Interfaz en checo e inglés. V57 probada en Dell G15 5530 / Zorin OS 18.2 (X11), incluido inicio tras reiniciar; el icono abre un menú Mostrar/Ocultar/Salir. DEB Test 1 instalado correctamente en Dell Latitude E6410 / Linux Mint 22.3: 8 mediciones de temperatura, 1 ventilador, batería, sistema, SMART SSD SATA tras autenticación, lanzador y bandeja (clic directo restaura ventana). Inicio automático del DEB sin probar. RC1 instalada correctamente en el E6410; un administrador local activo leyó SMART del SSD SATA sin contraseña. DEB final 1.0.0 probado correctamente en Dell G15 5530: instalación, inicio, SMART sin contraseña, bandeja e inicio automático configurado manualmente.

## Instalación e inicio
Requiere distribución basada en Debian/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 y dependencias APT. Si se ejecuta la aplicación G15 original, restablezca primero la refrigeración automática del BIOS y ciérrela. Ejecute como usuario normal.

```bash
sudo apt install ./dejmon-control-center_1.0.0_all.deb
dejmon-control-center
```

## Seguridad
1.0.0 solo monitoriza; no modifica ventiladores ni BIOS. SMART a petición; puede activar discos. Asistente limitado con acción Polkit específica: administradores locales activos del grupo sudo sin contraseña, otros según autenticación del sistema. Requiere diskseq del núcleo; solo discos SATA/SCSI sd* y NVMe completos con controladores disponibles. Algunos puentes USB pueden no funcionar. SMART no garantiza fiabilidad; un error puede conservar datos anteriores marcados.

## Desinstalación y configuración
Configuración en ~/.config/dejmon-control-center-test/ (o XDG_CONFIG_HOME). --minimized oculta solo tras confirmar el registro de la bandeja. DEB no activa inicio automático. La desinstalación elimina también el asistente SMART y archivos Polkit; la configuración personal permanece.
Se conserva el nombre del directorio de configuración para mantener los ajustes de RC1.

```bash
sudo apt remove dejmon-control-center
```

## Licencia
DCC Non-commercial License 1.0: uso no comercial gratuito y redistribución de copias sin modificar con atribución y licencia; distribución de modificaciones y uso comercial requieren autorización escrita. Los componentes externos conservan sus licencias. Véanse ../LICENSE.md y ../THIRD_PARTY_NOTICES.md. DCC es independiente y no está avalado por Dell. Comentarios: modelo, distribución, núcleo, versión y resultado; no envíe contraseñas ni números de serie.
