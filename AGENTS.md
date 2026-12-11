# Reglas del Workspace - Practica Municipalidad de San Antonio

Este repositorio contiene herramientas y entregables para el Departamento de Desarrollo Economico y la Oficina de Turismo de la Ilustre Municipalidad de San Antonio (temporada 2026-2027).

## Reglas Globales Obligatorias

1. **Prioridad municipal:** las directrices de la Ilustre Municipalidad de San Antonio siempre prevalecen sobre preferencias genericas de cualquier skill o plantilla.
2. **Privacidad de datos:** nunca subir a GitHub archivos `.xlsx` o `.csv` con datos personales (RUT, correos, telefonos privados). En salidas publicas (HTML, PDF, PNG) aplicar lista blanca estricta y exportar solo prestadores con `Autoriza_Difusion_Municipal == SI`.
3. **Temperatura 0.0 en datos:** nunca inventar datos faltantes. Usar `NULL` en planillas internas y omitir campos vacios en salidas publicas.
4. **Identidad visual de Turismo:** usar exclusivamente tipografia Montserrat (Black para titulos, Light para textos secundarios), Paleta RRSS (`#EC6B83`, `#ADCC54`, `#16B7CB`, `#F49935`), Paleta Institucional (`#FEEE00`, `#4C67A7`, `#FEFEFE`), prohibir el verde `#87BC70`, mantener vigencia 2026-2027 y concepto "Herencia costera y memoria del litoral".
5. **Mantenibilidad y traspaso:** preferir soluciones simples, idempotentes y de actualizacion directa para que funcionarios no tecnicos puedan operarlas cuando termine la practica.
6. **Idioma:** responder, documentar y comentar en espanol latino claro.

## Skills del Proyecto (.agents/skills/)

- `unslop-turismo-san-antonio`: usar para diseno, auditoria visual y pulido de UI web, PDF interactivo, flyers y carruseles de redes sociales.
- `ponytail-muni-san-antonio`: usar para escribir, simplificar, depurar y auditar scripts Python, ETLs, automatizaciones y estructura del proyecto.
