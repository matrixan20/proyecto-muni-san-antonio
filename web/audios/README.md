# Carpeta de Audios Oficiales (.mp3)

Estado actual de los archivos de audio conectados en `web/rutas_datos.js` (temporada 2026-2027):

## Rutas con audios oficiales conectados (19 archivos)

- `san_antonio/` (7/7 conectados):
  - `1.- Talud 21 de Mayo.mp3`
  - `2.- Paseo Bellamar.mp3`
  - `3.- Plaza de Armas de San Antonio.mp3`
  - `4.- Bombero Molina.mp3`
  - `5.- Boulevard Negra Ester.mp3`
  - `6.- Borde Costero Norte.mp3`
  - `7.- Faro Punta Panul.mp3`
- `desembocadura/` (6/6 conectados):
  - `1-. Estero El Sauce.mp3`
  - `2-. Estuario Rio Maipo.mp3`
  - `3-. Desembocadura y Playa de Llolleo.mp3`
  - `4-. Lagunita de Llolleo.mp3`
  - `5-. Laguna Sur.mp3`
  - `6-. Laguna Norte.mp3`
- `llolleo/` (6/6 conectados):
  - `1. Ex Estación de Llolleo.mp3`
  - `2. Plaza de Llolleo.mp3`
  - `3. Club de Tenis y Colonía Escolar.mp3`
  - `4. Casa de Diego Duble Urrutia.mp3`
  - `5. Plaza de San Expedito.mp3`
  - `6. MUSA y Cristo del Maipo.mp3`

## Rutas pendientes de carga de audios (.mp3)

- `lo_gallardo/` (0/6 archivos .mp3 cargados; campo `audio: null` en `web/rutas_datos.js`)
- `fundo/` (0/3 archivos .mp3 cargados; campo `audio: null` en `web/rutas_datos.js`)

Cuando lleguen los `.mp3` oficiales de estas dos rutas, guárdalos en su carpeta respectiva y actualiza el campo `"audio"` de cada parada en `web/rutas_datos.js` con el nombre exacto del archivo (por ejemplo, `"audios/lo_gallardo/1.- Escuela Poeta Huidobro.mp3"`).

Mientras una parada tenga `"audio": null` o no exista su archivo `.mp3`, `web/rutas.html` reproduce automáticamente el relato de demostración con la voz del navegador y mantiene el enlace a la carpeta oficial de Drive.
