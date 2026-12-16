# Manual de Operación · Oficina de Turismo San Antonio (2026-2027)

Guía práctica para actualizar el Catálogo Digital de Prestadores y las Rutas Audioguiadas de San Antonio sin usar VS Code ni comandos de terminal.

- **Sitio público del catálogo:** https://matrixan20.github.io/proyecto-muni-san-antonio/
- **Rutas audioguiadas públicas:** https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html
- **Editor interno de rutas (uso oficina):** https://matrixan20.github.io/proyecto-muni-san-antonio/editor_rutas.html
- **Repositorio en GitHub:** https://github.com/matrixan20/proyecto-muni-san-antonio

---

## 1. Cómo actualizar el Catálogo de Prestadores

1. **Editar la planilla local:** abre el archivo `datos\entrada\CATASTRO PST 2026.xlsx`, realiza los cambios de prestadores (horarios, redes, dirección o autorización de difusión municipal) y guarda.
2. **Cerrar Excel completamente:** asegúrate de cerrar el Excel principal y el archivo `datos\CATASTRO_PST_2026_OPTIMIZADO.xlsx` (y el PDF anterior si está abierto) para evitar errores de archivo bloqueado.
3. **Generar todas las salidas en un paso:** haz doble clic en `ACTUALIZAR_CATALOGO.bat` en la carpeta principal del proyecto. Espera a que aparezca el aviso **ACTUALIZACION COMPLETADA SIN ERRORES** y presiona una tecla para cerrar.
   - Esto actualiza automáticamente el catálogo web (`web\index.html`), el PDF interactivo (`salidas\Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf`) y las láminas de Instagram (`salidas\instagram_carruseles\`).
4. **Revisar antes de publicar:** haz doble clic en `VER_WEB_LOCAL.bat` y abre `http://localhost:8000/index.html` para confirmar que los cambios se ven bien y sin datos privados.
5. **Publicar en GitHub web:**
   - Entra a https://github.com/matrixan20/proyecto-muni-san-antonio y abre la carpeta `web/`.
   - Haz clic en **Add file** y luego en **Upload files**.
   - Arrastra **únicamente** el archivo `web\index.html`.
   - Escribe un mensaje breve (por ejemplo: `Actualiza catalogo de prestadores`) y presiona **Commit changes**.
   - Espera 1 a 2 minutos mientras GitHub actualiza el sitio público.

---

## 2. Cómo editar rutas y publicarlas sin VS Code (solo navegador)

1. **Abrir el editor interno:** ingresa en tu navegador a https://matrixan20.github.io/proyecto-muni-san-antonio/editor_rutas.html (esta página está oculta para buscadores y no aparece enlazada en el sitio público).
2. **Realizar ajustes o crear una ruta:**
   - Selecciona el circuito en **Circuito a editar** y arrastra los pines numerados para corregir ubicaciones.
   - Usa **Trazo libre (sendero/playa)** para ajustar el recorrido con puntos amarillos (clic en el mapa agrega punto; clic derecho sobre un punto amarillo lo elimina).
   - Para sumar un recorrido nuevo, presiona **+ Nueva ruta**, completa los datos obligatorios con un color oficial y agrega paradas con **+ Agregar parada**.
   - Nota: los cambios se guardan solo como borrador en ese navegador y **no modifican** todavía el sitio público.
3. **Descargar el archivo actualizado:** al terminar, presiona el botón amarillo **Descargar rutas_datos.js**. Se guardará `rutas_datos.js` en tu carpeta de Descargas.
4. **Publicar desde GitHub web:**
   - Abre https://github.com/matrixan20/proyecto-muni-san-antonio y entra a la carpeta `web/`.
   - Haz clic en **Add file** y luego en **Upload files**.
   - Arrastra el archivo `rutas_datos.js` que acabas de descargar.
   - Escribe un resumen breve (por ejemplo: `Actualiza trazado de rutas`) y presiona **Commit changes**.
   - Espera 1 a 2 minutos a que GitHub Actions publique los cambios y verifica el resultado en `rutas.html`.

---

## 3. Modo demostración en reuniones y audios nuevos

- **Modo demostración (reuniones y oficina):** abre https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html?demo=1 (o `http://localhost:8000/rutas.html?demo=1` al usar `VER_WEB_LOCAL.bat`). Este modo permite simular el recorrido por las paradas, escuchar los relatos y mostrar el Pasaporte del Litoral sin estar físicamente en terreno con GPS.
- **Dónde guardar audios nuevos:** los archivos `.mp3` de nuevas rutas o paradas se guardan dentro de la carpeta `web/audios/<nombre_de_la_ruta>/` (por ejemplo, `web/audios/san_antonio/`).
  - El nombre y ruta del archivo debe coincidir exactamente con el campo de audio configurado en la parada dentro de `editor_rutas.html`.
  - Si una parada todavía no tiene grabación disponible, deja el campo de audio vacío (se guarda como `null`) para que el visitante lea el relato sin errores de reproducción.
  - Para publicar los audios nuevos, súbelos en GitHub web dentro de la subcarpeta correspondiente en `web/audios/`.

---

## 4. Regla de privacidad obligatoria (Ley 21.719)

En cumplimiento de la Ley 21.719 sobre Protección de Datos Personales y las normas de la Ilustre Municipalidad de San Antonio:

- **NUNCA subir a GitHub** archivos `.xlsx`, `.csv`, respaldos de bases de datos ni documentos que contengan RUT, Razón Social, patentes, observaciones internas o teléfonos y correos personales de dueños o encargados.
- **Canal de trabajo para el Excel:** la planilla maestra del catastro y sus respaldos se comparten únicamente por **Google Drive interno** o **correo institucional de oficina**.
- **Publicación solo con autorización:** únicamente los prestadores con autorización vigente (`Autoriza_Difusion_Municipal = SI`) pasan al catálogo público. El sistema aplica un filtro automático de lista blanca para proteger los datos internos.
