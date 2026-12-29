# Manual de Operación · Oficina de Turismo San Antonio (2026-2027)

Guía práctica para actualizar y publicar el Catálogo Digital de Prestadores y las Rutas Audioguiadas de San Antonio con doble clic, sin usar VS Code, terminal ni entrar a GitHub web.

- **Sitio público del catálogo:** https://matrixan20.github.io/proyecto-muni-san-antonio/
- **Rutas audioguiadas públicas:** https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html
- **Modo demostración (reuniones):** https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html?demo=1
- **Editor interno de rutas (uso oficina):** https://matrixan20.github.io/proyecto-muni-san-antonio/editor_rutas.html

---

## 1. Cómo actualizar el Catálogo de Prestadores

1. **Editar la planilla local:** abre el archivo `datos\entrada\CATASTRO PST 2026.xlsx`, realiza los cambios de prestadores (horarios, redes, dirección o autorización de difusión municipal) y guarda.
2. **Cerrar Excel completamente:** cierra el Excel principal, `datos\CATASTRO_PST_2026_OPTIMIZADO.xlsx` y el PDF anterior si está abierto para evitar bloqueo de archivos.
3. **Generar todas las salidas en un paso:** haz doble clic en `ACTUALIZAR_CATALOGO.bat` dentro de la carpeta del proyecto (`01_turismo\`). Espera el aviso **ACTUALIZACION COMPLETADA SIN ERRORES**.
   - Esto actualiza automáticamente el catálogo web (`web\index.html`), el PDF interactivo (`salidas\Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf`) y las láminas de Instagram (`salidas\instagram_carruseles\`).
4. **Revisar antes de publicar (recomendado):** haz doble clic en `VER_WEB_LOCAL.bat` y abre `http://localhost:8000/index.html` para confirmar que los cambios se ven bien y sin datos privados.
5. **Publicar en la web oficial con 1 clic:**
   - Al terminar `ACTUALIZAR_CATALOGO.bat`, puedes responder `S` a *"¿Deseas publicar estos cambios en la web oficial ahora?"*, o bien hacer doble clic directamente en **`PUBLICAR_WEB.bat`**.
   - Revisa el resumen en pantalla de lo que se va a publicar, escribe **`SI`** y presiona Enter.
   - Espera **1 a 2 minutos** mientras la web oficial se actualiza automáticamente.

---

## 2. Cómo editar rutas y publicarlas sin VS Code

1. **Abrir el editor interno:** ingresa en tu navegador a https://matrixan20.github.io/proyecto-muni-san-antonio/editor_rutas.html (página oculta para buscadores y no enlazada en el sitio público).
2. **Realizar ajustes o crear una ruta:**
   - Selecciona el circuito en **Circuito a editar** y arrastra los pines numerados para corregir ubicaciones.
   - Usa **Trazo libre (sendero/playa)** para ajustar el recorrido con puntos amarillos (clic izquierdo agrega punto; clic derecho elimina un punto amarillo).
   - Para sumar un recorrido nuevo, presiona **+ Nueva ruta**, completa los datos obligatorios con un color oficial y agrega paradas con **+ Agregar parada**.
   - Nota: los cambios se guardan solo como borrador en ese navegador y **no modifican** todavía el sitio público.
3. **Descargar el archivo actualizado:** al terminar, presiona el botón amarillo **Descargar rutas_datos.js**. El archivo se guarda en tu carpeta de **Descargas**.
4. **Publicar con `PUBLICAR_WEB.bat`:**
   - Haz doble clic en **`PUBLICAR_WEB.bat`** en la carpeta del proyecto (`01_turismo\`).
   - El programa detecta automáticamente el `rutas_datos.js` más reciente en tu carpeta Descargas, valida que esté íntegro y sin datos privados, y te pregunta si deseas cargarlo (`S`).
   - Antes de reemplazar el archivo actual, guarda automáticamente un respaldo con fecha en `datos\respaldos_rutas\`.
   - Revisa el resumen en pantalla, escribe **`SI`** y presiona Enter. En **1 a 2 minutos** los cambios estarán visibles en `rutas.html`.

---

## 3. Modo demostración, audios nuevos y protección contra choques

- **Modo demostración (reuniones y oficina):** abre https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html?demo=1 (o `http://localhost:8000/rutas.html?demo=1` al usar `VER_WEB_LOCAL.bat`). Permite simular el recorrido por las paradas, escuchar los relatos y mostrar el Pasaporte del Litoral sin estar en terreno con GPS.
- **Dónde guardar y publicar audios nuevos:** guarda los archivos `.mp3` dentro de `web\audios\<nombre_de_la_ruta>\` (por ejemplo, `web\audios\san_antonio\`).
  - La ruta del archivo debe coincidir exactamente con el campo de audio configurado en la parada dentro de `editor_rutas.html`.
  - Si una parada todavía no tiene grabación disponible, deja el campo de audio vacío (`null`) para que se muestre el relato escrito sin errores.
  - Para publicar los audios nuevos, basta con hacer doble clic en **`PUBLICAR_WEB.bat`**.
- **Protección automática si dos computadores trabajan a la vez:**
  - Si otro equipo publicó un archivo distinto (por ejemplo, catálogo vs. rutas), `PUBLICAR_WEB.bat` integra ambos cambios automáticamente sin sobrescribir nada.
  - Si ambos equipos modificaron el **mismo archivo** a la vez, `PUBLICAR_WEB.bat` detiene la subida con un aviso claro en español, conserva tu archivo local intacto y evita sobrescribir el trabajo de tu colega.

---

## 4. Regla de privacidad obligatoria (Ley 21.719)

En cumplimiento de la Ley 21.719 sobre Protección de Datos Personales y las normas de la Ilustre Municipalidad de San Antonio:

- **Lista blanca automática:** `PUBLICAR_WEB.bat` solo permite publicar archivos autorizados (`web/index.html`, `web/rutas_datos.js`, `web/audios/**/*.mp3`, `web/i18n/*.json` y el PDF público del catálogo) y bloquea automáticamente cualquier `.xlsx`, `.xls`, `.csv`, `.env`, `.mp4`, carpeta `datos/` o patrón de RUT.
- **Canal de trabajo para el Excel:** la planilla maestra del catastro (`datos\entrada\CATASTRO PST 2026.xlsx`) y sus respaldos se guardan y comparten únicamente por **Google Drive interno** o **correo institucional de oficina**.
- **Publicación solo con autorización:** únicamente los prestadores con autorización vigente (`Autoriza_Difusion_Municipal = SI`) y alojamientos con SERNATUR vigente pasan al catálogo público.

---

## 5. Nota técnica · Instalación única del PC (Soporte TI / Traspaso)

Para habilitar un equipo nuevo de la Oficina de Turismo (se realiza **una sola vez**, sin tokens manuales que venzan periódicamente):

1. Instalar **Python 3** (marcando *Add python.exe to PATH*) y **Git para Windows** (incluye *Git Credential Manager*).
2. Clonar el repositorio en la carpeta de trabajo del equipo (`01_turismo\`) y configurar identidad local:
   ```bash
   git config user.name "Oficina Turismo San Antonio"
   git config user.email "turismo@sanantonio.cl"
   ```
3. Iniciar sesión **una sola vez** con la cuenta autorizada al ejecutar `git fetch origin` (a través de **Git Credential Manager** en Windows o mediante llave SSH configurada en el equipo). Desde ese momento el equipo solo necesita usar `ACTUALIZAR_CATALOGO.bat`, `VER_WEB_LOCAL.bat` y `PUBLICAR_WEB.bat`.
