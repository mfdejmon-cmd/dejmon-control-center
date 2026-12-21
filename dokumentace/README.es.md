# Dejmon Control Center — 1.0.6

© 2026 Miroslav Fotyi (Dejmon) · ChatGPT · dcc.dejmon@gmail.com

## Funciones y compatibilidad
Temperaturas, velocidad de ventiladores, batería, sistema, discos, SMART a petición, lanzador y bandeja del sistema. Interfaz en checo e inglés. V57 probada en Dell G15 5530 / Zorin OS 18.2 (X11), incluido inicio tras reiniciar; el icono abre un menú Mostrar/Ocultar/Salir. DEB Test 1 instalado correctamente en Dell Latitude E6410 / Linux Mint 22.3: 8 mediciones de temperatura, 1 ventilador, batería, sistema, SMART SSD SATA tras autenticación, lanzador y bandeja (clic directo restaura ventana). Inicio automático del DEB sin probar. RC1 instalada correctamente en el E6410; un administrador local activo leyó SMART del SSD SATA sin contraseña. La versión 1.0.0 se verificó en el G15: instalación, SMART sin contraseña, bandeja e inicio automático configurado por el usuario. El 19/12/2026 se verificó en el G15 la versión de prueba 1.0.1: regulación 5–100 %, cambio al BIOS y retorno automático al cerrar normalmente. El código de control probado se conserva en 1.0.1. La versión 1.0.1 no se probó en E6410.

## Instalación e inicio
Requiere distribución basada en Debian/Ubuntu, Python ≥ 3.10, GTK ≥ 4.8 y dependencias APT. Si se ejecuta la aplicación G15 original, restablezca primero la refrigeración automática del BIOS y ciérrela. Ejecute como usuario normal.

```bash
sudo apt install ./dejmon-control-center_1.0.6_all.deb
dejmon-control-center
```

## Seguridad
Control manual solo en Dell G15 5530 con alienware_wmi y administrador sudo local activo. Inicia con solicitud boost del 100 %, no RPM exactas. Con temperatura alta el servicio independiente solicita boost máximo (255, 100 %) y bloquea valores inferiores hasta que baje la temperatura. Si faltan sensores, falla el controlador, hay cero RPM tras el periodo de arranque a máxima potencia o se pierde la confirmación durante 10 segundos, intenta restablecer la refrigeración automática (balanced). Detener la carga si falla. La recuperación ante fallo, sobrecalentamiento o pérdida de sensores se probó en simulación, no en hardware real. Antes de actualizar o desinstalar, restablezca el control BIOS y cierre DCC. Otros modelos solo monitorización. SMART a petición; puede activar discos. Asistente limitado con acción Polkit específica: administradores locales activos del grupo sudo sin contraseña, otros según autenticación del sistema. Requiere diskseq del núcleo; solo discos SATA/SCSI sd* y NVMe completos con controladores disponibles. Algunos puentes USB pueden no funcionar. SMART no garantiza fiabilidad; un error puede conservar datos anteriores marcados.

## Desinstalación y configuración
Configuración en ~/.config/dejmon-control-center-test/ (o XDG_CONFIG_HOME). --minimized oculta solo tras confirmar el registro de la bandeja. DEB no activa inicio automático. La desinstalación elimina también los asistentes SMART y de refrigeración, el servicio y archivos Polkit; la configuración personal permanece.
Se conserva el nombre del directorio de configuración para mantener los ajustes de RC1.

```bash
sudo apt remove dejmon-control-center
```

## Licencia
GNU GPL v3.0 (GPL-3.0-only): software libre, incluido el uso comercial, modificación y distribución según GPL v3. Licencia completa en COPYING; los componentes externos conservan sus licencias (THIRD_PARTY_NOTICES.md). Autor Miroslav Fotyi (Dejmon), desarrollado con ayuda de ChatGPT. Independiente de Dell.

## Comentarios y diagnóstico
En Ajustes, elija **Feedback and diagnostics**. Revise la vista previa completa antes de compartir. El ZIP contiene únicamente diagnostics.json con datos públicos del hardware y sistema, temperaturas, baterías, número de discos, refrigeración, hasta 50 eventos DCC predefinidos y descripción opcional (máx. 4000 caracteres). Novedades: ID aleatorio persistente del perfil DCC, ID aleatorio del informe, modelo y fecha y hora con desfase UTC. El nombre del equipo es opcional (activado por defecto; puede contener datos personales). El nombre del ZIP y el asunto se generan automáticamente. Elija **Save ZIP…** o **Prepare email…**, guarde el adjunto y compruebe el borrador, destinatario y adjunto. Si el cliente de correo no incorpora el adjunto, adjunte manualmente el ZIP guardado a un mensaje a dcc.dejmon@gmail.com. DCC no envía nada por sí solo. Sin números de serie, direcciones IP/MAC, contraseñas, registros brutos ni nuevas consultas SMART, acceso root o cambios de refrigeración. Los datos ausentes son null o listas vacías.
1.0.3 conserva los botones compactos y el borrador de correo de TEST 1. Diagnóstico (esquema 3): datos de batería, modelos y tamaños de discos, SMART leído manualmente antes, nombres de gráficas y marcas temporales de los últimos 50 eventos. La salud de batería estima la capacidad completa respecto a la de diseño, no la carga actual. SMART incluye la hora de lectura; no hay una nueva consulta.

La pérdida del icono mantiene diez segundos de margen. Si vuelve, la ventana sigue oculta. Si la pérdida persiste, 1.0.3 solicita una ventana minimizada en la barra de tareas sin llamar a present(); si falla la restauración, muestra la ventana para mantener DCC accesible. Depende del gestor de ventanas; la aparición inesperada tras desbloquear Zorin aún no se ha verificado en la práctica. La causa original no está confirmada. Se conservan la apertura manual y las alertas de protección. Refrigeración, protección, autorización SMART y BIOS no cambian.

**Prepare email…** abre un borrador y reutiliza un ZIP guardado sin cambios. Compruebe destinatario y adjunto y envíe manualmente. El inicio no confirma la entrega.


## 1.0.4 – restauración y diagnóstico
Tras confirmar el control manual, **After restart ⚠** guarda el porcentaje y crea una entrada de inicio automático del usuario. DCC se inicia después de iniciar sesión y restaura como máximo una vez por arranque de Linux, solo con hardware compatible, perfil automático y temperaturas seguras. No mantiene el control manual antes del inicio de sesión ni con DCC detenido. La protección independiente, las autorizaciones y los límites térmicos no cambian. Si DCC detecta una intervención de protección, el retorno a BIOS o un fallo de restauración, elimina la preferencia. Desactivar la opción elimina solo su entrada de inicio. El 5–100 % es una solicitud, no RPM exactas.
El nombre del equipo aparece seleccionado por defecto en la vista previa y puede desmarcarse. Encabeza el nombre ZIP y el asunto del correo junto al modelo, fecha y hora e ID aleatorios. No hay envío automático.
El 21 de diciembre de 2026 se comprobó la versión previa 1.0.4~test1 en un Dell G15 5530 con Zorin OS 18.2: restauración de la solicitud del 25 % tras reiniciar, servicio de protección activo, ZIP de diagnóstico identificado y correo recibido con asunto y adjunto correctos. La versión final 1.0.4 solo cambia la etiqueta (texto blanco de alto contraste), la versión y la documentación; la regulación y protección no cambian. Las situaciones de emergencia se probaron en simulación, no en hardware físico. El 21 de diciembre de 2026 se confirmó en el Dell G15 la legibilidad del texto blanco corregido de After restart. Sin actualización de BIOS.

## 1.0.5 – documentación y metadatos del catálogo
Esta versión declara GPL-3.0-only en AppStream e incluye documentación y descripciones del catálogo en checo, inglés, alemán, español y francés. El control de ventiladores, la protección y el diagnóstico no cambian respecto a 1.0.4; no incluye actualización del BIOS. La visualización de los datos AppStream depende del instalador local.

Desarrollo: ejecute `./build-and-test.sh` en el archivo de fuentes extraído. Ejecuta pruebas simuladas y genera el DEB sin controlar ventiladores reales. El archivo incluye todo el árbol de instalación y los scripts de pruebas.

## Licencia y avisos de componentes de terceros
El código original y los gráficos de DCC se distribuyen bajo GNU GPL únicamente versión 3 (GPL-3.0-only). Se permiten el uso, la modificación y el uso comercial según sus condiciones. La redistribución debe cumplir la GPL v3, incluida la entrega del código fuente correspondiente cuando proceda. Sin garantía en la medida permitida por la ley.

El texto de licencia vinculante está en COPYING. LGPL-2.1.txt contiene el texto original de LGPL 2.1 para bibliotecas externas. El sistema instala por separado los componentes de terceros; consulte THIRD_PARTY_NOTICES.md para la lista y los enlaces a sus proyectos. Los textos y avisos originales siguen siendo los autorizados.

Proyecto independiente de Dell. Los nombres de productos y distribuciones indican compatibilidad, no patrocinio. Solo los metadatos AppStream se ofrecen bajo CC0-1.0.

[THIRD_PARTY_NOTICES.es.md](THIRD_PARTY_NOTICES.es.md)

## Novedades de 1.0.6
El botón 100 % solicita refrigeración manual máxima desde el modo BIOS incluso con temperatura alta. Boost no garantiza RPM. Ante temperatura crítica, detener la carga y apagar de forma segura; las protecciones del hardware no cambian. En X11 el panel aparece arriba, centrado, y recuerda la posición manual; en Wayland depende del compositor. Una ventana ocultada a propósito permanece oculta si se pierde el icono; abrir desde el icono o el menú de aplicaciones. El primer inicio con --minimized sin icono confirmado abre el panel. GPL-3.0-only también figura en la descripción DEB; su visualización depende del instalador. 

DCC 1.0.6 se probó con éxito en un Dell G15 5530 con Zorin OS 18.2 bajo carga de cálculo sostenida y con otras aplicaciones en funcionamiento simultáneo. Las pruebas prácticas confirmaron el control manual de los ventiladores, el aumento automático de la refrigeración y el cambio entre control manual y BIOS. Las 84 pruebas automatizadas se superaron. Los escenarios de emergencia y las temperaturas extremas solo se simularon; no se recomienda calentar el hardware deliberadamente. Zorin puede seguir mostrando «Licencia desconocida»; la licencia real sigue siendo GPL-3.0-only.
