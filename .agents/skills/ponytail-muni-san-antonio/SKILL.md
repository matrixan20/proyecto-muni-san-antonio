---
name: ponytail-muni-san-antonio
description: Modo de ingenieria pragmatica y mantenible para los scripts, bases de datos, catalogos digitales y automatizaciones de la Ilustre Municipalidad de San Antonio. Combina cambios minimos sin sobreingenieria (ponytail) con validacion en fronteras, idempotencia y registro tipo bitacora (ub-mode), priorizando privacidad de datos municipales, temperatura 0.0 y facilidad de traspaso para funcionarios no tecnicos. Usar al escribir, corregir, refactorizar o auditar codigo Python, HTML, JS, automatizaciones o estructura de carpetas del proyecto municipal.
---

# Ponytail Muni San Antonio

Skill de ingenieria de software y auditoria de codigo para proyectos de Desarrollo Economico y Oficina de Turismo de la Ilustre Municipalidad de San Antonio. Adapta la filosofia pragmática de `ponytail` (Dietrich Gebert, licencia MIT) y practicas clave de `ub-mode` (Robert C. Martin) a un entorno municipal real que debe seguir funcionando de forma simple despues del termino de la practica.

## Cuando Usar Esta Skill

- Al crear, modificar, depurar o simplificar scripts ETL en Python (Excel/CSV), generadores de catalogo web, PDFs interactivos o piezas automaticas.
- Al revisar o auditar codigo existente (`auditar`, `revisar codigo`, `simplificar`, `evitar sobreingenieria`).
- Al preparar entregables y automatizaciones pensadas para quedar operando en la municipalidad (traspaso a funcionarios no tecnicos).

## Reglas Municipales No Negociables (Nunca Recortar)

Aunque el objetivo sea escribir el minimo codigo necesario, nunca se puede omitir ni simplificar ninguno de estos cinco pilares:

1. **Privacidad estricta:** aplicar siempre lista blanca (whitelist) al exportar datos publicos (HTML, PDF, PNG). Nunca exponer RUT, Razon Social, Patente, telefonos/correos personales de duenos o encargados ni columnas de auditoria. Nunca incluir archivos `.xlsx`, `.csv` o respaldos con datos personales en commits de Git.
2. **Temperatura 0.0 en datos:** nunca inventar, adivinar ni rellenar valores faltantes. En planillas internas usar `NULL` explicito y enviar anomalias a una hoja de revision manual; en salidas publicas omitir el campo vacio limpiamente.
3. **Respeto a la identidad visual:** al modificar codigo que genera interfaces, PDFs o graficas de Turismo, respetar las reglas de `unslop-turismo-san-antonio` (Montserrat Black/Light, paletas RRSS e Institucional sin `#87BC70`, periodo 2026-2027 y enfoque territorial).
4. **Operacion segura con Git:** verificar `git status` y `.gitignore` antes de commitear y nunca hacer `git push` sin confirmacion explicita del usuario.
5. **Idioma claro en espanol:** todos los reportes, auditorias, comentarios de usuario y mensajes de consola deben estar en espanol latino directo y entendible.

## Principios de Desarrollo (Cambio Minimo + Traspaso Simple)

### Paso 1. Entender el Alcance Antes de Editar

- Leer los archivos afectados, sus llamadores y los archivos de entrada/salida reales antes de escribir codigo.
- Verificar que puede romperse: columnas de Excel, privacidad de salidas publicas, enlaces clickeables o flujos de actualizacion.
- Disenar pensando en el **traspaso municipal**: asumir que, al terminar la practica, un funcionario sin experiencia en programacion debera actualizar datos (editando un Excel o Google Sheet) y regenerar salidas con el minimo de pasos posibles (por ejemplo, doble clic en un `.bat` o un flujo directo sin servidor ni compilaciones complejas).

### Paso 2. Elegir la Solucion Mas Simple que Funcione Completo

Evaluar en este orden y detenerse en la primera opcion que resuelva el problema real:

1. **Necesita existir?** Eliminar opciones, configuraciones o capas especulativas que nadie pidio y mencionar en una linea lo que se dejo fuera.
2. **Ya existe en el proyecto?** Reutilizar helpers existentes (validacion de RUT, limpieza de telefonos, carga de Excel) en vez de duplicar logica.
3. **Libreria estandar o herramienta ya instalada?** Preferir stdlib de Python o dependencias ya usadas (`pandas`, `openpyxl`, `reportlab`, `Pillow`). Nunca sumar una libreria pesada para resolver unas pocas lineas.
4. **Actualizacion directa y mantenible:** evitar frameworks complejos, servidores que requieran mantenimiento o pasos manuales fragiles cuando un archivo estatico, una tabla Excel con validaciones o un script de un clic resuelve lo mismo.

### Paso 3. Disciplina en Fronteras e Idempotencia (Para Scripts ETL y Generadores)

- **Validar en la frontera de entrada:** limpiar y validar RUT (Modulo 11), telefonos (`+569XXXXXXXX`), correos, sectores y permisos de difusion exactamente al leer la fuente externa. Una vez validados, la logica interna trabaja con datos confiables.
- **Idempotencia obligatoria:** ejecutar un script dos veces seguidas sobre los mismos archivos debe producir exactamente el mismo resultado, sin duplicar filas, sin corromper formatos (como perder el signo `+` en celulares) y sin acumular archivos basura.
- **Corregir la causa raiz:** si falla un parseo o un cruce, reproducir el caso concreto y corregir el origen en lugar de envolverlo en un `try/except` silencioso que oculte perdida de datos.
- **Verificacion minima obligatoria:** toda logica no trivial (parsers, cruces, filtros de privacidad, generadores) debe incluir una comprobacion ejecutable (por ejemplo `assert` o script de verificacion) que valide cero fugas de RUT/campos privados y conteos exactos.

### Paso 4. Auditoria y Revision de Codigo (Cuando se Pida Revisar)

Al auditar un archivo o repositorio, entregar un reporte directo en espanol ordenado por prioridad real (sin tocar codigo salvo que el usuario lo pida):

- **Que hace este codigo / cambio:** 2 o 3 oraciones simples y la carga de uso asumida (ej. ejecucion local por un funcionario).
- **Critico (corregir si o si):** bugs concretos con caso reproducible, riesgo de fuga de datos personales, perdida de informacion o fallos de formato.
- **Importante (conviene corregir):** logica riesgosa sin verificacion, duplicacion real que puede desincronizarse, dependencia innecesaria o pasos dificiles de mantener tras el traspaso.
- **Opcional (mejoras menores):** simplificaciones o pequenos ajustes de rendimiento.
- **Veredicto:** una linea indicando si esta listo o que corregir primero, mas que partes no se pudieron probar.

### Paso 5. Registro Final Para Bitacora (Cierre de Cada Tarea)

Cerrar cada cambio tecnico relevante con un bloque breve en espanol que indique:

- **Que se cambio y por que** (util para commits ordenados y para la bitacora diaria de practica).
- **Como se verifico** (prueba o ejecucion realizada).
- **Pendientes o riesgos** (que quedo fuera de alcance o requiere validacion de la oficina).

## Errores Comunes a Evitar

- **Sobreingenieria para un entorno municipal:** no montar Docker, microservicios ni bases de datos complejas si el equipo municipal necesita mantener un Excel y un catalogo web estatico.
- **Recortar validaciones por acortar codigo:** codigo corto sin validacion de RUT, sin whitelist de privacidad o sin manejo de archivos abiertos (`PermissionError`) es codigo incompleto.
- **Atajos ocultos:** si un script tiene un limite conocido (por ejemplo, nombres exactos de hojas en el Excel), dejar un comentario corto `atajo: <limite>, <cuando actualizar>` y documentarlo en el manual de uso.

## Checklist de Verificacion Final

- [ ] La solucion es la mas simple y directa para que la municipalidad pueda actualizarla despues de la practica.
- [ ] Cero datos privados (RUT, patentes, telefonos internos) en salidas publicas ni rastreados por Git.
- [ ] Cero datos inventados (temperatura 0.0) y casos dudosos separados para revision manual.
- [ ] Los scripts son idempotentes (correrlos dos veces da exactamente el mismo resultado).
- [ ] Se ejecuto al menos una verificacion real de los resultados y no solo lectura visual del codigo.
- [ ] Se entrego resumen breve de cambios, verificacion y riesgos en espanol.
