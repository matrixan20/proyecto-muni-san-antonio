# -*- coding: utf-8 -*-
"""
Genera o actualiza de forma idempotente la pestana simplificada CONTROL_LLAMADOS
dentro del Excel interno del Catastro de Turismo:
  01_turismo/datos/CATASTRO_PST_2026_OPTIMIZADO.xlsx

Estructura practica (8 columnas):
  1. Rubro
  2. Nombre_Negocio
  3. Telefono         (junta todos los telefonos disponibles sin duplicados, formato texto '@')
  4. Horario          (horario registrado en el catastro para confirmar en llamada)
  5. Red_Social       (Instagram / Facebook / Web registrados para confirmar en llamada)
  6. SI_Acepta        (casilla de verificacion nativa 1 clic en Excel 365)
  7. No_Responde      (casilla de verificacion nativa 1 clic en Excel 365)
  8. Cambios_o_Notas  (espacio libre para anotar cambios de horario, red social o notas)

Orden optimizado para llamadas rapidas:
  1) Primero Gastronomia con telefono, ordenados desde los que tienen TODA la
     informacion completa (0 campos faltantes) hacia los incompletos.
  2) Luego el resto de los rubros llamables con telefono, tambien desde completos a incompletos.
  3) Al final, los registros sin telefono disponible (excluye AIRBNB por defecto).
"""

import argparse
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

import openpyxl
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

BASE_DIR = Path(__file__).resolve().parent.parent
ARCHIVO_CATASTRO_DEFAULT = BASE_DIR / "datos" / "CATASTRO_PST_2026_OPTIMIZADO.xlsx"
HOJA_ORIGEN_UNIFICADA = "BD_PST_Unificada"
HOJA_DESTINO = "CONTROL_LLAMADOS"

VALOR_NULO = "NULL"
RUBROS_EXCLUIDOS = {"airbnb"}

ENCABEZADOS_CONTROL = [
    "Rubro",
    "Nombre_Negocio",
    "Telefono",
    "Horario",
    "Red_Social",
    "SI_Acepta",
    "No_Responde",
    "Cambios_o_Notas",
]

FILA_ENCABEZADOS = 4
FILA_INICIO_DATOS = 5

COLOR_AZUL_MARINO = "1E3A5F"
COLOR_KPI_BG = "F1F5F9"
COLOR_ZEBRA = "F8FAFC"
COLOR_BORDE = "CBD5E1"
COLOR_TEXTO = "1E293B"

FILL_VERDE = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
FONT_VERDE = Font(name="Calibri", size=10, color="166534")
FILL_AMARILLO = PatternFill(start_color="FEF9C3", end_color="FEF9C3", fill_type="solid")
FONT_AMARILLO = Font(name="Calibri", size=10, color="854D0E")
FILL_SIN_TEL = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
FONT_SIN_TEL = Font(name="Calibri", size=10, color="64748B")


def quitar_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(texto)) if not unicodedata.combining(c)
    )


def clave_norm(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", quitar_tildes(str(texto or "")).lower())


def limpiar_valor(val) -> str:
    if val is None:
        return ""
    s = str(val).replace("\xa0", " ").strip()
    if s.upper() == VALOR_NULO:
        return ""
    return s


def es_vacio(val) -> bool:
    return limpiar_valor(val) == ""


def a_booleano_ticket(val) -> bool:
    if isinstance(val, bool):
        return val
    s = limpiar_valor(val).upper()
    if not s or s in {"FALSE", "FALSO", "0", "NO", "PENDIENTE"}:
        return False
    return True


def combinar_telefonos(*valores) -> str:
    """Une todos los telefonos disponibles en una sola celda separados por ' / ', sin duplicados."""
    vistos_digitos = set()
    resultado = []
    for raw in valores:
        txt = limpiar_valor(raw)
        if not txt:
            continue
        partes = [p.strip() for p in re.split(r"[/;|\n]+", txt) if p.strip()]
        for parte in partes:
            dig = re.sub(r"\D", "", parte)
            clave = dig[-9:] if len(dig) >= 9 else dig
            if not clave:
                continue
            if clave not in vistos_digitos:
                vistos_digitos.add(clave)
                resultado.append(parte)
    return " / ".join(resultado)


def combinar_redes(reg: dict) -> str:
    """Une Instagram, Facebook, Web y Otra_Red disponibles en una sola celda limpia sin duplicados."""
    fuentes = [
        ("IG", reg.get("Instagram")),
        ("FB", reg.get("Facebook")),
        ("Web", reg.get("Web_o_Enlace")),
        ("", reg.get("Otra_Red")),
    ]
    vistos = set()
    partes = []
    for prefijo, raw in fuentes:
        txt = limpiar_valor(raw)
        if not txt:
            continue
        txt_una_linea = re.sub(r"\s+", " ", txt).strip()
        clave = txt_una_linea.lower().rstrip("/")
        if clave in vistos:
            continue
        vistos.add(clave)
        low = txt_una_linea.lower()
        if prefijo == "IG" and not any(k in low for k in ("instagram", "ig:")):
            partes.append(f"IG: {txt_una_linea}")
        elif prefijo == "FB" and not any(k in low for k in ("facebook", "fb:")):
            partes.append(f"FB: {txt_una_linea}")
        elif prefijo == "Web" and not any(k in low for k in ("http", "www.", "web:")):
            partes.append(f"Web: {txt_una_linea}")
        else:
            partes.append(txt_una_linea)
    return " / ".join(partes)


def contar_campos_faltantes(reg: dict) -> int:
    """Cuenta cuantos campos publicos le faltan al negocio (0 = informacion completa)."""
    faltantes = 0
    if es_vacio(reg.get("Direccion")):
        faltantes += 1
    if es_vacio(reg.get("Horario_Atencion")):
        faltantes += 1
    if es_vacio(reg.get("Telefono_Publico")):
        faltantes += 1
    if all(es_vacio(reg.get(k)) for k in ("Instagram", "Facebook", "Web_o_Enlace", "Otra_Red")):
        faltantes += 1
    if es_vacio(reg.get("Correo_Publico")):
        faltantes += 1
    if es_vacio(reg.get("Especialidad_Descripcion")):
        faltantes += 1
    if es_vacio(reg.get("Medios_Pago")):
        faltantes += 1
    if "alojamiento" in clave_norm(reg.get("Rubro_Principal", "")) and limpiar_valor(reg.get("Registro_SERNATUR")).upper() != "SI":
        faltantes += 1
    return faltantes


def cargar_avances_existentes(wb):
    """Preserva SI_Acepta, No_Responde y Cambios_o_Notas al re-ejecutar (merge por Rubro + Nombre)."""
    avances = {}
    if HOJA_DESTINO not in wb.sheetnames:
        return avances

    ws = wb[HOJA_DESTINO]
    fila_hdr = None
    hdr_idx = {}
    for r in range(1, min(ws.max_row, 15) + 1):
        vals = [limpiar_valor(ws.cell(r, c).value) for c in range(1, ws.max_column + 1)]
        if "Rubro" in vals and ("Nombre_Negocio" in vals or "Nombre_Fantasia" in vals):
            fila_hdr = r
            hdr_idx = {v: i + 1 for i, v in enumerate(vals) if v}
            break

    if fila_hdr is None:
        return avances

    col_rub = hdr_idx.get("Rubro")
    col_nom = hdr_idx.get("Nombre_Negocio") or hdr_idx.get("Nombre_Fantasia")
    col_si = hdr_idx.get("SI_Acepta") or hdr_idx.get("Quiere_Aparecer_Catalogo")
    col_nr = hdr_idx.get("No_Responde") or hdr_idx.get("Estado_Llamado")
    col_notas = hdr_idx.get("Cambios_o_Notas") or hdr_idx.get("Observaciones")

    for r in range(fila_hdr + 1, ws.max_row + 1):
        rub = limpiar_valor(ws.cell(r, col_rub).value) if col_rub else ""
        nom = limpiar_valor(ws.cell(r, col_nom).value) if col_nom else ""
        if not nom:
            continue

        val_si = ws.cell(r, col_si).value if col_si else False
        val_nr = ws.cell(r, col_nr).value if col_nr else False
        val_notas = limpiar_valor(ws.cell(r, col_notas).value) if col_notas else ""

        if "Quiere_Aparecer_Catalogo" in hdr_idx and "SI_Acepta" not in hdr_idx:
            si_bool = limpiar_valor(val_si).upper() == "SI"
        else:
            si_bool = a_booleano_ticket(val_si)

        if "Estado_Llamado" in hdr_idx and "No_Responde" not in hdr_idx:
            s_nr = limpiar_valor(val_nr).lower()
            nr_bool = ("no contesta" in s_nr) or ("volver a llamar" in s_nr)
        else:
            nr_bool = a_booleano_ticket(val_nr)

        avances[(clave_norm(rub), clave_norm(nom))] = (si_bool, nr_bool, val_notas)

    return avances


def leer_prestadores_llamables(wb):
    if HOJA_ORIGEN_UNIFICADA not in wb.sheetnames:
        raise ValueError(f"El archivo no contiene la hoja '{HOJA_ORIGEN_UNIFICADA}'.")

    ws = wb[HOJA_ORIGEN_UNIFICADA]
    hdr = [limpiar_valor(ws.cell(1, c).value) for c in range(1, ws.max_column + 1)]
    pos = {h: i + 1 for i, h in enumerate(hdr) if h}

    for col in ("Rubro_Principal", "Nombre_Fantasia"):
        if col not in pos:
            raise ValueError(f"Falta la columna obligatoria '{col}' en {HOJA_ORIGEN_UNIFICADA}.")

    registros = []
    excluidos_airbnb = 0

    for r in range(2, ws.max_row + 1):
        reg = {col: ws.cell(r, idx).value for col, idx in pos.items()}
        nombre = limpiar_valor(reg.get("Nombre_Fantasia"))
        rubro = limpiar_valor(reg.get("Rubro_Principal"))
        hoja_orig = limpiar_valor(reg.get("Hoja_Origen"))

        if not nombre:
            continue
        if clave_norm(rubro) in RUBROS_EXCLUIDOS or clave_norm(hoja_orig) in RUBROS_EXCLUIDOS:
            excluidos_airbnb += 1
            continue

        registros.append(reg)

    return registros, excluidos_airbnb


def clave_orden_llamadas(item: dict):
    """1) Con telefono primero. 2) Gastronomia primero. 3) Mas completos primero (0 faltantes -> ...)."""
    tiene_tel = bool(item["Telefono"])
    es_gastro = clave_norm(item["Rubro"]) == "gastronomia"
    return (
        0 if tiene_tel else 1,
        0 if es_gastro else 1,
        "" if es_gastro else quitar_tildes(item["Rubro"]).lower(),
        item["_n_faltantes"],
        quitar_tildes(item["Nombre_Negocio"]).lower(),
    )


def construir_hoja_control(wb, filas_ordenadas: list, excluidos_airbnb: int):
    if HOJA_DESTINO in wb.sheetnames:
        pos_hoja = wb.sheetnames.index(HOJA_DESTINO)
        del wb[HOJA_DESTINO]
        ws = wb.create_sheet(title=HOJA_DESTINO, index=pos_hoja)
    else:
        ws = wb.create_sheet(title=HOJA_DESTINO)

    ws.views.sheetView[0].showGridLines = True
    total_filas = len(filas_ordenadas)
    fila_fin = FILA_INICIO_DATOS + total_filas - 1 if total_filas > 0 else FILA_INICIO_DATOS
    r_ini = FILA_INICIO_DATOS
    ult_col = get_column_letter(len(ENCABEZADOS_CONTROL))  # H

    borde_fino = Side(border_style="thin", color=COLOR_BORDE)
    borde_celda = Border(left=borde_fino, right=borde_fino, top=borde_fino, bottom=borde_fino)

    # Fila 1: Titulo compacto
    ws.row_dimensions[1].height = 24
    ws["A1"] = (
        f"CONTROL DE LLAMADOS — TURISMO SAN ANTONIO 2026-2027 "
        f"(1° Gastronomía completos · sin {excluidos_airbnb} AIRBNB)"
    )
    ws["A1"].font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    ws["A1"].fill = PatternFill(start_color=COLOR_AZUL_MARINO, end_color=COLOR_AZUL_MARINO, fill_type="solid")
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.merge_cells(f"A1:{ult_col}1")

    # Filas 2-3: Panel resumen alineado directamente sobre las 8 columnas (A..H)
    kpis = [
        ("Total", f"=COUNTA(B{r_ini}:B{fila_fin})", "1E3A5F", "EEF2F9"),
        ("Gastronomía", f'=COUNTIF(A{r_ini}:A{fila_fin},"Gastronomía")', "1E3A5F", "EEF2F9"),
        ("Con teléfono", f'=COUNTIF(C{r_ini}:C{fila_fin},"<>")', "1E293B", "F1F5F9"),
        ("Con horario", f'=COUNTIF(D{r_ini}:D{fila_fin},"<>")', "1E293B", "F1F5F9"),
        ("Sin marcar", f"=COUNTIFS(F{r_ini}:F{fila_fin},FALSE,G{r_ini}:G{fila_fin},FALSE)", "1E293B", "F1F5F9"),
        ("SÍ Acepta", f"=COUNTIF(F{r_ini}:F{fila_fin},TRUE)", "166534", "DCFCE7"),
        ("No Responde", f"=COUNTIF(G{r_ini}:G{fila_fin},TRUE)", "854D0E", "FEF9C3"),
        ("Con cambios", f'=COUNTIF(H{r_ini}:H{fila_fin},"<>")', "1E3A5F", "EEF2F9"),
    ]
    ws.row_dimensions[2].height = 22
    ws.row_dimensions[3].height = 24
    for col_i, (etq, formula, c_txt, c_bg) in enumerate(kpis, start=1):
        cl = ws.cell(2, col_i, etq)
        cl.font = Font(name="Calibri", size=9, bold=True, color=COLOR_TEXTO)
        cl.fill = PatternFill(start_color=COLOR_KPI_BG, end_color=COLOR_KPI_BG, fill_type="solid")
        cl.alignment = Alignment(horizontal="center", vertical="center")
        cl.border = borde_celda

        cv = ws.cell(3, col_i, formula)
        cv.font = Font(name="Calibri", size=13, bold=True, color=c_txt)
        cv.fill = PatternFill(start_color=c_bg, end_color=c_bg, fill_type="solid")
        cv.alignment = Alignment(horizontal="center", vertical="center")
        cv.border = borde_celda
        cv.number_format = "#,##0"

    # Fila 4: Encabezados de tabla
    ws.row_dimensions[FILA_ENCABEZADOS].height = 26
    fill_hdr = PatternFill(start_color=COLOR_AZUL_MARINO, end_color=COLOR_AZUL_MARINO, fill_type="solid")
    font_hdr = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    for col_i, titulo in enumerate(ENCABEZADOS_CONTROL, start=1):
        c = ws.cell(FILA_ENCABEZADOS, col_i, titulo)
        c.font = font_hdr
        c.fill = fill_hdr
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = borde_celda

    # Filas 5..N: Datos
    font_body = Font(name="Calibri", size=10, color=COLOR_TEXTO)
    fill_zebra = PatternFill(start_color=COLOR_ZEBRA, end_color=COLOR_ZEBRA, fill_type="solid")

    for offset, item in enumerate(filas_ordenadas):
        r = FILA_INICIO_DATOS + offset
        ws.row_dimensions[r].height = 24
        usar_zebra = offset % 2 == 1

        valores = [
            item["Rubro"],
            item["Nombre_Negocio"],
            item["Telefono"],
            item["Horario"],
            item["Red_Social"],
            bool(item["SI_Acepta"]),
            bool(item["No_Responde"]),
            item["Cambios_o_Notas"],
        ]
        for col_i, val in enumerate(valores, start=1):
            c = ws.cell(r, col_i, val)
            c.font = font_body
            c.border = borde_celda
            c.alignment = Alignment(
                horizontal="center" if col_i in (6, 7) else "left",
                vertical="center",
                wrap_text=col_i in (4, 5, 8),
            )
            if col_i == 3:
                c.number_format = "@"
            if usar_zebra:
                c.fill = fill_zebra

    # Formato condicional sobre las 8 columnas (F = SI_Acepta, G = No_Responde, C = Telefono)
    if total_filas > 0:
        rango = f"A{r_ini}:{ult_col}{fila_fin}"
        ws.conditional_formatting.add(
            rango,
            FormulaRule(formula=[f"$F{r_ini}=TRUE"], stopIfTrue=True, fill=FILL_VERDE, font=FONT_VERDE),
        )
        ws.conditional_formatting.add(
            rango,
            FormulaRule(formula=[f"$G{r_ini}=TRUE"], stopIfTrue=True, fill=FILL_AMARILLO, font=FONT_AMARILLO),
        )
        ws.conditional_formatting.add(
            rango,
            FormulaRule(formula=[f'$C{r_ini}=""'], stopIfTrue=True, fill=FILL_SIN_TEL, font=FONT_SIN_TEL),
        )

    anchos = {
        1: 22,  # Rubro
        2: 34,  # Nombre_Negocio
        3: 28,  # Telefono
        4: 30,  # Horario
        5: 32,  # Red_Social
        6: 13,  # SI_Acepta
        7: 14,  # No_Responde
        8: 34,  # Cambios_o_Notas
    }
    for col_i, ancho in anchos.items():
        ws.column_dimensions[get_column_letter(col_i)].width = ancho

    ws.freeze_panes = f"A{FILA_INICIO_DATOS}"
    ws.auto_filter.ref = f"A{FILA_ENCABEZADOS}:{ult_col}{fila_fin}"
    return fila_fin


def aplicar_checkboxes_excel365(ruta_excel: Path, fila_ini: int, fila_fin: int) -> bool:
    """Convierte F{fila_ini}:G{fila_fin} en casillas de verificacion clickeables nativas
    usando Excel 365 COM en modo invisible. Si no hay Excel 365, conserva booleanos limpios."""
    ruta_abs = str(ruta_excel.resolve()).replace("'", "''")
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$excel = New-Object -ComObject Excel.Application
$excel.Visible = $false
$excel.DisplayAlerts = $false
try {{
    $wb = $excel.Workbooks.Open('{ruta_abs}')
    $ws = $wb.Worksheets.Item('{HOJA_DESTINO}')
    $ws.Range('F{fila_ini}:G{fila_fin}').CellControl.SetCheckbox()
    $wb.Save()
    $wb.Close($false)
    Write-Output 'CHECKBOXES_OK'
}} finally {{
    $excel.Quit()
    [System.Runtime.Interopservices.Marshal]::ReleaseComObject($excel) | Out-Null
}}
"""
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=30,
        )
        return res.returncode == 0 and "CHECKBOXES_OK" in res.stdout
    except Exception:
        return False


def preparar_hoja_llamados(ruta_excel: Path):
    if not ruta_excel.exists():
        print(f"ERROR: No se encontro el archivo del catastro:\n  {ruta_excel}")
        sys.exit(1)

    wb = openpyxl.load_workbook(ruta_excel)
    avances = cargar_avances_existentes(wb)
    registros, excluidos_airbnb = leer_prestadores_llamables(wb)

    filas = []
    preservados = 0
    for reg in registros:
        rubro = limpiar_valor(reg.get("Rubro_Principal"))
        nombre = limpiar_valor(reg.get("Nombre_Fantasia"))
        telefono = combinar_telefonos(reg.get("Telefono_Publico"), reg.get("Telefono_Encargado"))
        horario = re.sub(r"\s+", " ", limpiar_valor(reg.get("Horario_Atencion"))).strip()
        red_social = combinar_redes(reg)
        n_faltantes = contar_campos_faltantes(reg)

        clave = (clave_norm(rubro), clave_norm(nombre))
        if clave in avances:
            si_ok, nr_ok, notas = avances[clave]
            preservados += 1
        else:
            si_ok, nr_ok, notas = False, False, ""

        filas.append(
            {
                "Rubro": rubro,
                "Nombre_Negocio": nombre,
                "Telefono": telefono,
                "Horario": horario,
                "Red_Social": red_social,
                "SI_Acepta": si_ok,
                "No_Responde": nr_ok,
                "Cambios_o_Notas": notas,
                "_n_faltantes": n_faltantes,
            }
        )

    filas.sort(key=clave_orden_llamadas)
    fila_fin = construir_hoja_control(wb, filas, excluidos_airbnb)

    try:
        wb.save(ruta_excel)
    except PermissionError:
        wb.close()
        print(
            "\nERROR: No se pudo guardar el archivo porque esta abierto en Excel.\n"
            f"  Cierra '{ruta_excel.name}' en Microsoft Excel y vuelve a ejecutar este script."
        )
        sys.exit(1)

    wb.close()

    checkboxes_ok = aplicar_checkboxes_excel365(ruta_excel, FILA_INICIO_DATOS, fila_fin)

    con_hor = sum(1 for f in filas if f["Horario"])
    con_red = sum(1 for f in filas if f["Red_Social"])
    print(f"OK: Hoja '{HOJA_DESTINO}' actualizada en {ruta_excel.name}")
    print(f"  - Columnas (8)              : {', '.join(ENCABEZADOS_CONTROL)}")
    print(f"  - Prestadores llamables     : {len(filas)} (excluye {excluidos_airbnb} AIRBNB)")
    print(f"  - Con horario prellenado    : {con_hor} | Con red social/web: {con_red}")
    print(f"  - Casillas nativas Excel 365: {'SI (1 clic en F y G)' if checkboxes_ok else 'Fallback booleano'}")
    print(f"  - Avances preservados       : {preservados}")


def main():
    parser = argparse.ArgumentParser(
        description="Crea o actualiza la hoja simplificada CONTROL_LLAMADOS (8 columnas + checkboxes)."
    )
    parser.add_argument(
        "--archivo",
        type=Path,
        default=ARCHIVO_CATASTRO_DEFAULT,
        help="Ruta al Excel del Catastro PST.",
    )
    args = parser.parse_args()
    preparar_hoja_llamados(args.archivo)


if __name__ == "__main__":
    main()
