import re
import unicodedata
from pathlib import Path
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo
from openpyxl.worksheet.datavalidation import DataValidation
from validar_telefonos import validar_telefonos_multiples, TIENE_PHONENUMBERS

try:
    pd.set_option("future.no_silent_downcasting", True)
except Exception:
    pass

# ================= CONFIGURACIÓN DE RUTAS =================
# Raíz del repositorio (funciona ejecutando desde la raíz o desde scripts/)
BASE_DIR = Path(__file__).resolve().parent.parent
ARCHIVO_ENTRADA = BASE_DIR / "datos" / "entrada" / "CATASTRO PST 2026.xlsx"
ARCHIVO_SALIDA = BASE_DIR / "datos" / "CATASTRO_PST_2026_OPTIMIZADO.xlsx"

# Referencia OPCIONAL de solo lectura (NO une tablas ni agrega filas; solo completa datos NULL
# si existe un cruce 1-a-1 inequívoco). Si no quieres usar enriquecimiento, ponlo en None.
ARCHIVO_BD_EMPRENDEDORES = BASE_DIR / "datos" / "BD_Consolidada_SanAntonio.xlsx"
VALOR_NULO = "NULL"

# atajo: los nombres de hoja y filas de encabezado dependen del formato 2026 del catastro municipal
CONFIG_HOJAS = {
    "GASTRONOMÍA": {"header_row": 2, "rubro": "Gastronomía"},
    "ALOJAMIENTOS": {"header_row": 1, "rubro": "Alojamientos"},
    "SERV CULTURALES": {"header_row": 1, "rubro": "Servicios Culturales"},
    "TRANSPORTE": {"header_row": 1, "rubro": "Transporte"},
    "AIRBNB": {"header_row": 2, "rubro": "Airbnb"},
    "ARTESANÍA": {"header_row": 3, "rubro": "Artesanía"},
    "GUÍAS DE TURISMO": {"header_row": 1, "rubro": "Guías de Turismo"},
    "AGENCIA DE VIAJES": {"header_row": 1, "rubro": "Agencias de Viajes"},
    "ARRIENDO DE VEHÍCULOS": {"header_row": 1, "rubro": "Arriendo de Vehículos"},
    "SERV DE SOUVENIR": {"header_row": 1, "rubro": "Servicios de Souvenir"},
    "SERV DE ESPARCIMIENTO": {"header_row": 1, "rubro": "Servicios de Esparcimiento"},
    "SERV DEPORTIVOS": {"header_row": 1, "rubro": "Servicios Deportivos"},
    "TURISMO AVENTURA": {"header_row": 1, "rubro": "Turismo Aventura"},
}

BASURA_TEXTO = {"", ".", "-", "--", "–", "n/a", "na", "none", "nan", ".=."}
OTRAS_COMUNAS_PATRON = re.compile(
    r"\b(cartagena|santo domingo|el tabo|el quisco|algarrobo)\b", re.IGNORECASE
)

# ================= UTILIDADES DE NORMALIZACIÓN (FRONTERA) =================
def quitar_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", str(texto))
        if not unicodedata.combining(c)
    )

def norm_key(texto: str) -> str:
    return re.sub(r"[^a-z0-9]", "", quitar_tildes(str(texto).lower()))

def limpiar_texto(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    if isinstance(val, float) and val.is_integer():
        val = int(val)
    s = str(val).replace("\xa0", " ").replace("\u202a", "").replace("\u202c", "")
    lineas = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.splitlines()]
    s = "\n".join([ln for ln in lineas if ln])
    if s.lower() in BASURA_TEXTO:
        return None
    return s

def limpiar_texto_una_linea(val):
    s = limpiar_texto(val)
    if not s:
        return None
    return re.sub(r"\s+", " ", s).strip()

def validar_rut(val):
    """Retorna (rut_XX.XXX.XXX-X o None, alerta o None)."""
    s = limpiar_texto_una_linea(val)
    if not s:
        return None, None
    limpio = re.sub(r"[^0-9kK]", "", s).upper().lstrip("0")
    if not re.match(r"^\d{7,8}[0-9K]$", limpio):
        return None, f"RUT_FORMATO_INVALIDO ({s})"
    cuerpo, dv = limpio[:-1], limpio[-1]
    suma, factor = 0, 2
    for dig in reversed(cuerpo):
        suma += int(dig) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    dv_exp = "0" if resto == 11 else ("K" if resto == 10 else str(resto))
    if dv != dv_exp:
        return None, f"RUT_DV_INVALIDO ({s})"
    cuerpo_fmt = f"{int(cuerpo):,}".replace(",", ".")
    return f"{cuerpo_fmt}-{dv}", None

def normalizar_telefonos(val):
    """Delega en el validador compartido con libphonenumber (soporta fijos y regla de 8 dígitos +569)."""
    return validar_telefonos_multiples(val, permitir_fijos=True)

def limpiar_correos(val):
    s = limpiar_texto_una_linea(val)
    if not s:
        return None, None
    encontrados = re.findall(r"[^@\s/,;]+@[^@\s/,;]+\.[a-zA-Z]{2,}", s)
    if not encontrados:
        if s.lower() in ("no", "sin correo"):
            return None, None
        return None, f"CORREO_INVALIDO ({s})"
    limpios = list(dict.fromkeys(e.lower() for e in encontrados))
    typos = [e for e in limpios if any(e.endswith(t) for t in (".clm", ".comp", "@gmaill.com", "@gmai.com", "@gmail.ci"))]
    alerta = f"CORREO_POSIBLE_TYPO ({', '.join(typos)})" if typos else None
    return " / ".join(limpios), alerta

def normalizar_sector(val):
    s = limpiar_texto_una_linea(val)
    if not s:
        return None
    low = quitar_tildes(s.lower())
    mapeo = [
        ("lo gallardo san juan", "Lo Gallardo / San Juan"),
        ("lo gallardo", "Lo Gallardo"),
        ("san juan", "San Juan"),
        ("llolleo", "Llolleo"),
        ("barancas", "Barrancas"),
        ("barrancas", "Barrancas"),
        ("cuncumen", "Cuncumén"),
        ("leyda", "Leyda"),
        ("malvilla", "Malvilla"),
        ("pelancura", "Pelancura"),
        ("placila", "Placilla"),
        ("placilla", "Placilla"),
        ("hospital", "Sector Hospital"),
        ("21 de mayo", "San Antonio (21 de Mayo)"),
        ("cerro arena", "San Antonio (Cerro Arena)"),
        ("colinas del mar", "San Antonio (Colinas del Mar)"),
        ("borde costero norte", "Borde Costero Norte"),
        ("san antonio centro", "San Antonio Centro"),
        ("san antonio", "San Antonio"),
        ("san antono", "San Antonio"),
    ]
    for patron, estandar in mapeo:
        if patron in low:
            return estandar
    return s.title()

def normalizar_subtipo(val):
    s = limpiar_texto_una_linea(val)
    if not s:
        return None
    low = quitar_tildes(s.lower())
    if low == "otro":
        return "Otro"
    mapeo_exacto = {
        "comida rapida": "Comida Rápida",
        "comida al paso": "Comida al Paso",
        "food truck": "Food Truck",
        "foodtruck": "Food Truck",
        "comida vegana /foodtruck": "Comida Vegana / Food Truck",
        "cafeteria - resto bar": "Cafetería / Restobar",
        "restobar": "Restobar",
        "cafeteria": "Cafetería",
        "restaurante": "Restaurante",
        "heladeria": "Heladería",
        "amasanderia": "Amasandería",
        "pasteleria": "Pastelería",
        "pizzeria": "Pizzería",
        "wafleria": "Waflería",
        "picada": "Picada",
        "fuente de soda": "Fuente de Soda",
        "casa": "Casa",
        "departamento": "Departamento",
        "habitacion": "Habitación",
        "hostal / cabanas": "Hostal / Cabañas",
        "hotel / cabanas": "Hotel / Cabañas",
        "residencial / motel": "Residencial / Motel",
        "hoteles/apart hotel": "Hotel / Apart Hotel",
    }
    if low in mapeo_exacto:
        return mapeo_exacto[low]
    return s.strip().title() if s.isupper() else s.strip()

def normalizar_sernatur(val):
    s = limpiar_texto_una_linea(val)
    if not s:
        return "SIN DATO"
    up = quitar_tildes(s.upper())
    if up in ("SI", "SÍ"):
        return "SI"
    if up == "NO":
        return "NO"
    if up in ("NO ACTUALIZADO", "SIN ACTUALIZAR"):
        return "NO ACTUALIZADO"
    if up == "EN PROCESO":
        return "EN PROCESO"
    if up in ("NO SE HACERLO", "NO LO SABE HACER", "NO LO SE HACER"):
        return "NO SABE HACERLO"
    if up in ("NO ME INTERESA", "NO QUIERE"):
        return "NO INTERESA"
    if up == "NO INFORMA":
        return "NO INFORMA"
    return s.upper()

def normalizar_difusion(val):
    s = limpiar_texto_una_linea(val)
    if not s:
        return "SIN RESPUESTA"
    low = quitar_tildes(s.lower())
    if low.startswith("si"):
        return "SI"
    if low.startswith("no"):
        return "NO"
    return "SIN RESPUESTA"

def normalizar_si_no_atributo(val, etiqueta):
    s = limpiar_texto_una_linea(val)
    if not s:
        return None
    low = quitar_tildes(s.lower())
    if low in ("no", "no-", "sin", "ninguno"):
        return None
    if low in ("si", "s", "x", "silla de ruedas") or low == quitar_tildes(etiqueta.lower()):
        return etiqueta
    # Exigir limite de palabra despues de "si" para no confundir palabras como "silla"
    if re.match(r"^si(\b|[\s,/:\-])", low):
        detalle = re.sub(r"^s[ií]\s*[,/:\-]?\s*", "", s, flags=re.IGNORECASE).strip()
        return f"{etiqueta} ({detalle})" if detalle else etiqueta
    if re.match(r"^no(\b|[\s,/:\-])", low):
        if "acordar" in low or "exep" in low or "excep" in low:
            return f"{etiqueta} (bajo acuerdo)"
        return None
    return f"{etiqueta}: {s}"

def limpiar_instagram(val, redes_generales=None):
    """Retorna (handle_o_url, alerta_o_None). Valida formato oficial IG: letras ASCII, numeros, punto y guion bajo."""
    s = limpiar_texto_una_linea(val)
    if s and s.lower() not in ("no", "si", "sí"):
        if "instagram.com" in s.lower():
            return s, None
        handle = s.lstrip("@").strip()
        # Instagram solo permite A-Z, a-z, 0-9, '.' y '_' (3 a 30 caracteres, sin espacios, &, ñ ni tildes)
        if re.match(r"^[A-Za-z0-9][A-Za-z0-9._]{2,29}$", handle) and not handle.endswith("."):
            return f"@{handle}", None
        return None, f"INSTAGRAM_REVISAR ({s})"
    if redes_generales:
        m = re.search(r"IG\s*:\s*@?([A-Za-z0-9][A-Za-z0-9._]{2,29})", str(redes_generales), re.IGNORECASE)
        if m and not m.group(1).endswith("."):
            return f"@{m.group(1)}", None
    return None, None

def limpiar_facebook(val, redes_generales=None):
    s = limpiar_texto_una_linea(val)
    if s and s.lower() not in ("no", "si", "sí"):
        return s
    if redes_generales:
        m = re.search(r"FB\s*:\s*([^\n]+)", str(redes_generales), re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return None

def limpiar_web(val, hyperlink=None):
    if hyperlink and str(hyperlink).startswith(("http://", "https://")):
        url = str(hyperlink).strip()
        return url.split("?")[0] if "airbnb." in url.lower() else url
    s = limpiar_texto_una_linea(val)
    if not s or s.lower() in ("no", "si", "sí"):
        return None
    if "airbnb." in s.lower():
        return s.split("?")[0]
    if s.startswith(("http://", "https://", "www.")):
        return s
    if "." in s and " " not in s:
        return f"https://{s}"
    return s

def extraer_anio(val):
    if val is None:
        return None
    if hasattr(val, "year"):
        return str(int(val.year))
    s = limpiar_texto_una_linea(val)
    if not s:
        return None
    m = re.search(r"\b(19\d{2}|20\d{2})\b", s)
    return str(int(m.group(1))) if m else None

# ================= LECTURA DE HOJA CON HIPERVÍNCULOS =================
def leer_hoja_openpyxl(ws, header_row):
    headers = []
    for c in range(1, ws.max_column + 1):
        h = ws.cell(header_row, c).value
        if h is None and ws.title == "ARTESANÍA" and c == 29:
            h = "REGISTRO EN SERNATUR"
        headers.append(re.sub(r"\s+", " ", str(h)).strip() if h is not None else f"COL_{c}")

    filas = []
    for r in range(header_row + 1, ws.max_row + 1):
        fila_vals, fila_links = {}, {}
        tiene_dato = False
        for c, h in enumerate(headers, start=1):
            cell = ws.cell(r, c)
            val = cell.value
            if isinstance(val, str) and val.startswith("="):
                continue
            if cell.hyperlink and cell.hyperlink.target:
                fila_links[h] = cell.hyperlink.target
            fila_vals[h] = val
            if limpiar_texto_una_linea(val) is not None and not (ws.title == "ARTESANÍA" and h == "NO."):
                tiene_dato = True
        if tiene_dato:
            fila_vals["_EXCEL_ROW"] = r
            fila_vals["_LINKS"] = fila_links
            filas.append(fila_vals)
    return filas

# ================= ÍNDICE OPCIONAL DE BD EMPRENDEDORES (SOLO LECTURA) =================
def cargar_referencia_emprendedores(ruta_bd):
    if not ruta_bd or not Path(ruta_bd).exists():
        return None
    df = pd.read_excel(ruta_bd, sheet_name="BD_Maestra_SanAntonio", keep_default_na=False)

    def construir_indice(col, transform):
        grupos = {}
        for _, r in df.iterrows():
            val = r.get(col, VALOR_NULO)
            if val == VALOR_NULO or not str(val).strip():
                continue
            k = transform(str(val))
            if k:
                grupos.setdefault(k, []).append(r.to_dict())
        return grupos

    return {
        "rut": construir_indice("Rut", lambda x: x.strip().upper()),
        "correo": construir_indice("Correo_Electronico", lambda x: x.strip().lower()),
        "celular": construir_indice("Numero_Celular", lambda x: x.strip()),
    }

def intentar_enriquecer(reg, idx_emp):
    """Completa ÚNICAMENTE campos NULL de un PST ya existente si hay cruce 1-a-1 inequívoco."""
    if not idx_emp:
        return [], None

    candidato, via, alerta_ambigua = None, None, None

    if reg["RUT"]:
        hits = idx_emp["rut"].get(reg["RUT"], [])
        if len(hits) == 1:
            candidato, via = hits[0], "RUT"

    if not candidato and reg["Correo_Publico"]:
        for cor in reg["Correo_Publico"].split(" / "):
            hits = idx_emp["correo"].get(cor.strip().lower(), [])
            if len(hits) == 1:
                candidato, via = hits[0], f"Correo ({cor.strip()})"
                break
            elif len(hits) > 1:
                alerta_ambigua = f"SUGERENCIA_ENRIQUECIMIENTO_MULTIPLE (Correo: {cor.strip()})"

    if not candidato:
        tels = []
        for campo_t in (reg["Telefono_Publico"], reg["Telefono_Encargado"]):
            if campo_t:
                tels.extend([t.strip() for t in campo_t.split(" / ") if t.strip().startswith("+569")])
        for tel in dict.fromkeys(tels):
            hits = idx_emp["celular"].get(tel, [])
            if len(hits) == 1:
                candidato, via = hits[0], f"Celular ({tel})"
                break
            elif len(hits) > 1:
                nombres = ", ".join(h["Nombre_Completo"] for h in hits)
                alerta_ambigua = f"SUGERENCIA_ENRIQUECIMIENTO_MULTIPLE ({tel}: {nombres})"

    if not candidato:
        return [], alerta_ambigua

    campos_agregados = []
    def v_emp(col):
        v = candidato.get(col, VALOR_NULO)
        return None if (v == VALOR_NULO or not str(v).strip()) else str(v).strip()

    mapeo = [
        ("RUT", "Rut"), ("Correo_Publico", "Correo_Electronico"),
        ("Telefono_Publico", "Numero_Celular"), ("Nombre_Contacto", "Nombre_Completo"),
        ("Direccion", "Direccion"), ("Especialidad_Descripcion", "Descripcion_Emprendimiento"),
    ]
    for col_pst, col_emp in mapeo:
        if not reg[col_pst] and v_emp(col_emp):
            reg[col_pst] = v_emp(col_emp)
            campos_agregados.append(col_pst)

    if campos_agregados:
        return [f"{', '.join(campos_agregados)} (vía {via})"], None
    return [], None

# ================= VERIFICACIÓN DE INTEGRIDAD =================
def verificar_resultados(df: pd.DataFrame, df_catalogo: pd.DataFrame):
    assert len(df) == len(df_catalogo), "Descuadre de filas entre BD_PST_Unificada y Vista_Catalogo_Digital."
    assert df["ID_PST"].is_unique, "Error: ID_PST duplicados."
    ruts_validos = df["RUT"].dropna()
    assert ruts_validos.str.match(r"^\d{1,2}\.\d{3}\.\d{3}-[0-9K]$").all(), "Error: RUT con formato inválido."
    privadas = {"RUT", "Razon_Social", "Patente", "Nombre_Dueno", "Nombre_Contacto", "Telefono_Encargado", "Correo_Encargado"}
    assert not (set(df_catalogo.columns) & privadas), "Error crítico: columnas privadas en Vista_Catalogo_Digital."
    assert not df["Atributos_y_Accesibilidad"].dropna().str.contains("(LLA DE RUEDAS)", regex=False, case=False).any(), "Error: artefacto en Atributos."
    aloj_ilegal = df_catalogo[
        (df_catalogo["Rubro_Principal"] == "Alojamientos")
        & (df_catalogo["Registro_SERNATUR"] != "SI")
        & (df_catalogo["Estado_Catalogo"].isin({"LISTO_CATALOGO", "AUTORIZADO_FALTAN_DATOS"}))
    ]
    assert aloj_ilegal.empty, "Error legal: Alojamiento sin SERNATUR vigente marcado como publicable."

# ================= PIPELINE PRINCIPAL =================
def optimizar_catastro():
    if not ARCHIVO_ENTRADA.exists():
        raise FileNotFoundError(
            f"No se encontró el catastro en: {ARCHIVO_ENTRADA}\n"
            "Coloca 'CATASTRO PST 2026.xlsx' dentro de datos/entrada/ y vuelve a ejecutar."
        )

    motor_tel = "Google libphonenumber (phonenumbers)" if TIENE_PHONENUMBERS else "Fallback regex (instala: pip install phonenumbers)"
    print(f"[INFO] Validador telefónico activo: {motor_tel}")
    wb_in = openpyxl.load_workbook(ARCHIVO_ENTRADA, data_only=False)
    idx_emp = cargar_referencia_emprendedores(ARCHIVO_BD_EMPRENDEDORES)
    if idx_emp:
        print(f"[INFO] Referencia de solo lectura cargada: {ARCHIVO_BD_EMPRENDEDORES.name}")
    else:
        print("[INFO] Ejecutando sin archivo de referencia de emprendedores.")

    registros = []
    descartados_fantasma = 0

    for nombre_hoja, cfg in CONFIG_HOJAS.items():
        if nombre_hoja not in wb_in.sheetnames:
            continue
        ws = wb_in[nombre_hoja]
        filas = leer_hoja_openpyxl(ws, cfg["header_row"])
        rubro = cfg["rubro"]

        for f in filas:
            links = f["_LINKS"]
            excel_row = f["_EXCEL_ROW"]
            alertas = []

            def get(*claves):
                for k in claves:
                    if k in f and limpiar_texto(f[k]) is not None:
                        return f[k]
                return None

            def get_link(*claves):
                for k in claves:
                    if k in links:
                        return links[k]
                return None

            razon = limpiar_texto_una_linea(get("RAZON SOCIAL", "RAZÓN SOCIAL"))
            nombre = limpiar_texto_una_linea(get(
                "NOMBRE FANTASÍA", "NOMBRE DEL ESTABLECIMIENTO", "NOMBRE DE LA EMPRESA",
                "NOMBRE DEL GUÍA", "NOMBRE DE LA AGENCIA", "NOMBRE ESTABLECIMIENTO"
            ))

            if not nombre and not razon:
                descartados_fantasma += 1
                continue

            if not nombre and razon:
                nombre = razon
                alertas.append("SIN_NOMBRE_FANTASIA_USA_RAZON_SOCIAL")
            if razon and razon.lower() == "lcorte":
                alertas.append("RAZON_SOCIAL_SOSPECHOSA (LCorte)")

            direccion = limpiar_texto_una_linea(get("DIRECCIÓN"))
            contacto_nombre = limpiar_texto_una_linea(get("NOMBRE CONTACTO"))
            if nombre_hoja == "TURISMO AVENTURA" and direccion and not contacto_nombre:
                if not re.search(r"\d|s/n|calle|av|paseo|pintor", direccion, re.IGNORECASE):
                    alertas.append(f"POSIBLE_NOMBRE_EN_DIRECCION ({direccion})")

            sector_raw = get("SECTOR", "LOCALIDAD")
            sector = normalizar_sector(sector_raw)
            if (direccion and OTRAS_COMUNAS_PATRON.search(direccion)) or (
                sector_raw and OTRAS_COMUNAS_PATRON.search(str(sector_raw))
            ):
                alertas.append("POSIBLE_UBICACION_FUERA_SAN_ANTONIO")

            subtipo = normalizar_subtipo(get(
                "TIPO", "CLASE DE SERVICIO", "CALIFICACIÓN", "ESPECIALIZACIÓN",
                "CATEGORÍA", "CLASE DE TRANSPORTE"
            ))

            rut, a_rut = validar_rut(get("RUT"))
            if a_rut:
                alertas.append(a_rut)
            patente = limpiar_texto_una_linea(get("PATENTE", "TIPO PATENTE"))
            anio_const = extraer_anio(get("FECHA CONSTITUCIÓN"))

            if nombre_hoja == "AIRBNB":
                tel_pub, a_tel_pub = None, None
                web = limpiar_web(get("CONTACTO"), get_link("CONTACTO"))
            else:
                tel_pub, a_tel_pub = normalizar_telefonos(get("TELÉFONO ESTABLECIMIENTO", "CONTACTO"))
                web = limpiar_web(get("PÁGINA WEB", "WEB"), get_link("PÁGINA WEB", "WEB"))

            tel_enc, a_tel_enc = normalizar_telefonos(get("TELÉFONO ENCARGADO"))
            if not tel_pub and tel_enc:
                tel_pub = tel_enc

            cor_pub, a_cor_pub = limpiar_correos(get("CORREO ESTABLECIMIENTO", "EMAIL"))
            cor_enc, a_cor_enc = limpiar_correos(get("CORREO ENCARGADO"))
            if not cor_pub and cor_enc:
                cor_pub = cor_enc

            redes_gen = limpiar_texto(get("REDES SOCIALES"))
            ig, a_ig = limpiar_instagram(get("INSTAGRAM"), redes_gen)
            fb = limpiar_facebook(get("FACEBOOK"), redes_gen)
            otra_red = limpiar_texto_una_linea(get("OTRA RED DE PROMOCIÓN"))

            for a in (a_tel_pub, a_tel_enc, a_cor_pub, a_cor_enc, a_ig):
                if a:
                    alertas.append(a)

            dias = limpiar_texto_una_linea(get("DÍAS DE ATENCIÓN"))
            horarios = limpiar_texto(get("HORARIOS", "HORARIO DE ATENCIÓN"))
            horario_completo = f"{dias} | {horarios}" if (dias and horarios) else (dias or horarios)
            medios_pago = limpiar_texto_una_linea(get("MEDIOS DE PAGO"))

            esp = limpiar_texto(get("ESPECIALIDAD | TEMÁTICA"))
            plato_prod = limpiar_texto(get("PLATO PRINCIPAL O MÁS PEDIDO", "PRODUCTO MÁS VENDIDO"))
            obs = limpiar_texto(get("OBSERVACIONES", "OBERVACIONES"))
            movil = limpiar_texto_una_linea(get("CON QUÉ MÓVIL CUENTA"))

            partes_desc = []
            if esp:
                partes_desc.append(esp)
            if plato_prod:
                partes_desc.append(f"Destacado: {plato_prod}")
            if movil:
                partes_desc.append(f"Flota: {movil}")
            if obs:
                partes_desc.append(obs)
            descripcion = " | ".join(partes_desc) if partes_desc else None

            cap_partes = []
            for col_cap, label_cap in [
                ("N° MESAS", "Mesas"), ("N° SILLAS", "Sillas"),
                ("N° HABITACIONES", "Hab."), ("N° DE HABITACIONES", "Hab."),
                ("N° DE CAMAS", "Camas"), ("N° DE BAÑOS", "Baños"),
                ("N° DE SUCURSALES", "Sucursales"),
            ]:
                vcap = limpiar_texto_una_linea(get(col_cap))
                if vcap:
                    cap_partes.append(f"{label_cap}: {vcap}")
            capacidad = " | ".join(cap_partes) if cap_partes else None

            etiquetas, vistos_et = [], set()
            mapeo_atributos = [
                ("DESAYUNO", "Desayuno"), ("ALMUERZO", "Almuerzo"), ("ONCE/CENA", "Once/Cena"),
                ("WIFI", "WiFi"), ("ESTACIONAMIENTO", "Estacionamiento"),
                ("CALEFACCIÓN", "Calefacción"), ("TV CABLE", "TV Cable"),
                ("CAJA SEGURIDAD", "Caja de seguridad"),
                ("VEGANOS", "Opción vegana"), ("VEGETARIANOS", "Opción vegetariana"),
                ("CELÍACOS", "Opción celíacos"), ("ALÉRGICOS", "Opciones alergias"),
                ("ATENCIÓN INGLÉS", "Inglés"), ("INGLÉS", "Inglés"), ("IDIOMAS", "Idiomas"),
                ("SILLA DE RUEDAS", "Accesibilidad silla de ruedas"),
                ("SILLA RUEDAS", "Accesibilidad silla de ruedas"),
                ("MENÚ CON BRAILLE", "Menú Braille"), ("MENÚ BRAILE", "Menú Braille"),
                ("LENGUA DE SEÑAS", "Lengua de señas"), ("LENGUA SEÑAS", "Lengua de señas"),
                ("LENGUAJE SEÑAS", "Lengua de señas"),
            ]
            for col_at, lab in mapeo_atributos:
                if col_at in f:
                    tag = normalizar_si_no_atributo(f[col_at], lab)
                    if tag and tag.lower() not in vistos_et:
                        vistos_et.add(tag.lower())
                        etiquetas.append(tag)

            sernatur = "N/A (Airbnb)" if nombre_hoja == "AIRBNB" else normalizar_sernatur(
                get("REGISTRO EN SERNATUR", "REGISTRO SERNATUR")
            )
            certificacion = limpiar_texto_una_linea(get("CERTIFICACIÓN"))
            difusion = "N/A (Airbnb)" if nombre_hoja == "AIRBNB" else normalizar_difusion(
                get("INTERÉS EN PROMOCIÓN MUNICIPAL", "INTERÉS EN DIFUSIÓN MUNICIPAL")
            )

            dueno = limpiar_texto_una_linea(get("NOMBRE DUEÑO", "REPRESENTANTE(S) LEGALE(S)"))
            marca_v = limpiar_texto_una_linea(get("Column 23"))
            if marca_v:
                alertas.append(f"COLUMNA_SIN_TITULO_TRANSPORTE ({marca_v})")

            reg = {
                "ID_PST": None,
                "Rubro_Principal": rubro,
                "Subtipo": subtipo,
                "Nombre_Fantasia": nombre,
                "Razon_Social": razon,
                "RUT": rut,
                "Patente": patente,
                "Anio_Constitucion": anio_const,
                "Sector": sector,
                "Direccion": direccion,
                "Telefono_Publico": tel_pub,
                "Correo_Publico": cor_pub,
                "Instagram": ig,
                "Facebook": fb,
                "Web_o_Enlace": web,
                "Otra_Red": otra_red,
                "Horario_Atencion": horario_completo,
                "Medios_Pago": medios_pago,
                "Especialidad_Descripcion": descripcion,
                "Capacidad": capacidad,
                "Atributos_y_Accesibilidad": " | ".join(etiquetas) if etiquetas else None,
                "Registro_SERNATUR": sernatur,
                "Certificacion": certificacion,
                "Autoriza_Difusion_Municipal": difusion,
                "Nombre_Dueno": dueno,
                "Nombre_Contacto": contacto_nombre,
                "Telefono_Encargado": tel_enc,
                "Correo_Encargado": cor_enc,
                "Enriquecido_BD_Emprendedores": None,
                "Hoja_Origen": nombre_hoja,
                "Fila_Origen": excel_row,
                "Observaciones_Calidad": None,
                "_alertas": alertas,
            }

            enriq, alerta_amb = intentar_enriquecer(reg, idx_emp)
            if enriq:
                reg["Enriquecido_BD_Emprendedores"] = "; ".join(enriq)
            if alerta_amb:
                reg["_alertas"].append(alerta_amb)

            registros.append(reg)

    df = pd.DataFrame(registros)
    df["ID_PST"] = [f"PST-{i:04d}" for i in range(1, len(df) + 1)]

    df["_k_nombre"] = df["Nombre_Fantasia"].apply(norm_key)
    df["_k_dir"] = df["Direccion"].fillna("").apply(norm_key)

    for _, row in df.iterrows():
        k = row["_k_nombre"]
        if not k or len(k) < 4:
            continue
        iguales = df[df["_k_nombre"] == k]
        if len(iguales) > 1:
            hojas = sorted(iguales["Rubro_Principal"].unique())
            if len(hojas) > 1:
                row["_alertas"].append(f"MULTI_RUBRO ({' + '.join(hojas)})")
            elif row["Rubro_Principal"] != "Airbnb":
                dirs = [d for d in iguales["_k_dir"].unique() if d]
                row["_alertas"].append("POSIBLE_DUPLICADO_MISMA_HOJA" if len(dirs) <= 1 else "POSIBLE_SUCURSAL_MISMA_MARCA")

    df["Observaciones_Calidad"] = df["_alertas"].apply(lambda a: "; ".join(dict.fromkeys(a)) if a else "OK")
    df = df.drop(columns=["_alertas", "_k_nombre", "_k_dir"])

    # ================= VISTA PARA CATÁLOGO DIGITAL =================
    def clasificar_catalogo(row):
        if row["Rubro_Principal"] == "Airbnb":
            return "NO_APLICA_AIRBNB"
        # Regla legal (Ley 20.423): Alojamientos sin registro SERNATUR vigente NO pueden publicarse
        if row["Rubro_Principal"] == "Alojamientos" and row["Registro_SERNATUR"] != "SI":
            return "BLOQUEADO_SIN_SERNATUR"
        if row["Autoriza_Difusion_Municipal"] == "NO":
            return "NO_AUTORIZA_DIFUSION"
        tiene_contacto = any(
            row[c] is not None for c in ("Telefono_Publico", "Instagram", "Web_o_Enlace", "Facebook", "Correo_Publico")
        )
        tiene_ubicacion = row["Direccion"] is not None or row["Sector"] is not None
        if row["Autoriza_Difusion_Municipal"] == "SI":
            if tiene_contacto and tiene_ubicacion and row["Horario_Atencion"] is not None:
                return "LISTO_CATALOGO"
            return "AUTORIZADO_FALTAN_DATOS"
        if tiene_contacto and tiene_ubicacion:
            return "FALTA_CONFIRMAR_DIFUSION"
        return "INCOMPLETO_Y_SIN_CONFIRMACION"

    cols_catalogo = [
        "ID_PST", "Rubro_Principal", "Subtipo", "Nombre_Fantasia", "Sector", "Direccion",
        "Especialidad_Descripcion", "Horario_Atencion", "Medios_Pago",
        "Telefono_Publico", "Instagram", "Facebook", "Web_o_Enlace", "Correo_Publico",
        "Atributos_y_Accesibilidad", "Registro_SERNATUR", "Autoriza_Difusion_Municipal"
    ]
    df_catalogo = df[cols_catalogo].copy()
    df_catalogo["Estado_Catalogo"] = df.apply(clasificar_catalogo, axis=1)
    orden_estado = {
        "LISTO_CATALOGO": 1, "AUTORIZADO_FALTAN_DATOS": 2,
        "FALTA_CONFIRMAR_DIFUSION": 3, "BLOQUEADO_SIN_SERNATUR": 4,
        "INCOMPLETO_Y_SIN_CONFIRMACION": 5, "NO_APLICA_AIRBNB": 6,
        "NO_AUTORIZA_DIFUSION": 7,
    }
    df_catalogo["_ord"] = df_catalogo["Estado_Catalogo"].map(orden_estado)
    df_catalogo = df_catalogo.sort_values(by=["_ord", "Rubro_Principal", "Sector", "Nombre_Fantasia"]).drop(columns=["_ord"])

    df_rev = df[df["Observaciones_Calidad"] != "OK"][[
        "ID_PST", "Hoja_Origen", "Fila_Origen", "Rubro_Principal", "Nombre_Fantasia",
        "Razon_Social", "RUT", "Sector", "Direccion", "Telefono_Publico",
        "Correo_Publico", "Observaciones_Calidad"
    ]].copy()

    # Hoja operativa SIN_SERNATUR: Alojamientos bloqueados por ley para facilitar contacto y regularización
    df_sin_sernatur = df[
        (df["Rubro_Principal"] == "Alojamientos") & (df["Registro_SERNATUR"] != "SI")
    ][[
        "ID_PST", "Nombre_Fantasia", "Subtipo", "Sector", "Direccion",
        "Registro_SERNATUR", "Autoriza_Difusion_Municipal",
        "Nombre_Dueno", "Nombre_Contacto", "Telefono_Publico", "Telefono_Encargado",
        "Correo_Publico", "Correo_Encargado"
    ]].copy()
    df_sin_sernatur.insert(
        1,
        "Prioridad_Contacto",
        df_sin_sernatur["Autoriza_Difusion_Municipal"].apply(
            lambda v: "ALTA - Ya autorizó difusión" if v == "SI" else "MEDIA - Falta SERNATUR y difusión"
        ),
    )
    df_sin_sernatur["Estado_Gestion"] = "PENDIENTE"
    df_sin_sernatur["Notas_Seguimiento"] = ""
    df_sin_sernatur = df_sin_sernatur.sort_values(
        by=["Prioridad_Contacto", "Sector", "Nombre_Fantasia"], na_position="last"
    ).reset_index(drop=True)

    verificar_resultados(df, df_catalogo)

    ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    try:
        with pd.ExcelWriter(ARCHIVO_SALIDA, engine="openpyxl") as writer:
            pd.DataFrame().to_excel(writer, sheet_name="Dashboard_Resumen", index=False)
            df.fillna(VALOR_NULO).to_excel(writer, sheet_name="BD_PST_Unificada", index=False)
            df_catalogo.fillna(VALOR_NULO).to_excel(writer, sheet_name="Vista_Catalogo_Digital", index=False)
            df_sin_sernatur.fillna(VALOR_NULO).to_excel(writer, sheet_name="SIN_SERNATUR", index=False)
            df_rev.fillna(VALOR_NULO).to_excel(writer, sheet_name="Revision_Calidad", index=False)
    except PermissionError:
        raise PermissionError(
            f"No se pudo guardar {ARCHIVO_SALIDA.name} porque está abierto en Excel. Ciérralo y vuelve a ejecutar."
        )

    wb = openpyxl.load_workbook(ARCHIVO_SALIDA)

    fill_azul = PatternFill("solid", fgColor="4C67A7")
    fill_cian = PatternFill("solid", fgColor="16B7CB")
    fill_gris = PatternFill("solid", fgColor="F2F4F8")
    font_hdr = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_hdr_oscuro = Font(name="Calibri", size=11, bold=True, color="111827")
    font_tit = Font(name="Calibri", size=14, bold=True, color="4C67A7")
    font_sub = Font(name="Calibri", size=11, bold=True, color="1F2937")
    borde_fino = Border(
        left=Side(style="thin", color="D1D5DB"), right=Side(style="thin", color="D1D5DB"),
        top=Side(style="thin", color="D1D5DB"), bottom=Side(style="thin", color="D1D5DB")
    )

    def estilizar_como_tabla(ws, nombre_tabla, anchos_max=42):
        max_r, max_c = ws.max_row, ws.max_column
        if max_r >= 2 and max_c >= 1:
            ref = f"A1:{get_column_letter(max_c)}{max_r}"
            tab = Table(displayName=nombre_tabla, ref=ref)
            tab.tableStyleInfo = TableStyleInfo(
                name="TableStyleMedium9", showFirstColumn=False,
                showLastColumn=False, showRowStripes=True, showColumnStripes=False
            )
            ws.add_table(tab)
        ws.freeze_panes = "E2" if max_c > 6 else "B2"
        for c in range(1, max_c + 1):
            cell_h = ws.cell(1, c)
            cell_h.font = font_hdr
            cell_h.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            col_letter = get_column_letter(c)
            muestra = [len(str(ws.cell(r, c).value or "")) for r in range(1, min(max_r + 1, 80))]
            ws.column_dimensions[col_letter].width = min(max(max(muestra) + 3, 12), anchos_max)
        ws.row_dimensions[1].height = 28

    estilizar_como_tabla(wb["BD_PST_Unificada"], "Tabla_PST_Unificada")
    estilizar_como_tabla(wb["Vista_Catalogo_Digital"], "Tabla_Catalogo_Digital")
    estilizar_como_tabla(wb["SIN_SERNATUR"], "Tabla_Sin_SERNATUR")
    estilizar_como_tabla(wb["Revision_Calidad"], "Tabla_Revision_Calidad")

    # Lista desplegable de seguimiento en SIN_SERNATUR para facilitar uso de la oficina
    ws_ss = wb["SIN_SERNATUR"]
    hdr_ss = [ws_ss.cell(1, c).value for c in range(1, ws_ss.max_column + 1)]
    if "Estado_Gestion" in hdr_ss:
        col_eg = get_column_letter(hdr_ss.index("Estado_Gestion") + 1)
        dv_eg = DataValidation(
            type="list",
            formula1='"PENDIENTE,CONTACTADO,EN_TRAMITE_SERNATUR,REGULARIZADO,NO_RESPONDE"',
            allow_blank=True,
        )
        ws_ss.add_data_validation(dv_eg)
        dv_eg.add(f"{col_eg}2:{col_eg}{ws_ss.max_row + 50}")

    ws_bd = wb["BD_PST_Unificada"]
    hdr_bd = [ws_bd.cell(1, c).value for c in range(1, ws_bd.max_column + 1)]
    rango_fin = ws_bd.max_row + 200

    validaciones = {
        "Sector": '"San Antonio,San Antonio Centro,Barrancas,Llolleo,Lo Gallardo,San Juan,Lo Gallardo / San Juan,Cuncumén,Leyda,Malvilla,Pelancura,Placilla,Sector Hospital,Borde Costero Norte"',
        "Registro_SERNATUR": '"SI,NO,NO ACTUALIZADO,EN PROCESO,NO SABE HACERLO,NO INTERESA,NO INFORMA,SIN DATO,N/A (Airbnb)"',
        "Autoriza_Difusion_Municipal": '"SI,NO,SIN RESPUESTA,N/A (Airbnb)"',
    }
    for col_name, lista in validaciones.items():
        if col_name in hdr_bd:
            col_let = get_column_letter(hdr_bd.index(col_name) + 1)
            dv = DataValidation(type="list", formula1=lista, allow_blank=True)
            ws_bd.add_data_validation(dv)
            dv.add(f"{col_let}2:{col_let}{rango_fin}")

    ws_dash = wb["Dashboard_Resumen"]
    ws_dash.views.sheetView[0].showGridLines = True
    ws_dash["A1"] = "RESUMEN EJECUTIVO - CATASTRO PST SAN ANTONIO 2026-2027"
    ws_dash["A1"].font = font_tit
    ws_dash["A2"] = "Cálculos automáticos vinculados a BD_PST_Unificada y Vista_Catalogo_Digital (se actualizan al editar datos)."
    ws_dash["A2"].font = Font(name="Calibri", size=10, italic=True, color="4B5563")

    ws_dash["A4"] = "1. Distribución por Rubro, SERNATUR y Autorización de Difusión"
    ws_dash["A4"].font = font_sub

    cab_t1 = ["Rubro", "Total PST", "SERNATUR Vigente (SI)", "SERNATUR No Actualizado", "Autoriza Difusión (SI)", "Sin Respuesta Difusión"]
    for i, titulo in enumerate(cab_t1, start=1):
        c = ws_dash.cell(5, i, titulo)
        c.fill = fill_azul
        c.font = font_hdr
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = borde_fino
    ws_dash.row_dimensions[5].height = 26

    rubros_unicos = sorted(df["Rubro_Principal"].unique())
    col_rub = get_column_letter(hdr_bd.index("Rubro_Principal") + 1)
    col_ser = get_column_letter(hdr_bd.index("Registro_SERNATUR") + 1)
    col_dif = get_column_letter(hdr_bd.index("Autoriza_Difusion_Municipal") + 1)
    r_max = ws_bd.max_row

    fila_actual = 6
    for rub in rubros_unicos:
        ws_dash.cell(fila_actual, 1, rub)
        ws_dash.cell(fila_actual, 2, f'=COUNTIF(BD_PST_Unificada!${col_rub}$2:${col_rub}${r_max}, A{fila_actual})')
        ws_dash.cell(fila_actual, 3, f'=COUNTIFS(BD_PST_Unificada!${col_rub}$2:${col_rub}${r_max}, A{fila_actual}, BD_PST_Unificada!${col_ser}$2:${col_ser}${r_max}, "SI")')
        ws_dash.cell(fila_actual, 4, f'=COUNTIFS(BD_PST_Unificada!${col_rub}$2:${col_rub}${r_max}, A{fila_actual}, BD_PST_Unificada!${col_ser}$2:${col_ser}${r_max}, "NO ACTUALIZADO")')
        ws_dash.cell(fila_actual, 5, f'=COUNTIFS(BD_PST_Unificada!${col_rub}$2:${col_rub}${r_max}, A{fila_actual}, BD_PST_Unificada!${col_dif}$2:${col_dif}${r_max}, "SI")')
        ws_dash.cell(fila_actual, 6, f'=COUNTIFS(BD_PST_Unificada!${col_rub}$2:${col_rub}${r_max}, A{fila_actual}, BD_PST_Unificada!${col_dif}$2:${col_dif}${r_max}, "SIN RESPUESTA")')
        for col_i in range(1, 7):
            cell = ws_dash.cell(fila_actual, col_i)
            cell.border = borde_fino
            if col_i > 1:
                cell.alignment = Alignment(horizontal="center")
        fila_actual += 1

    ws_dash.cell(fila_actual, 1, "TOTAL GENERAL").font = Font(bold=True)
    for col_i in range(2, 7):
        let = get_column_letter(col_i)
        c = ws_dash.cell(fila_actual, col_i, f"=SUM({let}6:{let}{fila_actual-1})")
        c.font = Font(bold=True)
        c.fill = fill_gris
        c.alignment = Alignment(horizontal="center")
        c.border = borde_fino
    ws_dash.cell(fila_actual, 1).fill = fill_gris
    ws_dash.cell(fila_actual, 1).border = borde_fino

    f_t2 = fila_actual + 3
    ws_dash.cell(f_t2, 1, "2. Estado de Preparación para Catálogo Digital").font = font_sub
    ws_cat_sheet = wb["Vista_Catalogo_Digital"]
    hdr_cat = [ws_cat_sheet.cell(1, c).value for c in range(1, ws_cat_sheet.max_column + 1)]
    col_est_cat = get_column_letter(hdr_cat.index("Estado_Catalogo") + 1)
    r_max_cat = ws_cat_sheet.max_row

    for i, titulo in enumerate(["Estado en Vista_Catalogo_Digital", "Cantidad", "Qué significa"], start=1):
        c = ws_dash.cell(f_t2 + 1, i, titulo)
        c.fill = fill_cian
        c.font = font_hdr_oscuro
        c.alignment = Alignment(horizontal="center", vertical="center")
        c.border = borde_fino

    estados_info = [
        ("LISTO_CATALOGO", "Autorizó difusión y tiene ubicación, contacto y horario completos."),
        ("AUTORIZADO_FALTAN_DATOS", "Autorizó difusión, pero falta horario, contacto o dirección."),
        ("FALTA_CONFIRMAR_DIFUSION", "Tiene datos públicos básicos, falta confirmar autorización."),
        ("BLOQUEADO_SIN_SERNATUR", "Alojamientos sin SERNATUR vigente (bloqueados por ley; ver hoja SIN_SERNATUR)."),
        ("INCOMPLETO_Y_SIN_CONFIRMACION", "Faltan datos públicos y falta confirmación de difusión."),
        ("NO_APLICA_AIRBNB", "Registros de plataforma Airbnb (sin autorización directa)."),
        ("NO_AUTORIZA_DIFUSION", "Declaró explícitamente NO querer promoción municipal."),
    ]
    r_est = f_t2 + 2
    for est, desc in estados_info:
        ws_dash.cell(r_est, 1, est).border = borde_fino
        c_cnt = ws_dash.cell(r_est, 2, f'=COUNTIF(Vista_Catalogo_Digital!${col_est_cat}$2:${col_est_cat}${r_max_cat}, A{r_est})')
        c_cnt.alignment = Alignment(horizontal="center")
        c_cnt.border = borde_fino
        ws_dash.cell(r_est, 3, desc).border = borde_fino
        r_est += 1

    anchos_dash = {1: 34, 2: 14, 3: 56, 4: 24, 5: 22, 6: 22}
    for col_i, w in anchos_dash.items():
        ws_dash.column_dimensions[get_column_letter(col_i)].width = w

    try:
        wb.save(ARCHIVO_SALIDA)
    except PermissionError:
        raise PermissionError(
            f"No se pudo guardar {ARCHIVO_SALIDA.name} porque está abierto en Excel. Ciérralo y vuelve a ejecutar."
        )

    n_enriq = df["Enriquecido_BD_Emprendedores"].notna().sum()
    print(f"Listo -> {ARCHIVO_SALIDA}")
    print(
        f"PST reales unificados: {len(df)} | Filas fantasma eliminadas: {descartados_fantasma} | "
        f"Enriquecidos desde BD Emprendedores (solo campos NULL): {n_enriq} | "
        f"Alojamientos en SIN_SERNATUR: {len(df_sin_sernatur)} | En Revision_Calidad: {len(df_rev)}"
    )
    print("\nResumen Estado_Catalogo:")
    print(df_catalogo["Estado_Catalogo"].value_counts().to_string())

if __name__ == "__main__":
    optimizar_catastro()
