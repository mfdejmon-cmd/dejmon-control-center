# Dejmon Control Center — 1.0.2

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Funciones y compatibilidad
Temperaturas, velocidad de ventiladores, batería, sistema, discos, SMART a petición, lanzador y bandeja del sistema. Interfaz en checo e inglés. V57 probada en Dell G15 5530 / Zorin OS 18.2 (X11), incluido inicio tras reiniciar; el icono abre un menú Mostrar/Ocultar/Salir. DEB Test 1 instalado correctamente en Dell Latitude E6410 / Linux Mint 22.3: 8 mediciones de temperatura, 1 ventilador, batería, sistema, SMART SSD SATA tras autenticación, lanzador y bandeja (clic directo restaura ventana). Inicio automático del DEB sin probar. RC1 instalada correctamente en el E6410; un administrador local activo leyó SMART del SSD SATA sin contraseña. La versión 1.0.0 se verificó en el G15: instalación, SMART sin contraseña, bandeja e inicio automático configurado por el usuario. El 19/12/2026 se verificó en el G15 la versión de prueba 1.0.1: regulación 5–100 %, cambio al BIOS y retorno automático al cerrar normalmente. El código de control probado se conserva en 1.0.1. La versión 1.0.1 no se probó en E6410.

## Instalación e inicio
Requiere distribución basada en Debian/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 y dependencias APT. Si se ejecuta la aplicación G15 original, restablezca primero la refrigeración automática del BIOS y ciérrela. Ejecute como usuario normal.

```bash
sudo apt install ./dejmon-control-center_1.0.2_all.deb
dejmon-control-center
```

## Seguridad
Control manual solo en Dell G15 5530 con alienware_wmi y administrador sudo local activo. Inicia con solicitud boost del 100 %, no RPM exactas. Un servicio independiente intenta restablecer refrigeración automática (balanced) ante temperatura alta, sensores ausentes o pérdida de confirmación durante 10 segundos. Detener la carga si falla. La recuperación ante fallo, sobrecalentamiento o pérdida de sensores se probó en simulación, no en hardware real. Antes de actualizar o desinstalar, restablezca el control BIOS y cierre DCC. Otros modelos solo monitorización. SMART a petición; puede activar discos. Asistente limitado con acción Polkit específica: administradores locales activos del grupo sudo sin contraseña, otros según autenticación del sistema. Requiere diskseq del núcleo; solo discos SATA/SCSI sd* y NVMe completos con controladores disponibles. Algunos puentes USB pueden no funcionar. SMART no garantiza fiabilidad; un error puede conservar datos anteriores marcados.

## Desinstalación y configuración
Configuración en ~/.config/dejmon-control-center-test/ (o XDG_CONFIG_HOME). --minimized oculta solo tras confirmar el registro de la bandeja. DEB no activa inicio automático. La desinstalación elimina también los asistentes SMART y de refrigeración, el servicio y archivos Polkit; la configuración personal permanece.
Se conserva el nombre del directorio de configuración para mantener los ajustes de RC1.

```bash
sudo apt remove dejmon-control-center
```

## Licencia
DCC Non-commercial License 1.0: uso no comercial gratuito y redistribución de copias sin modificar con atribución y licencia; distribución de modificaciones y uso comercial requieren autorización escrita. Los componentes externos conservan sus licencias. Véanse LICENSE.md y THIRD_PARTY_NOTICES.md. DCC es independiente y no está avalado por Dell. Comentarios: modelo, distribución, núcleo, versión y resultado; no envíe contraseñas ni números de serie.

## Comentarios y diagnóstico
En Ajustes, elija **Feedback and diagnostics**. La captura puntual incluye nombres y modelos públicos de hardware, sistema, temperaturas, velocidades de ventiladores, baterías, número de discos, estado del servicio de protección, disponibilidad del control manual y hasta 50 eventos DCC predefinidos desde el inicio. No realiza solicitudes SMART adicionales ni requiere privilegios de root ni cambia la refrigeración. No exporta números de serie, direcciones IP/MAC, nombres de equipo o usuario, rutas privadas, contraseñas ni registros brutos del sistema. La descripción opcional admite hasta 4000 caracteres; no incluya datos personales. Revise la vista previa JSON completa y guarde el ZIP. El archivo contiene únicamente esa vista en diagnostics.json. No se envía nada automáticamente; puede adjuntar el ZIP manualmente a un correo a dcc.dejmon@gmail.com. Los valores ausentes aparecen como null o listas vacías.
La versión 1.0.2 conserva un plazo de diez segundos si se pierde temporalmente el registro de la bandeja mientras la ventana está oculta. Si vuelve el icono, la ventana sigue oculta; si no, se muestra. **Problema conocido:** en el G15 5530 con Zorin OS 18.2, la ventana siguió apareciendo inesperadamente tras reactivar o desbloquear la pantalla en TEST 1. No se han confirmado la causa ni su aparición en otros sistemas. En el E6410 con Mint 22.3 y la antigua RC1, el icono permaneció en la bandeja, pero la restauración de la ventana se retrasó. La versión 1.0.2 no se ha probado en el E6410. La exportación de diagnóstico TEST 1 del G15 creó un ZIP legible con descripción; la versión final conserva el código funcional. La refrigeración, la protección y SMART no cambian respecto a 1.0.1. No se modifica la BIOS.
