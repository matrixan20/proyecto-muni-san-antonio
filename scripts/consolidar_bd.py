import re
import unicodedata
from pathlib import Path
import pandas as pd
from validar_telefonos import validar_telefono_unico, TIENE_PHONENUMBERS

try:
    pd.set_option("future.no_silent_downcasting", True)
except Exception:
    pass

# ================= CONFIGURACIÓN DE RUTAS =================
BASE_DIR = Path(__file__).resolve().parent.parent
CARPETA_ENTRADA = BASE_DIR / "datos" / "entrada"
ARCHIVO_SALIDA = BASE_DIR / "datos" / "BD_Consolidada_SanAntonio.xlsx"

# Referencia OPCIONAL de solo lectura del Catastro PST (NO mezcla filas; solo completa campos NULL
# si existe un cruce 1-a-1 inequívoco por RUT, correo único o celular único). Pon None para desactivar.
ARCHIVO_CATASTRO_PST = BASE_DIR / "datos" / "CATASTRO_PST_2026_OPTIMIZADO.xlsx"
VALOR_NULO = "NULL"

# atajo: excluye archivos que empiezan con CATASTRO o BD_ para poder convivir en datos/entrada/
PREFIJOS_OMITIR = ("catastro", "bd_", "~$")

LOCALIDADES_SAN_ANTONIO = {
    "san antonio", "sanantonio", "san anronio", "sam antonio", "sdn antonio",
    "san antoniot", "llolleo", "llo lleo", "barrancas", "tejas verdes",
    "cuncumen", "leyda", "san juan", "san juan de llolleo", "lo gallardo",
    "pelancura", "placilla", "bellavista", "cerro alegre", "cerro arena",
    "alto mirador", "aguas saladas", "colinas del mar", "villa el trigal",
    "el faro", "baquedano"
}

OTRAS_COMUNAS = {
    "cartagena", "santo domingo", "el tabo", "el quisco", "algarrobo",
    "santiago", "maipu", "la florida", "penalolen", "san bernardo",
    "san joaquin", "puente alto", "antofagasta", "melipilla", "valparaiso",
    "vina del mar", "las condes", "providencia"
}

BASURA_TEXTO = {"", ".", "-", "--", "nn", "n/a", "na", "si", "presente", "s"}

SIN_EMPRENDIMIENTO_PATRON = re.compile(
    r"(no tengo(\s+emprendimiento)?|sin emprendimiento|^oyente$|^en espera|^por crear|quiero realizar un curso|quiero hacer taller)",
    re.IGNORECASE
)

# ================= FUNCIONES DE LIMPIEZA (FRONTERA) =================
def quitar_tildes(texto: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", texto)
        if not unicodedata.combining(c)
    )

def limpiar_texto(val):
    if pd.isna(val):
        return None
    s = str(val).replace("\xa0", " ").replace("\u202a", "").replace("\u202c", "")
    s = re.sub(r"\s+", " ", s).strip()
    if s.lower() in BASURA_TEXTO:
        return None
    return s

def clave_emprendimiento(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", quitar_tildes(s.lower()))

def nombres_compatibles(n1, n2) -> bool:
    """Permite rescate por correo solo si falta un nombre o comparten al menos 1 palabra."""
    if not n1 or not n2:
        return True
    t1 = {p for p in quitar_tildes(n1.lower()).split() if len(p) > 2}
    t2 = {p for p in quitar_tildes(n2.lower()).split() if len(p) > 2}
    return len(t1 & t2) >= 1

def validar_y_formatear_rut(val):
    s = limpiar_texto(val)
    if not s:
        return None, None
    if "@" in s:
        return None, "RUT_ES_CORREO_AUTOCOMPLETADO"

    limpio = re.sub(r"[^0-9kK]", "", s).upper().lstrip("0")
    if not re.match(r"^\d{7,8}[0-9K]$", limpio):
        return None, f"RUT_FORMATO_INVALIDO ({s})"

    cuerpo, dv = limpio[:-1], limpio[-1]
    suma, factor = 0, 2
    for digito in reversed(cuerpo):
        suma += int(digito) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    dv_esperado = "0" if resto == 11 else ("K" if resto == 10 else str(resto))

    if dv != dv_esperado:
        return None, f"RUT_DV_INVALIDO ({s})"

    cuerpo_int = int(cuerpo)
    cuerpo_fmt = f"{cuerpo_int:,}".replace(",", ".")
    alerta = "RUT_PERSONA_JURIDICA" if cuerpo_int >= 50_000_000 else None
    return f"{cuerpo_fmt}-{dv}", alerta

def limpiar_correo(val):
    """Retorna (correo, tiene_typo_bool, alerta_o_None)."""
    s = limpiar_texto(val)
    if not s:
        return None, False, None
    s = s.lower().replace(" ", "")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", s):
        return None, False, f"CORREO_INVALIDO ({s})"
    typos_dominio = (".clm", ".comp", "@gmaill.com", "@gmai.com", "@gmail.ci")
    if any(s.endswith(t) for t in typos_dominio):
        return s, True, f"CORREO_POSIBLE_TYPO ({s})"
    return s, False, None

def limpiar_edad(val):
    s = limpiar_texto(val)
    if not s:
        return None, None
    if "@" in s:
        return None, "EDAD_ES_CORREO"
    m = re.match(r"^(\d{1,3})(\s*a[ñn]os?)?$", s, re.IGNORECASE)
    if not m:
        return None, f"EDAD_NO_NUMERICA ({s[:30]})"
    edad = int(m.group(1))
    if 14 <= edad <= 100:
        return edad, None
    return None, f"EDAD_FUERA_DE_RANGO ({edad})"

def clasificar_comuna(comuna_raw, direccion_raw):
    c = limpiar_texto(comuna_raw)
    d = limpiar_texto(direccion_raw)
    c_norm = quitar_tildes(c.lower()) if c else ""
    d_norm = quitar_tildes(d.lower()) if d else ""

    if c_norm:
        for otra in OTRAS_COMUNAS:
            if re.search(rf"\b{re.escape(otra)}\b", c_norm):
                return False, c.title(), None, None
        for loc in LOCALIDADES_SAN_ANTONIO:
            if re.search(rf"\b{re.escape(loc)}\b", c_norm):
                sector = None if "antonio" in loc else loc.title()
                return True, "San Antonio", sector, None
        return None, c, None, f"COMUNA_NO_RECONOCIDA ({c})"

    if d_norm:
        for otra in OTRAS_COMUNAS:
            if re.search(rf"\b{re.escape(otra)}\b", d_norm) and "puertas de santo domingo" not in d_norm:
                return False, otra.title(), None, "COMUNA_INFERIDA_DIRECCION"
        for loc in LOCALIDADES_SAN_ANTONIO:
            if re.search(rf"\b{re.escape(loc)}\b", d_norm):
                sector = None if "antonio" in loc else loc.title()
                return True, "San Antonio", sector, "COMUNA_INFERIDA_DIRECCION"

    return None, None, None, "SIN_COMUNA_REVISAR"

def detectar_sector(direccion_raw, sector_actual):
    if sector_actual:
        return sector_actual
    d = limpiar_texto(direccion_raw)
    if not d:
        return None
    d_norm = quitar_tildes(d.lower())
    for loc in LOCALIDADES_SAN_ANTONIO:
        if "antonio" not in loc and re.search(rf"\b{re.escape(loc)}\b", d_norm):
            return loc.title()
    return None

def normalizar_nombre(val):
    s = limpiar_texto(val)
    if not s or "@" in s:
        return None
    return " ".join(p.capitalize() for p in s.split())

def mapear_columnas(df: pd.DataFrame) -> pd.DataFrame:
    renombre = {}
    for col in df.columns:
        c = quitar_tildes(str(col).strip().lower())
        if "marca temporal" in c:
            renombre[col] = "fecha"
        elif c == "nombre completo":
            renombre[col] = "nombre"
        elif c == "rut":
            renombre[col] = "rut"
        elif c == "edad":
            renombre[col] = "edad"
        elif "celular" in c or "telefono" in c:
            renombre[col] = "telefono"
        elif "correo electronico" in c:
            renombre[col] = "correo"
        elif c == "comuna":
            renombre[col] = "comuna"
        elif c == "direccion":
            renombre[col] = "direccion"
        elif "nombre de tu emprendimiento" in c or "nombre de tu marca" in c or c == "emprendimiento":
            renombre[col] = "nombre_emp"
        elif "descripcion" in c or "trayectoria y experiencia en el area" in c:
            renombre[col] = "desc_emp"
        elif "portafolio" in c or "redes sociales" in c:
            renombre[col] = "redes"
        elif "categoria deseas postular" in c:
            renombre[col] = "categoria_postulacion"
    return df.rename(columns=renombre)

# ================= ENRIQUECIMIENTO OPCIONAL DESDE CATASTRO PST (SOLO LECTURA) =================
def cargar_referencia_pst(ruta_pst):
    if not ruta_pst or not Path(ruta_pst).exists():
        return None
    df = pd.read_excel(ruta_pst, sheet_name="BD_PST_Unificada", keep_default_na=False)

    def idx_por(cols, transform, split_sep=None):
        grupos = {}
        for _, r in df.iterrows():
            d = r.to_dict()
            for col in cols:
                val = str(d.get(col, VALOR_NULO)).strip()
                if not val or val == VALOR_NULO:
                    continue
                partes = val.split(split_sep) if split_sep else [val]
                for p in partes:
                    k = transform(p.strip())
                    if k:
                        grupos.setdefault(k, []).append(d)
        return grupos

    return {
        "rut": idx_por(["RUT"], lambda x: x.upper()),
        "correo": idx_por(["Correo_Publico", "Correo_Encargado"], lambda x: x.lower(), split_sep=" / "),
        "celular": idx_por(["Telefono_Publico", "Telefono_Encargado"], lambda x: x, split_sep=" / "),
    }

def enriquecer_maestra_desde_pst(maestra: pd.DataFrame, idx_pst):
    """Completa UNICAMENTE campos NULL (o 'Sin nombre') en BD_Maestra_SanAntonio usando
    cruces 1-a-1 inequivocos desde BD_PST_Unificada. Nunca agrega filas ni inventa datos."""
    maestra = maestra.copy()
    maestra["Enriquecido_Catastro_PST"] = None
    if not idx_pst or maestra.empty:
        return maestra

    # Contar repeticiones de celular/correo dentro de maestra para no enriquecer pares familiares ambiguos
    conteo_cel = maestra["Numero_Celular"].dropna().value_counts().to_dict()
    conteo_cor = maestra["Correo_Electronico"].dropna().str.lower().value_counts().to_dict()

    for idx, row in maestra.iterrows():
        candidato, via = None, None
        def s_val(col):
            v = row.get(col)
            return "" if (v is None or pd.isna(v)) else str(v).strip()

        rut = s_val("Rut") or None
        cor = s_val("Correo_Electronico").lower()
        cel = s_val("Numero_Celular")

        if rut and rut in idx_pst["rut"] and len(idx_pst["rut"][rut]) == 1:
            candidato, via = idx_pst["rut"][rut][0], f"RUT ({rut})"
        elif cor and conteo_cor.get(cor, 0) == 1 and cor in idx_pst["correo"] and len(idx_pst["correo"][cor]) == 1:
            candidato, via = idx_pst["correo"][cor][0], f"Correo ({cor})"
        elif cel and conteo_cel.get(cel, 0) == 1 and cel in idx_pst["celular"] and len(idx_pst["celular"][cel]) == 1:
            candidato, via = idx_pst["celular"][cel][0], f"Celular ({cel})"

        if not candidato:
            continue

        def v_pst(col):
            v = str(candidato.get(col, VALOR_NULO)).strip()
            return None if (not v or v == VALOR_NULO) else v

        agregados = []

        # Completar nombre incompleto (ej. 1 sola palabra "Carola" -> "Carola Maturana" si coincide prefijo)
        nom_actual = s_val("Nombre_Completo") or None
        nom_pst = normalizar_nombre(v_pst("Nombre_Contacto") or v_pst("Nombre_Dueno"))
        if nom_actual and nom_pst and len(nom_actual.split()) == 1 and len(nom_pst.split()) >= 2:
            if quitar_tildes(nom_pst.lower()).startswith(quitar_tildes(nom_actual.lower()) + " "):
                maestra.at[idx, "Nombre_Completo"] = nom_pst
                agregados.append("Nombre_Completo")

        if pd.isna(row.get("Numero_Celular")) and v_pst("Telefono_Publico"):
            for t in v_pst("Telefono_Publico").split(" / "):
                if t.strip().startswith("+569"):
                    maestra.at[idx, "Numero_Celular"] = t.strip()
                    agregados.append("Numero_Celular")
                    break

        if pd.isna(row.get("Direccion")) and v_pst("Direccion"):
            maestra.at[idx, "Direccion"] = v_pst("Direccion")
            agregados.append("Direccion")

        if pd.isna(row.get("Sector_Localidad")) and v_pst("Sector"):
            sec = v_pst("Sector")
            if sec.lower() != "san antonio":
                maestra.at[idx, "Sector_Localidad"] = sec
                agregados.append("Sector_Localidad")

        emp_actual = row.get("Nombre_Emprendimiento")
        if (pd.isna(emp_actual) or str(emp_actual).strip().lower() == "sin nombre") and v_pst("Nombre_Fantasia"):
            maestra.at[idx, "Nombre_Emprendimiento"] = v_pst("Nombre_Fantasia")
            agregados.append("Nombre_Emprendimiento")

        if pd.isna(row.get("Redes_Portafolio")):
            red = v_pst("Instagram") or v_pst("Web_o_Enlace")
            if red:
                maestra.at[idx, "Redes_Portafolio"] = red
                agregados.append("Redes_Portafolio")

        if agregados:
            maestra.at[idx, "Enriquecido_Catastro_PST"] = f"{', '.join(agregados)} (vía {via}, {v_pst('ID_PST')})"

    return maestra

# ================= VERIFICACIÓN DE INTEGRIDAD =================
def verificar_salida(maestra: pd.DataFrame):
    if maestra.empty:
        return
    ruts = maestra["Rut"].astype(str)
    assert ruts.is_unique, "Error: existen RUT duplicados en BD_Maestra_SanAntonio."
    assert ruts.str.match(r"^\d{1,2}\.\d{3}\.\d{3}-[0-9K]$").all(), "Error: RUT con formato inválido en BD_Maestra_SanAntonio."
    tels = maestra["Numero_Celular"].dropna().astype(str)
    tels = tels[tels != VALOR_NULO]
    assert tels.str.match(r"^\+569\d{8}$").all(), "Error: celular fuera de formato +569XXXXXXXX en BD_Maestra_SanAntonio."

# ================= PIPELINE PRINCIPAL =================
def ejecutar_etl():
    motor_tel = "Google libphonenumber (phonenumbers)" if TIENE_PHONENUMBERS else "Fallback regex (instala: pip install phonenumbers)"
    print(f"[INFO] Validador telefónico activo: {motor_tel}")

    if not CARPETA_ENTRADA.exists():
        raise FileNotFoundError(
            f"No existe la carpeta de entrada: {CARPETA_ENTRADA}\n"
            "Coloca los archivos CSV/XLSX de formularios dentro de datos/entrada/ y vuelve a ejecutar."
        )

    archivos = [
        p for p in sorted(list(CARPETA_ENTRADA.glob("*.csv")) + list(CARPETA_ENTRADA.glob("*.xlsx")))
        if not p.name.lower().startswith(PREFIJOS_OMITIR)
    ]
    if not archivos:
        raise FileNotFoundError(f"No se encontraron formularios de emprendedores en: {CARPETA_ENTRADA}")

    registros = []
    for ruta in archivos:
        df = pd.read_csv(ruta, dtype=str) if ruta.suffix.lower() == ".csv" else pd.read_excel(ruta, dtype=str)
        cols_lower = [quitar_tildes(str(c).lower()) for c in df.columns]
        if any("satisfecho" in c for c in cols_lower) and "rut" not in cols_lower:
            print(f"[OMITIDO - Encuesta de satisfacción]: {ruta.name}")
            continue
        if "rut" not in cols_lower and "nombre completo" not in cols_lower:
            print(f"[OMITIDO - No parece formulario de emprendedores]: {ruta.name}")
            continue

        df = mapear_columnas(df)
        fuente = ruta.stem.replace(" (Respuestas) - Respuestas de formulario 1", "").strip()

        for _, row in df.iterrows():
            alertas = []
            fecha = pd.to_datetime(row.get("fecha"), dayfirst=True, errors="coerce")
            nombre = normalizar_nombre(row.get("nombre"))
            rut, a_rut = validar_y_formatear_rut(row.get("rut"))
            tel, a_tel = validar_telefono_unico(row.get("telefono"), permitir_fijos=False)
            tel_completado_8 = bool(a_tel and "COMPLETADO_569" in a_tel)
            correo, correo_typo, a_cor = limpiar_correo(row.get("correo"))
            edad, a_ed = limpiar_edad(row.get("edad"))
            direccion = limpiar_texto(row.get("direccion"))
            es_sa, comuna_std, sector, a_com = clasificar_comuna(row.get("comuna"), direccion)
            sector = detectar_sector(direccion, sector)

            nombre_emp = limpiar_texto(row.get("nombre_emp"))
            desc_emp = limpiar_texto(row.get("desc_emp"))
            redes = limpiar_texto(row.get("redes"))
            cat_post = limpiar_texto(row.get("categoria_postulacion"))

            if nombre_emp and quitar_tildes(nombre_emp.lower()) == "san antonio":
                nombre_emp = None
                alertas.append("NOMBRE_EMP_ERA_COMUNA")

            for a in (a_rut, a_tel, a_cor, a_ed, a_com):
                if a:
                    alertas.append(a)

            if not any([nombre, rut, correo, tel, nombre_emp, desc_emp]):
                continue

            tipo = "Emprendedor"
            if cat_post and "modelo" in cat_post.lower():
                tipo = "Modelo (Estuario)"
            elif a_rut == "RUT_PERSONA_JURIDICA":
                tipo = "Agrupación / Persona Jurídica"
            elif (nombre_emp and SIN_EMPRENDIMIENTO_PATRON.search(nombre_emp)) or (
                desc_emp and SIN_EMPRENDIMIENTO_PATRON.search(desc_emp)
            ):
                tipo = "Sin emprendimiento / Oyente"

            registros.append({
                "Fecha": fecha,
                "Anio": int(fecha.year) if pd.notna(fecha) else None,
                "Nombre_Completo": nombre,
                "Rut": rut,
                "Edad": edad,
                "Celular": tel,
                "Tel_Completado_8": tel_completado_8,
                "Correo_Electronico": correo,
                "Correo_Typo": correo_typo,
                "Es_San_Antonio": es_sa,
                "Comuna": comuna_std,
                "Sector_Localidad": sector,
                "Direccion": direccion,
                "Nombre_Emprendimiento": nombre_emp,
                "Descripcion_Emprendimiento": desc_emp,
                "Redes_Portafolio": redes,
                "Tipo_Registro": tipo,
                "Fuente": fuente,
                "Alertas": "; ".join(alertas) if alertas else None,
            })

    if not registros:
        raise ValueError("No se extrajo ningún registro válido de los archivos de entrada.")

    df_all = pd.DataFrame(registros)

    # 1. Rescate seguro de RUT por correo
    validos_correo = df_all.dropna(subset=["Rut", "Correo_Electronico"])
    mapa_correo_rut = validos_correo.groupby("Correo_Electronico")["Rut"].nunique()
    correos_unicos = set(mapa_correo_rut[mapa_correo_rut == 1].index)

    lookup_info = (
        validos_correo[validos_correo["Correo_Electronico"].isin(correos_unicos)]
        .groupby("Correo_Electronico")
        .agg({"Rut": "first", "Nombre_Completo": lambda s: max(s.dropna(), key=len, default=None)})
        .to_dict("index")
    )

    for idx, row in df_all[df_all["Rut"].isna()].iterrows():
        cor = row["Correo_Electronico"]
        if cor in lookup_info and nombres_compatibles(row["Nombre_Completo"], lookup_info[cor]["Nombre_Completo"]):
            df_all.at[idx, "Rut"] = lookup_info[cor]["Rut"]
            alerta_prev = row["Alertas"] or ""
            df_all.at[idx, "Alertas"] = (alerta_prev + "; RUT_RESCATADO_POR_CORREO").strip("; ")

    # 2. Detectar colisiones de RUT entre 2 personas distintas
    df_all = df_all.sort_values(by="Fecha", ascending=False, na_position="last")
    colisiones_rut = []
    ruts_con_colision = set()

    for rut_val, grp in df_all.dropna(subset=["Rut"]).groupby("Rut", sort=False):
        edades = grp["Edad"].dropna().tolist()
        correos_validos = grp[~grp["Correo_Typo"]]["Correo_Electronico"].dropna().unique().tolist()
        if edades and (max(edades) - min(edades) >= 5) and len(correos_validos) > 1:
            ruts_con_colision.add(rut_val)
            grp_col = grp.copy()
            grp_col["Alertas"] = (grp_col["Alertas"].fillna("") + "; POSIBLE_COLISION_RUT_DOS_PERSONAS").str.strip("; ")
            colisiones_rut.append(grp_col)

    df_colisiones = pd.concat(colisiones_rut, ignore_index=True) if colisiones_rut else pd.DataFrame(columns=df_all.columns)
    df_consolidable = df_all[df_all["Rut"].notna() & ~df_all["Rut"].isin(ruts_con_colision)]

    # 3. Consolidación por RUT
    def consolidar_grupo(g: pd.DataFrame) -> pd.Series:
        def primer_valido(col):
            vals = g[col].dropna()
            return vals.iloc[0] if not vals.empty else None

        nombres = g["Nombre_Completo"].dropna().tolist()
        nombre_final = max(nombres, key=len) if nombres else None

        # Priorizar telefono ingresado completo sobre uno autocompletado desde 8 digitos
        tels_directos = g[~g["Tel_Completado_8"]]["Celular"].dropna()
        tel_final = tels_directos.iloc[0] if not tels_directos.empty else primer_valido("Celular")

        correos_limpios = g[~g["Correo_Typo"]]["Correo_Electronico"].dropna()
        correo_final = correos_limpios.iloc[0] if not correos_limpios.empty else primer_valido("Correo_Electronico")

        comuna_final = primer_valido("Comuna")
        comunas_distintas = g["Comuna"].dropna().unique().tolist()
        alertas_grupo = set(filter(None, "; ".join(g["Alertas"].dropna()).split("; ")))

        if comuna_final:
            alertas_grupo.discard("SIN_COMUNA_REVISAR")
        if not correos_limpios.empty:
            alertas_grupo = {a for a in alertas_grupo if not a.startswith("CORREO_POSIBLE_TYPO")}
        # Si ya existe un celular completo en otro formulario de la misma persona, limpiar alerta de 8 digitos
        if not tels_directos.empty:
            alertas_grupo = {a for a in alertas_grupo if not a.startswith("TELEFONO_8_DIGITOS_COMPLETADO_569")}
        if len(comunas_distintas) > 1:
            alertas_grupo.add(f"CAMBIO_COMUNA ({' -> '.join(reversed(comunas_distintas))})")

        emps, vistos = [], set()
        for e in g["Nombre_Emprendimiento"].dropna():
            k = clave_emprendimiento(e)
            if k and k not in vistos and not SIN_EMPRENDIMIENTO_PATRON.search(e):
                vistos.add(k)
                emps.append(e)
        emp_principal = emps[0] if emps else primer_valido("Nombre_Emprendimiento")
        otros_emps = " | ".join(emps[1:]) if len(emps) > 1 else None

        descs = [d for d in g["Descripcion_Emprendimiento"].dropna() if len(d) > 3]
        desc_final = descs[0] if descs else None

        g_edad = g.dropna(subset=["Edad"])
        edad_final = int(g_edad["Edad"].iloc[0]) if not g_edad.empty else None
        anio_edad = int(g_edad["Anio"].iloc[0]) if (not g_edad.empty and pd.notna(g_edad["Anio"].iloc[0])) else None

        fuentes_unicas = list(dict.fromkeys(g["Fuente"].dropna().tolist()))

        return pd.Series({
            "Nombre_Completo": nombre_final,
            "Rut": g.name,
            "Edad": edad_final,
            "Anio_Edad": anio_edad,
            "Numero_Celular": tel_final,
            "Correo_Electronico": correo_final,
            "Es_San_Antonio": primer_valido("Es_San_Antonio"),
            "Comuna": comuna_final,
            "Sector_Localidad": primer_valido("Sector_Localidad"),
            "Direccion": primer_valido("Direccion"),
            "Nombre_Emprendimiento": emp_principal,
            "Descripcion_Emprendimiento": desc_final,
            "Otros_Emprendimientos": otros_emps,
            "Redes_Portafolio": primer_valido("Redes_Portafolio"),
            "Tipo_Registro": primer_valido("Tipo_Registro"),
            "Fecha_Ultimo_Registro": g["Fecha"].max().strftime("%Y-%m-%d") if g["Fecha"].notna().any() else None,
            "Total_Participaciones": len(fuentes_unicas),
            "Actividades_Participadas": " | ".join(fuentes_unicas),
            "Observaciones_Calidad": "; ".join(sorted(alertas_grupo)) if alertas_grupo else "OK",
        })

    con_rut = (
        df_consolidable.groupby("Rut", sort=False)
        .apply(consolidar_grupo, include_groups=False)
        .reset_index(drop=True)
    )

    sin_rut_raw = df_all[df_all["Rut"].isna() & (df_all["Es_San_Antonio"] != False)].copy()
    sin_rut_raw["_clave_persona"] = (
        sin_rut_raw["Correo_Electronico"].fillna("")
        + "|"
        + sin_rut_raw["Nombre_Completo"].fillna("").str.lower()
    )
    sin_rut = (
        sin_rut_raw.groupby("_clave_persona", sort=False)
        .agg({
            "Nombre_Completo": "first",
            "Rut": "first",
            "Edad": "first",
            "Celular": "first",
            "Correo_Electronico": "first",
            "Comuna": "first",
            "Direccion": "first",
            "Nombre_Emprendimiento": "first",
            "Descripcion_Emprendimiento": "first",
            "Fuente": lambda s: " | ".join(dict.fromkeys(s.dropna())),
            "Alertas": lambda s: "; ".join(sorted(set(filter(None, "; ".join(s.dropna()).split("; "))))) or "SIN_RUT_INGRESADO",
        })
        .reset_index(drop=True)
    )

    maestra = con_rut[con_rut["Es_San_Antonio"] == True].drop(columns=["Es_San_Antonio"])
    descartados = con_rut[con_rut["Es_San_Antonio"] == False].drop(columns=["Es_San_Antonio"])
    dudosos_con_rut = con_rut[con_rut["Es_San_Antonio"].isna()].drop(columns=["Es_San_Antonio"])

    # 4. Enriquecimiento opcional de solo lectura desde Catastro PST (solo campos NULL)
    idx_pst = cargar_referencia_pst(ARCHIVO_CATASTRO_PST)
    if idx_pst:
        print(f"[INFO] Referencia de solo lectura cargada: {ARCHIVO_CATASTRO_PST.name}")
    maestra = enriquecer_maestra_desde_pst(maestra, idx_pst)

    verificar_salida(maestra)

    ARCHIVO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    try:
        with pd.ExcelWriter(ARCHIVO_SALIDA, engine="openpyxl") as writer:
            maestra.fillna(VALOR_NULO).to_excel(writer, sheet_name="BD_Maestra_SanAntonio", index=False)
            dudosos_con_rut.fillna(VALOR_NULO).to_excel(writer, sheet_name="Revision_Comuna_Dudosa", index=False)
            sin_rut.fillna(VALOR_NULO).to_excel(writer, sheet_name="Revision_Sin_RUT_Valido", index=False)
            df_colisiones.drop(columns=["Correo_Typo", "Tel_Completado_8"], errors="ignore").fillna(VALOR_NULO).to_excel(
                writer, sheet_name="Revision_Colision_RUT", index=False
            )
            descartados.fillna(VALOR_NULO).to_excel(writer, sheet_name="Descartados_Otra_Comuna", index=False)
    except PermissionError:
        raise PermissionError(
            f"No se pudo guardar {ARCHIVO_SALIDA.name} porque está abierto en Excel. Ciérralo y vuelve a ejecutar."
        )

    n_enriq = maestra["Enriquecido_Catastro_PST"].notna().sum()
    print(f"Listo -> {ARCHIVO_SALIDA}")
    print(
        f"San Antonio consolidados: {len(maestra)} | Enriquecidos desde Catastro PST: {n_enriq} | "
        f"Sin RUT válido (SA/dudosa, únicos): {len(sin_rut)} | "
        f"Colisión de RUT: {len(df_colisiones)} filas ({len(ruts_con_colision)} RUTs) | "
        f"Comuna dudosa: {len(dudosos_con_rut)} | "
        f"Otras comunas: {len(descartados)}"
    )

if __name__ == "__main__":
    ejecutar_etl()
