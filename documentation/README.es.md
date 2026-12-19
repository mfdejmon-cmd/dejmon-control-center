# Dejmon Control Center — 1.0.3

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Funciones y compatibilidad
Temperaturas, velocidad de ventiladores, batería, sistema, discos, SMART a petición, lanzador y bandeja del sistema. Interfaz en checo e inglés. V57 probada en Dell G15 5530 / Zorin OS 18.2 (X11), incluido inicio tras reiniciar; el icono abre un menú Mostrar/Ocultar/Salir. DEB Test 1 instalado correctamente en Dell Latitude E6410 / Linux Mint 22.3: 8 mediciones de temperatura, 1 ventilador, batería, sistema, SMART SSD SATA tras autenticación, lanzador y bandeja (clic directo restaura ventana). Inicio automático del DEB sin probar. RC1 instalada correctamente en el E6410; un administrador local activo leyó SMART del SSD SATA sin contraseña. La versión 1.0.0 se verificó en el G15: instalación, SMART sin contraseña, bandeja e inicio automático configurado por el usuario. El 19/12/2026 se verificó en el G15 la versión de prueba 1.0.1: regulación 5–100 %, cambio al BIOS y retorno automático al cerrar normalmente. El código de control probado se conserva en 1.0.1. La versión 1.0.1 no se probó en E6410.

## Instalación e inicio
Requiere distribución basada en Debian/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 y dependencias APT. Si se ejecuta la aplicación G15 original, restablezca primero la refrigeración automática del BIOS y ciérrela. Ejecute como usuario normal.

```bash
sudo apt install ./dejmon-control-center_1.0.3_all.deb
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
GNU GPL v3.0 (GPL-3.0-only): software libre, incluido el uso comercial, modificación y distribución según GPL v3. Licencia completa en COPYING; los componentes externos conservan sus licencias (THIRD_PARTY_NOTICES.md). Autor Miroslav Fotyi (Dejmon), desarrollado con ayuda de ChatGPT. Independiente de Dell.

## Comentarios y diagnóstico
En Ajustes, elija **Feedback and diagnostics**. Revise la vista previa completa antes de compartir. El ZIP contiene únicamente diagnostics.json con datos públicos del hardware y sistema, temperaturas, baterías, número de discos, refrigeración, hasta 50 eventos DCC predefinidos y descripción opcional (máx. 4000 caracteres). Novedades: ID aleatorio persistente del perfil DCC, ID aleatorio del informe, modelo y fecha y hora con desfase UTC. El nombre del equipo es opcional (desactivado por defecto; puede contener datos personales). El nombre del ZIP y el asunto se generan automáticamente. Elija **Save ZIP…** o **Prepare email…**, guarde el adjunto y compruebe el borrador, destinatario y adjunto. Si el cliente de correo no incorpora el adjunto, adjunte manualmente el ZIP guardado a un mensaje a dcc.dejmon@gmail.com. DCC no envía nada por sí solo. Sin números de serie, direcciones IP/MAC, contraseñas, registros brutos ni nuevas consultas SMART, acceso root o cambios de refrigeración. Los datos ausentes son null o listas vacías.
1.0.3 conserva los botones compactos y el borrador de correo de TEST 1. Diagnóstico (esquema 3): datos de batería, modelos y tamaños de discos, SMART leído manualmente antes, nombres de gráficas y marcas temporales de los últimos 50 eventos. La salud de batería estima la capacidad completa respecto a la de diseño, no la carga actual. SMART incluye la hora de lectura; no hay una nueva consulta.

La pérdida del icono mantiene diez segundos de margen. Si vuelve, la ventana sigue oculta. Si la pérdida persiste, 1.0.3 solicita una ventana minimizada en la barra de tareas sin llamar a present(); si falla la restauración, muestra la ventana para mantener DCC accesible. Depende del gestor de ventanas; la aparición inesperada tras desbloquear Zorin aún no se ha verificado en la práctica. La causa original no está confirmada. Se conservan la apertura manual y las alertas de protección. Refrigeración, protección, autorización SMART y BIOS no cambian.

**Prepare email…** abre un borrador y reutiliza un ZIP guardado sin cambios. Compruebe destinatario y adjunto y envíe manualmente. El inicio no confirma la entrega.
