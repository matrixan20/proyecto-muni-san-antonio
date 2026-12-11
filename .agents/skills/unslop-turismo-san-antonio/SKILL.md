---
name: unslop-turismo-san-antonio
description: Disena, audita y pule interfaces web, catalogos digitales, PDFs interactivos, flyers y piezas de redes sociales para la Oficina de Turismo de la Ilustre Municipalidad de San Antonio (2026-2027), eliminando el aspecto generico de IA (AI slop) con el metodo unslop mientras prioriza estrictamente la identidad visual municipal (Montserrat, paletas RRSS e Institucional sin #87BC70), el enfoque territorial y la privacidad de datos. Usar cuando el usuario pida aplicar unslop, mejorar el diseno, quitar aspecto de IA, auditar UI o graficas, rediseno del catalogo web o PDF, o crear material grafico y textos para Turismo San Antonio.
---

# Unslop Turismo San Antonio

Skill de diseno, auditoria visual y pulido editorial para la Oficina de Turismo (Departamento de Desarrollo Economico) de la Ilustre Municipalidad de San Antonio, Chile. Combina las directrices oficiales del municipio con el metodo de refinamiento visual `unslop` creado por Damir Sokolovsky (`@heydamir`, licencia CC BY 4.0; conservar este credito en copias o adaptaciones).

## Jerarquia de Reglas (Prioridad Obligatoria)

Cuando exista cualquier conflicto entre una recomendacion generica de `unslop` y las normas de la Municipalidad de San Antonio, **las reglas municipales siempre ganan**. El metodo `unslop` se aplica como capa de oficio y limpieza sobre la identidad oficial, nunca para reemplazarla.

## Cuando Usar Esta Skill

- Cuando se cree, revise o rediseñe el catalogo web de prestadores turisticos, su PDF interactivo o sus carruseles de redes sociales.
- Cuando una interfaz web, flyer, lamina o texto se vea generico o "hecho con IA" (AI slop) y necesite criterio de diseno real.
- Cuando se preparen copys, guiones o piezas graficas de turismo local para la temporada 2026-2027.

## Reglas Municipales No Negociables (Nivel 1)

### 1. Enfoque Editorial y Contenido

- **Concepto central:** destacar siempre "Herencia costera y memoria del litoral" con tono cercano, informativo y de orgullo local para residentes de San Antonio y visitantes.
- **Vigencia temporal:** toda campaña, calendario o referencia debe corresponder al periodo 2026-2027.
- **Variedad obligatoria:** nunca programar ni proponer dos publicaciones consecutivas sobre el mismo producto o atractivo turistico; alternar siempre las tematicas.
- **Alianzas clave:** integrar organicamente Enoturismo Chile (enfoque gastronomico) y Chile Cultura (difusion cultural).
- **Puntos de interes prioritarios:** Paseo Bellamar (Paseo B / Paseo B costero), Ex Estacion y Punta Panul.

### 2. Paletas Oficiales (Separadas por Tipo de Pieza)

- **Paleta RRSS Turismo (piezas digitales, catalogo publico y posteos):** Rosa coral calido `#EC6B83`, Oliva claro `#ADCC54`, Cian / Azul pacifico `#16B7CB` y Naranja vibrante `#F49935`.
- **Paleta Institucional (senaletica, papeleria oficial, encabezados formales):** Amarillo `#FEEE00`, Azul `#4C67A7` y Blanco `#FEFEFE`.
- **Color estrictamente excluido:** el verde `#87BC70` queda descartado de la paleta institucional y nunca debe usarse, sugerirse ni aparecer en codigo o graficas.
- **Contraste accesible:** asegurar contraste minimo 4.5:1 al colocar texto sobre acentos (usar texto oscuro sobre `#F49935`, `#ADCC54` y `#FEEE00`, y texto blanco `#FEFEFE` sobre `#4C67A7`, `#16B7CB` y `#EC6B83` cuando corresponda).

### 3. Tipografia y Formatos Oficiales

- **Familia tipografica unica:** usar exclusivamente **Montserrat**.
- **Jerarquia oficial:** **Montserrat Black** para titulos y destacados (referencia gran formato 500,2 pt) y **Montserrat Light** para subtitulos y textos secundarios (referencia gran formato 416 pt). Esta norma prevalece sobre la regla generica de `unslop` que evita pesos 800-900; compensar el peso Black dando amplio aire, contraste limpio y sin sombras ni degradados en el texto.
- **Soportes habituales:** alta resolucion 3:2 (`8100 x 5400 px`; en Canva usar `5400 x 3600 px` por el limite de 8000 px), impresos A4, carteles ("Cartel Ex"), pines de ruta, carruseles Instagram 4:5 (`1080 x 1350 px`) y videos verticales 9:16.

### 4. Privacidad y Rigor de Datos (Temperatura 0.0)

- **Cero invencion:** nunca inventar horarios, telefonos, descripciones ni atributos faltantes; en bases internas usar `NULL` y en salidas publicas omitir el campo vacio con limpieza.
- **Lista blanca publica:** en catalogos web, PDFs o piezas de RRSS nunca exponer RUT, Razon Social, Patente, nombre o telefono personal de duenos/encargados, notas de auditoria ni prestadores que no cuenten con autorizacion de difusion vigente (`Autoriza_Difusion_Municipal == SI`), salvo en vistas marcadas explicitamente como borrador interno.

## Flujo Unslop Adaptado (Nivel 2)

Seguir estas pasadas en orden al crear o pulir una pantalla, PDF o pieza grafica:

### Paso 1. Inspeccion y Auditoria

1. Revisar el resultado visual real (renderizar en navegador o exportar vista previa de PDF/PNG) ademas del codigo.
2. Verificar primero el cumplimiento de las Reglas Municipales (Nivel 1).
3. Detectar senales de AI slop: degradados de un color a otro en fondos o botones, texto con degradado, glows o sombras de colores, blobs/circulos decorativos sin sentido, emojis usados como iconos de interfaz, exceso de badges/pills brillantes, espacios arbitrarios fuera de grilla, copy con signos de exclamacion o frases vacias, y animaciones en bucle (`animate-pulse`, `transition-all`).

### Paso 2. Definir la Direccion en 5 Lineas

Antes de editar una pieza completa, definir y validar brevemente:

- **Producto:** que hace y para quien en una frase directa.
- **Caracter:** 2 o 3 palabras concretas (evitar palabras vacias como "moderno", "limpio", "minimalista" o "premium").
- **Mundo:** referente material del territorio (borde costero, madera portuaria, papel editorial, luz del litoral de San Antonio).
- **Momentos:** 1 o 2 puntos donde vive la riqueza visual o el color oficial (por ejemplo, fotografia real del territorio o codigo de color por bloque turistico), manteniendo el resto calmo.
- **Detalle firma:** un unico gesto consistente que identifique la pieza (por ejemplo, una linea editorial costera o etiqueta numerada por sector).

### Paso 3. Pulido en Pasadas Ordenadas

1. **Espaciado:** alinear margenes, paddings y gaps a una grilla de 4 px (4, 8, 12, 16, 20, 24, 32, 48). Igualar altura y padding entre tarjetas hermanas. Mantener menos espacio dentro de cada grupo que entre grupos distintos.
2. **Color y superficies:** construir los fondos y tarjetas sobre neutros calmos (`#FEFEFE` y grises suaves tintados al litoral) con bordes sutiles de 1 px (6 a 10% de opacidad). Eliminar degradados entre tonos distintos y blobs genericos; reservar los colores oficiales para acentos con significado (identificacion de bloque tematico, accion principal, estado activo).
3. **Iconos:** reemplazar todos los emojis en botones, etiquetas, filtros y listas de datos por iconos vectoriales de linea de una sola familia (por ejemplo Lucide, 16 o 18 px, trazo 1.5, color heredado del texto) o por texto limpio. En el copy de Instagram si se permiten emojis con moderacion, pero no dentro de la UI.
4. **Copy:** usar lenguaje concreto, local y directo. Evitar saludos genericos ("Bienvenido"), signos de exclamacion en controles de interfaz, puntos finales en botones o etiquetas cortas, placeholders verbosos ("Buscar cualquier cosa..." -> "Buscar por nombre o sector") y palabras vacias ("increible", "unico", "revolucionario").
5. **Tipografia:** aplicar Montserrat Black en titulos y Montserrat Light en subtitulos/bajadas con jerarquia clara por tamano y espacio. Evitar etiquetas en mayusculas con tracking exagerado donde dificulten la lectura, evitar cursivas para enfatizar, no usar tracking negativo en textos pequenos y activar `tabular-nums` en numeros y conteos.
6. **Layout y detalles:** aplicar radios anidados coherentes (controles 8-10 px, tarjetas 12-16 px; no convertir todo en pastilla `999px`). Dejar estados hover y focus sobrios y visibles para teclado. En heroes o portadas evitar bandas vacias muertas y mantener una jerarquia clara en celular y escritorio.
7. **Movimiento:** usar solo transiciones discretas de `color`, `background-color`, `border-color`, `opacity` o `transform` (150-200 ms). Prohibir `transition-all`, saltos bruscos y animaciones en bucle.

## Errores Comunes a Evitar

- **Aplicar `unslop` a ciegas rompiendo el manual municipal:** nunca cambiar Montserrat por otra fuente ni reemplazar la paleta oficial por grises oscuros sin identidad de San Antonio.
- **Reemplazar un adorno de IA por otro:** al quitar degradados o blobs, no meter glassmorphism, ruido ni bordes neon; dejar aire, alineacion precisa y contenido real.
- **Mezclar datos internos con publicos:** antes de generar HTML, PDF o PNG, confirmar que la fuente filtrada no contenga RUT ni datos de contacto privados.

## Checklist de Verificacion Final

- [ ] Cumple al 100% las reglas municipales: Montserrat Black/Light, paletas correctas, cero uso de `#87BC70`, vigencia 2026-2027 y concepto "Herencia costera y memoria del litoral".
- [ ] En publicaciones de RRSS no se repite el producto o atractivo de la publicacion anterior.
- [ ] Cero datos privados o no autorizados expuestos en salidas publicas.
- [ ] Espaciado consistente en grilla de 4 px y radios anidados coherentes.
- [ ] Cero degradados de IA, glows de colores, blobs decorativos ni emojis dentro de componentes de UI.
- [ ] Iconos vectoriales uniformes (un solo tamano y trazo) o etiquetas de texto limpias.
- [ ] Copy directo sin signos de exclamacion en UI, sin puntos al final de botones y con `tabular-nums` en cifras.
- [ ] Prueba de plantilla: si se cambia "San Antonio" por otra ciudad, la pieza dejaria de calzar porque refleja su identidad territorial y sus reglas oficiales.
