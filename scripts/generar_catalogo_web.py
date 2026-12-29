import json
import re
from pathlib import Path
from datetime import datetime
from urllib.parse import quote_plus
import pandas as pd

# ================= CONFIGURACIÓN DE RUTAS =================
BASE_DIR = Path(__file__).resolve().parent.parent
ARCHIVO_EXCEL = BASE_DIR / "datos" / "CATASTRO_PST_2026_OPTIMIZADO.xlsx"
HOJA_CATALOGO = "Vista_Catalogo_Digital"
ARCHIVO_HTML_SALIDA = BASE_DIR / "web" / "index.html"

# MODO_PUBLICACION:
# - "AUTORIZADOS": Incluye SOLO prestadores con Autoriza_Difusion_Municipal == "SI" (publicación oficial).
# - "DEMO_INTERNA": Incluye también "FALTA_CONFIRMAR_DIFUSION" (solo revisión interna en oficina).
MODO_PUBLICACION = "AUTORIZADOS"

# ================= LISTA BLANCA ESTRICTA DE CAMPOS PÚBLICOS =================
# Ningún campo privado (RUT, Razón Social, Patente, Dueño, Encargado, Observaciones)
# entra jamás al procesamiento ni al archivo HTML final.
COLUMNAS_PUBLICAS_PERMITIDAS = {
    "ID_PST",
    "Rubro_Principal",
    "Subtipo",
    "Nombre_Fantasia",
    "Sector",
    "Direccion",
    "Especialidad_Descripcion",
    "Horario_Atencion",
    "Medios_Pago",
    "Telefono_Publico",
    "Instagram",
    "Facebook",
    "Web_o_Enlace",
    "Correo_Publico",
    "Atributos_y_Accesibilidad",
    "Registro_SERNATUR",
    "Estado_Catalogo",
}

# Mapeo de rubros a los 4 bloques temáticos (Paleta RRSS Turismo 2026-2027)
BLOQUES = {
    "Gastronomía": {
        "id": "sabores",
        "nombre": "Sabores del Litoral",
        "color": "#F49935",
        "subtitulo": "Restaurantes, cafeterías, picadas y gastronomía local · Enoturismo Chile",
    },
    "Alojamientos": {
        "id": "alojar",
        "nombre": "Dónde Alojar",
        "color": "#16B7CB",
        "subtitulo": "Hoteles, hostales, cabañas y residenciales de la comuna",
    },
    "Artesanía": {
        "id": "cultura",
        "nombre": "Cultura, Patrimonio y Oficios",
        "color": "#EC6B83",
        "subtitulo": "Artesanía local, oficios y espacios culturales · Chile Cultura",
    },
    "Servicios Culturales": {
        "id": "cultura",
        "nombre": "Cultura, Patrimonio y Oficios",
        "color": "#EC6B83",
        "subtitulo": "Artesanía local, oficios y espacios culturales · Chile Cultura",
    },
}

BLOQUE_EXPERIENCIAS = {
    "id": "experiencias",
    "nombre": "Experiencias, Tours y Movilidad",
    "color": "#ADCC54",
    "subtitulo": "Guías, agencias, transporte turístico, deporte y aventura",
}

IG_INVALIDOS = {"@la", "@el", "@los", "@las", "@cafe", "@de", "@san"}

def valor_limpio(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    return None if (not s or s.upper() == "NULL") else s

def limpiar_atributos(raw_attr):
    s = valor_limpio(raw_attr)
    if not s:
        return []
    resultado, vistos = [], set()
    for parte in s.split(" | "):
        p = re.sub(r"\s*\(LLA DE RUEDAS\)", "", parte.strip(), flags=re.IGNORECASE).strip()
        if not p or re.search(r":\s*\.+$", p):
            continue
        if p.lower() not in vistos:
            vistos.add(p.lower())
            resultado.append(p)
    return resultado

def extraer_whatsapp_y_telefonos(tel_raw):
    s = valor_limpio(tel_raw)
    if not s:
        return [], None
    tels = [t.strip() for t in s.split(" / ") if t.strip()]
    wa_url = None
    for t in tels:
        dig = re.sub(r"\D", "", t)
        if len(dig) == 11 and dig.startswith("569"):
            wa_url = f"https://wa.me/{dig}"
            break
    return tels, wa_url

def limpiar_ig_publico(ig_raw):
    s = valor_limpio(ig_raw)
    if not s:
        return None, None
    if "instagram.com" in s.lower():
        url = s if s.startswith("http") else f"https://{s}"
        user = url.rstrip("/").split("/")[-1].split("?")[0]
        if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._]{2,29}$", user):
            return None, None
        return f"@{user}", f"https://www.instagram.com/{user}/"
    user = s.lstrip("@").strip()
    if not re.match(r"^[A-Za-z0-9][A-Za-z0-9._]{2,29}$", user) or user.endswith("."):
        return None, None
    handle = f"@{user}"
    if len(handle) <= 4 or handle.lower() in IG_INVALIDOS:
        return None, None
    return handle, f"https://www.instagram.com/{user}/"

def limpiar_web_publica(web_raw):
    s = valor_limpio(web_raw)
    if not s:
        return None
    if s.startswith(("http://", "https://")):
        return s
    if "." in s and " " not in s:
        return f"https://{s}"
    return None

def construir_maps_url(nombre, direccion, sector):
    partes = [p for p in (nombre, direccion, sector, "San Antonio, Valparaíso, Chile") if p]
    if not partes:
        return None
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(", ".join(partes))

def cargar_datos_publicos():
    if not ARCHIVO_EXCEL.exists():
        raise FileNotFoundError(
            f"No se encontró {ARCHIVO_EXCEL}. Ejecuta primero scripts/optimizar_catastro_pst.py."
        )

    df = pd.read_excel(ARCHIVO_EXCEL, sheet_name=HOJA_CATALOGO, keep_default_na=False)
    df = df[[c for c in df.columns if c in COLUMNAS_PUBLICAS_PERMITIDAS]].copy()

    estados_validos = (
        {"LISTO_CATALOGO", "AUTORIZADO_FALTAN_DATOS"}
        if MODO_PUBLICACION == "AUTORIZADOS"
        else {"LISTO_CATALOGO", "AUTORIZADO_FALTAN_DATOS", "FALTA_CONFIRMAR_DIFUSION"}
    )
    df = df[df["Estado_Catalogo"].isin(estados_validos)].copy()

    items = []
    for _, row in df.iterrows():
        rubro = valor_limpio(row.get("Rubro_Principal")) or "Otros Servicios"
        sernatur_vigente = (valor_limpio(row.get("Registro_SERNATUR")) == "SI")
        # Regla legal (Ley 20.423): nunca publicar alojamientos sin registro SERNATUR vigente
        if rubro == "Alojamientos" and not sernatur_vigente:
            continue
        bloque = BLOQUES.get(rubro, BLOQUE_EXPERIENCIAS)
        nombre = valor_limpio(row.get("Nombre_Fantasia"))
        if not nombre:
            continue

        sector = valor_limpio(row.get("Sector"))
        direccion = valor_limpio(row.get("Direccion"))
        tels, wa_url = extraer_whatsapp_y_telefonos(row.get("Telefono_Publico"))
        ig_handle, ig_url = limpiar_ig_publico(row.get("Instagram"))
        web_url = limpiar_web_publica(row.get("Web_o_Enlace"))
        correo = valor_limpio(row.get("Correo_Publico"))
        horario = valor_limpio(row.get("Horario_Atencion"))
        pagos = valor_limpio(row.get("Medios_Pago"))
        desc = valor_limpio(row.get("Especialidad_Descripcion"))
        atributos = limpiar_atributos(row.get("Atributos_y_Accesibilidad"))

        attr_text = " ".join(atributos).lower()
        flags = {
            "accesible": "silla de ruedas" in attr_text or "braille" in attr_text or "señas" in attr_text,
            "vegano": "vegana" in attr_text or "vegetariana" in attr_text,
            "ingles": "inglés" in attr_text or "ingles" in attr_text or "idiomas" in attr_text,
            "whatsapp": wa_url is not None,
        }

        items.append({
            "id": valor_limpio(row.get("ID_PST")),
            "bloque_id": bloque["id"],
            "bloque_nombre": bloque["nombre"],
            "bloque_color": bloque["color"],
            "rubro": rubro,
            "subtipo": valor_limpio(row.get("Subtipo")),
            "nombre": nombre,
            "sector": sector or "San Antonio",
            "direccion": direccion,
            "descripcion": desc,
            "horario": horario,
            "pagos": pagos,
            "telefonos": tels,
            "whatsapp": wa_url,
            "instagram": ig_handle,
            "instagram_url": ig_url,
            "web": web_url,
            "correo": correo,
            "maps_url": construir_maps_url(nombre, direccion, sector),
            "atributos": atributos,
            "sernatur_vigente": sernatur_vigente,
            "flags": flags,
        })

    orden_bloque = {"sabores": 1, "alojar": 2, "cultura": 3, "experiencias": 4}
    items.sort(key=lambda x: (orden_bloque.get(x["bloque_id"], 9), x["sector"].lower(), x["nombre"].lower()))
    return items

def generar_html(items):
    datos_json = json.dumps(items, ensure_ascii=False).replace("</", "<\\/")
    fecha_act = datetime.now().strftime("%d/%m/%Y")
    banner_modo = ""
    if MODO_PUBLICACION != "AUTORIZADOS":
        banner_modo = (
            '<div class="demo-banner">Vista previa interna: incluye prestadores pendientes de confirmar autorización de difusión</div>'
        )

    # Diseno bajo unslop-turismo-san-antonio:
    # - Reglas municipales (Nivel 1): Montserrat Black/Light, Paleta Institucional (#4C67A7, #FEEE00, #FEFEFE)
    #   + Paleta RRSS (#F49935, #16B7CB, #EC6B83, #ADCC54) sin verde descartado, contraste >= 4.5:1.
    # - Unslop (Nivel 2): grilla de 4px, cero degradados entre tonos, cero emojis en UI (solo SVG 16px trazo 1.5),
    #   chrome calmo con 1 accion primaria por tarjeta, radios anidados y transiciones discretas.
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Catálogo de Servicios Turísticos · San Antonio 2026-2027</title>
  <meta name="description" content="Catálogo oficial de servicios turísticos verificados de San Antonio 2026-2027: gastronomía local, alojamientos registrados y artesanía." />
  <meta name="theme-color" content="#4C67A7" />
  <link rel="manifest" href="./manifest.webmanifest" />
  <link rel="apple-touch-icon" href="./icons/apple-touch-icon.png" />
  <link rel="icon" type="image/png" sizes="192x192" href="./icons/icon-192.png" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@300;400;600;900&display=swap" rel="stylesheet" />
  <style>
    :root {{
      /* Paleta RRSS Turismo 2026-2027 */
      --rosa: #EC6B83;
      --oliva: #ADCC54;
      --cian: #16B7CB;
      --naranja: #F49935;
      /* Paleta Institucional Oficial */
      --azul-inst: #4C67A7;
      --azul-inst-hover: #3D558F;
      --amarillo-inst: #FEEE00;
      --blanco: #FEFEFE;
      /* Neutros calmos tintados al litoral */
      --fondo: #F5F7FA;
      --superficie-suave: #EEF2F7;
      --texto: #111827;
      --texto-sec: #4B5565;
      --texto-muted: #526071;
      --borde: rgba(17, 24, 39, 0.10);
      --borde-fuerte: rgba(17, 24, 39, 0.20);
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      font-family: 'Montserrat', sans-serif;
      background-color: var(--fondo);
      color: var(--texto);
      line-height: 1.5;
      -webkit-font-smoothing: antialiased;
    }}

    .skip-link {{
      position: absolute;
      left: -9999px;
      top: 8px;
      z-index: 100;
      background: var(--amarillo-inst);
      color: var(--texto);
      font-weight: 600;
      font-size: 0.875rem;
      padding: 8px 14px;
      border-radius: 8px;
      text-decoration: none;
      border: 2px solid var(--texto);
    }}
    .skip-link:focus {{
      left: 16px;
    }}

    .demo-banner {{
      background: var(--amarillo-inst);
      color: var(--texto);
      text-align: center;
      font-weight: 600;
      font-size: 0.85rem;
      padding: 8px 16px;
      border-bottom: 1px solid var(--borde);
    }}
    .aviso-offline {{
      background: #FFFBEB;
      color: #92400E;
      text-align: center;
      font-weight: 600;
      font-size: 0.8rem;
      padding: 8px 16px;
      border-bottom: 1px solid rgba(146, 64, 14, 0.22);
    }}
    .aviso-offline[hidden] {{ display: none; }}
    .btn-instalar {{
      font-family: 'Montserrat', sans-serif;
      font-size: 0.78rem;
      font-weight: 600;
      height: 32px;
      padding: 0 12px;
      border-radius: 8px;
      border: 1px solid var(--amarillo-inst);
      background: var(--amarillo-inst);
      color: var(--texto);
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      white-space: nowrap;
      transition: background-color 150ms ease, border-color 150ms ease;
    }}
    .btn-instalar:hover {{ background: #E9DA00; border-color: #E9DA00; }}
    .btn-instalar:focus-visible {{ outline: 2px solid var(--blanco); outline-offset: 2px; }}
    .btn-instalar[hidden] {{ display: none; }}

    /* Cabecera institucional limpia (sin degradados hue-a-hue) */
    header.hero {{
      background-color: var(--azul-inst);
      color: var(--blanco);
      padding: 40px 24px 36px;
      position: relative;
    }}
    .franja-territorio {{
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      height: 6px;
      width: 100%;
    }}
    .hero-inner {{
      max-width: 1200px;
      margin: 0 auto;
    }}
    .hero-top-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      margin-bottom: 12px;
    }}
    .nav-enlace {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      text-decoration: none;
      font-size: 0.8125rem;
      font-weight: 600;
      color: var(--blanco);
      background: #354B82;
      border: 1px solid rgba(254, 254, 254, 0.34);
      padding: 6px 12px;
      border-radius: 8px;
      transition: background-color 150ms ease, border-color 150ms ease;
    }}
    .nav-enlace:hover {{
      background: #2C3F6E;
      border-color: rgba(254, 254, 254, 0.55);
    }}
    .nav-enlace:focus-visible {{ outline: 2px solid var(--amarillo-inst); outline-offset: 2px; }}
    .hero-acciones {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      flex-shrink: 0;
    }}
    .selector-idioma {{
      font-family: 'Montserrat', sans-serif;
      font-size: 0.8125rem;
      font-weight: 600;
      height: 32px;
      padding: 0 10px;
      border-radius: 8px;
      border: 1px solid rgba(254, 254, 254, 0.34);
      background: #354B82;
      color: var(--blanco);
      cursor: pointer;
      transition: background-color 150ms ease, border-color 150ms ease;
    }}
    .selector-idioma:hover {{
      background: #2C3F6E;
      border-color: rgba(254, 254, 254, 0.55);
    }}
    .selector-idioma:focus-visible {{
      outline: 2px solid var(--amarillo-inst);
      outline-offset: 2px;
    }}
    .selector-idioma option {{
      background: var(--blanco);
      color: var(--texto);
    }}
    .kicker {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 0.8125rem;
      font-weight: 600;
      color: var(--amarillo-inst);
      margin-bottom: 12px;
    }}
    header.hero h1 {{
      font-weight: 900;
      font-size: clamp(2rem, 4vw, 2.75rem);
      line-height: 1.12;
      letter-spacing: -0.02em;
      margin-bottom: 12px;
      max-width: 780px;
    }}
    header.hero p.lema {{
      font-weight: 300;
      font-size: clamp(1rem, 1.8vw, 1.25rem);
      max-width: 720px;
      color: rgba(254, 254, 254, 0.92);
      margin-bottom: 24px;
    }}
    .hero-meta {{
      display: flex;
      flex-wrap: wrap;
      gap: 20px;
      padding-top: 16px;
      border-top: 1px solid rgba(254, 254, 254, 0.18);
      font-size: 0.8125rem;
      font-weight: 400;
      color: rgba(254, 254, 254, 0.88);
    }}
    .hero-meta-item {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-variant-numeric: tabular-nums;
    }}

    /* Contenedor principal en grilla de 4px */
    main {{
      max-width: 1200px;
      margin: 24px auto 48px;
      padding: 0 24px;
    }}
    @media (max-width: 640px) {{
      header.hero {{ padding: 28px 16px 24px; }}
      main {{ padding: 0 16px; margin-top: 16px; }}
    }}

    /* Panel de filtros */
    .panel-filtros {{
      background: var(--blanco);
      border-radius: 12px;
      padding: 20px;
      border: 1px solid var(--borde);
      margin-bottom: 20px;
    }}

    .tabs-bloques {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 16px;
    }}
    .tab-btn {{
      border: 1px solid var(--borde);
      background: var(--blanco);
      color: var(--texto);
      font-family: 'Montserrat', sans-serif;
      font-weight: 600;
      font-size: 0.875rem;
      height: 36px;
      padding: 0 14px;
      border-radius: 8px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
    }}
    .tab-btn .dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
    }}
    .tab-btn .cnt {{
      font-weight: 400;
      font-size: 0.8125rem;
      color: var(--texto-muted);
      font-variant-numeric: tabular-nums;
    }}
    .tab-btn:hover {{
      background: var(--superficie-suave);
      border-color: var(--borde-fuerte);
    }}
    .tab-btn:focus-visible,
    input[type="search"]:focus-visible,
    select:focus-visible,
    .btn-limpiar:focus-visible,
    .chip:focus-visible,
    .btn-acc:focus-visible {{
      outline: 2px solid var(--azul-inst);
      outline-offset: 2px;
    }}
    /* Contraste WCAG >= 4.5:1 en todos los tabs activos */
    .tab-btn.active {{
      border-color: transparent;
      background: var(--azul-inst);
      color: var(--blanco);
    }}
    .tab-btn.active .cnt {{ color: rgba(254, 254, 254, 0.86); }}
    .tab-btn.active .dot {{ background: var(--amarillo-inst) !important; }}

    .tab-btn.active[data-bloque="sabores"] {{ background: var(--naranja); color: var(--texto); }}
    .tab-btn.active[data-bloque="alojar"] {{ background: var(--cian); color: var(--texto); }}
    .tab-btn.active[data-bloque="cultura"] {{ background: var(--rosa); color: var(--texto); }}
    .tab-btn.active[data-bloque="experiencias"] {{ background: var(--oliva); color: var(--texto); }}
    .tab-btn.active[data-bloque="sabores"] .cnt,
    .tab-btn.active[data-bloque="alojar"] .cnt,
    .tab-btn.active[data-bloque="cultura"] .cnt,
    .tab-btn.active[data-bloque="experiencias"] .cnt {{ color: rgba(17, 24, 39, 0.78); }}
    .tab-btn.active[data-bloque="sabores"] .dot,
    .tab-btn.active[data-bloque="alojar"] .dot,
    .tab-btn.active[data-bloque="cultura"] .dot,
    .tab-btn.active[data-bloque="experiencias"] .dot {{ background: var(--texto) !important; }}

    .controles-grid {{
      display: grid;
      grid-template-columns: 2fr 1fr 1fr auto;
      gap: 12px;
      align-items: center;
    }}
    @media (max-width: 840px) {{
      .controles-grid {{ grid-template-columns: 1fr 1fr; }}
      .controles-grid .buscador-wrap {{ grid-column: 1 / -1; }}
    }}
    @media (max-width: 520px) {{
      .controles-grid {{ grid-template-columns: 1fr; }}
    }}

    .buscador-wrap {{
      position: relative;
      display: flex;
      align-items: center;
    }}
    .buscador-ico {{
      position: absolute;
      left: 12px;
      color: var(--texto-muted);
      pointer-events: none;
      display: inline-flex;
    }}
    input[type="search"], select {{
      width: 100%;
      height: 40px;
      padding: 0 12px;
      border: 1px solid var(--borde-fuerte);
      border-radius: 8px;
      font-family: 'Montserrat', sans-serif;
      font-size: 0.875rem;
      color: var(--texto);
      background: var(--blanco);
      transition: border-color 150ms ease;
    }}
    input[type="search"] {{ padding-left: 36px; }}
    input[type="search"]:focus, select:focus {{
      outline: none;
      border-color: var(--azul-inst);
    }}
    .btn-limpiar {{
      height: 40px;
      padding: 0 16px;
      background: var(--blanco);
      border: 1px solid var(--borde-fuerte);
      border-radius: 8px;
      color: var(--texto-sec);
      font-family: 'Montserrat', sans-serif;
      font-weight: 600;
      font-size: 0.8125rem;
      cursor: pointer;
      transition: background-color 150ms ease, color 150ms ease;
    }}
    .btn-limpiar:hover {{
      background: var(--superficie-suave);
      color: var(--texto);
    }}

    .chips-rapidos {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 16px;
      padding-top: 16px;
      border-top: 1px solid var(--borde);
      align-items: center;
    }}
    .chips-label {{
      font-size: 0.8125rem;
      font-weight: 600;
      color: var(--texto-sec);
      margin-right: 4px;
    }}
    .chip {{
      height: 32px;
      padding: 0 12px;
      border: 1px solid var(--borde);
      background: var(--fondo);
      color: var(--texto-sec);
      font-family: 'Montserrat', sans-serif;
      font-size: 0.8125rem;
      font-weight: 600;
      border-radius: 8px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
    }}
    .chip:hover {{
      border-color: var(--borde-fuerte);
      color: var(--texto);
    }}
    .chip.active {{
      background: var(--azul-inst);
      color: var(--blanco);
      border-color: var(--azul-inst);
    }}

    /* Barra de estado */
    .barra-estado {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 16px;
      font-size: 0.875rem;
      color: var(--texto-sec);
      font-variant-numeric: tabular-nums;
    }}
    .barra-estado strong {{ color: var(--texto); font-weight: 900; }}

    /* Grid de tarjetas */
    .grid-cards {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
      gap: 16px;
    }}
    @media (max-width: 420px) {{
      .grid-cards {{ grid-template-columns: 1fr; }}
    }}

    .card {{
      background: var(--blanco);
      border-radius: 12px;
      border: 1px solid var(--borde);
      border-top: 4px solid var(--azul-inst);
      padding: 20px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 16px;
      transition: border-color 160ms ease, box-shadow 160ms ease;
    }}
    .card:hover {{
      border-color: var(--borde-fuerte);
      box-shadow: 0 4px 12px rgba(17, 24, 39, 0.06);
    }}

    .card-top {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      margin-bottom: 8px;
    }}
    .etiqueta-bloque {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 0.75rem;
      font-weight: 600;
      color: var(--texto-sec);
    }}
    .etiqueta-bloque .dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
    }}

    .card h2 {{
      font-weight: 900;
      font-size: 1.125rem;
      line-height: 1.25;
      color: var(--texto);
      margin-bottom: 4px;
    }}
    .card .subtipo {{
      font-weight: 300;
      font-size: 0.875rem;
      color: var(--texto-sec);
      margin-bottom: 12px;
    }}
    .card .desc {{
      font-weight: 300;
      font-size: 0.875rem;
      color: var(--texto);
      margin-bottom: 12px;
    }}

    .datos-lista {{
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 8px;
      font-size: 0.8125rem;
      color: var(--texto-sec);
    }}
    .datos-lista li {{
      display: flex;
      gap: 8px;
      align-items: flex-start;
    }}
    .datos-lista .ico {{
      width: 16px;
      height: 16px;
      margin-top: 2px;
      flex-shrink: 0;
      color: var(--texto-muted);
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }}
    .datos-lista .dato-txt {{
      word-break: break-word;
      white-space: pre-line;
      font-variant-numeric: tabular-nums;
    }}

    .tags-atributos {{
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 12px;
    }}
    .tag-attr {{
      font-size: 0.75rem;
      font-weight: 400;
      background: var(--fondo);
      color: var(--texto-sec);
      border: 1px solid var(--borde);
      padding: 2px 8px;
      border-radius: 6px;
    }}

    /* Acciones: 1 boton primario institucional + botones secundarios sobrios */
    .acciones {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      padding-top: 12px;
      border-top: 1px solid var(--borde);
    }}
    .btn-acc {{
      text-decoration: none;
      font-size: 0.8125rem;
      font-weight: 600;
      height: 34px;
      padding: 0 12px;
      border-radius: 8px;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: 1px solid var(--borde-fuerte);
      background: var(--blanco);
      color: var(--texto);
      transition: background-color 150ms ease, border-color 150ms ease, color 150ms ease;
    }}
    .btn-acc:hover {{
      background: var(--superficie-suave);
    }}
    .btn-primario {{
      background: var(--azul-inst);
      border-color: var(--azul-inst);
      color: var(--blanco);
    }}
    .btn-primario:hover {{
      background: var(--azul-inst-hover);
      border-color: var(--azul-inst-hover);
      color: var(--blanco);
    }}

    .vacio {{
      text-align: center;
      background: var(--blanco);
      border-radius: 12px;
      padding: 40px 24px;
      border: 1px dashed var(--borde-fuerte);
      color: var(--texto-sec);
    }}
    .vacio h3 {{
      font-weight: 900;
      color: var(--texto);
      margin-bottom: 8px;
    }}

    footer {{
      background: var(--azul-inst);
      color: var(--blanco);
      padding: 32px 24px;
    }}
    .footer-inner {{
      max-width: 1200px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 16px;
      font-size: 0.8125rem;
      font-weight: 300;
    }}
    .footer-inner strong {{
      font-weight: 900;
      display: block;
      margin-bottom: 4px;
    }}
    .footer-accent {{
      color: var(--amarillo-inst);
      font-weight: 600;
    }}
    svg.ic {{
      width: 16px;
      height: 16px;
      stroke: currentColor;
      fill: none;
      stroke-width: 1.5;
      stroke-linecap: round;
      stroke-linejoin: round;
      flex-shrink: 0;
    }}
  </style>
</head>
<body>
  <a class="skip-link" id="skip-link" href="#contenido-principal">Saltar al contenido</a>
  {banner_modo}
  <header class="hero">
    <div class="hero-inner">
      <div class="hero-top-row">
        <div class="kicker" id="hero-kicker" style="margin-bottom:0">Oficina de Turismo · Ilustre Municipalidad de San Antonio · 2026-2027</div>
        <div class="hero-acciones">
          <button type="button" class="btn-instalar" id="btn-instalar-app" hidden>
            <svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" x2="12" y1="15" y2="3"/></svg>
            <span id="txt-btn-instalar">Instalar app</span>
          </button>
          <select id="selector-idioma" class="selector-idioma" aria-label="Idioma">
            <option value="es">ES</option>
            <option value="en" disabled>EN</option>
            <option value="pt" disabled>PT</option>
            <option value="fr" disabled>FR</option>
            <option value="it" disabled>IT</option>
            <option value="de" disabled>DE</option>
            <option value="zh" disabled>ZH</option>
            <option value="ja" disabled>JA</option>
            <option value="ru" disabled>RU</option>
          </select>
          <a class="nav-enlace" id="link-nav-rutas" href="rutas.html">Rutas audioguiadas</a>
        </div>
      </div>
      <h1 id="hero-h1">Catálogo de Servicios Turísticos</h1>
      <p class="lema" id="hero-lema">Herencia costera y memoria del litoral. Explora gastronomía local, alojamientos y oficios verificados de la comuna de San Antonio.</p>
      <div class="hero-meta">
        <span class="hero-meta-item">
          <svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>
          Paseo Bellamar · Ex Estación · Punta Panul · Barrancas · Llolleo · Leyda · Cuncumén
        </span>
        <span class="hero-meta-item">
          <svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10Z"/></svg>
          <span id="txt-alianzas">Alianzas: Enoturismo Chile · Chile Cultura</span>
        </span>
        <span class="hero-meta-item" id="meta-total"></span>
      </div>
    </div>
  </header>
  <div class="franja-territorio" aria-hidden="true">
    <div style="background:#F49935"></div>
    <div style="background:#16B7CB"></div>
    <div style="background:#EC6B83"></div>
    <div style="background:#ADCC54"></div>
  </div>
  <div class="aviso-offline" id="aviso-offline" role="status" aria-live="polite" hidden>
    Sin conexión · Estás viendo el catálogo guardado en este dispositivo
  </div>

  <main id="contenido-principal">
    <section class="panel-filtros" id="panel-filtros" aria-label="Filtros del catálogo">
      <div class="tabs-bloques" id="tabs-bloques" role="tablist" aria-label="Bloques temáticos"></div>

      <div class="controles-grid">
        <div class="buscador-wrap">
          <span class="buscador-ico" aria-hidden="true">
            <svg class="ic" viewBox="0 0 24 24"><circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>
          </span>
          <input type="search" id="buscador" placeholder="Buscar por nombre, sector o especialidad" aria-label="Buscar prestador" />
        </div>
        <select id="filtro-sector" aria-label="Filtrar por sector">
          <option value="">Todos los sectores</option>
        </select>
        <select id="filtro-subtipo" aria-label="Filtrar por categoría">
          <option value="">Todas las categorías</option>
        </select>
        <button type="button" class="btn-limpiar" id="btn-limpiar">Limpiar</button>
      </div>

      <div class="chips-rapidos">
        <span class="chips-label" id="chips-label">Filtros rápidos</span>
        <button type="button" class="chip" aria-pressed="false" data-flag="accesible">Accesibilidad</button>
        <button type="button" class="chip" aria-pressed="false" data-flag="vegano">Opción vegana o vegetariana</button>
        <button type="button" class="chip" aria-pressed="false" data-flag="ingles">Atención en inglés</button>
        <button type="button" class="chip" aria-pressed="false" data-flag="whatsapp">Con WhatsApp</button>
      </div>
    </section>

    <div class="barra-estado">
      <div id="contador-resultados"></div>
      <div id="fecha-actualizacion">Actualizado al {fecha_act}</div>
    </div>

    <section class="grid-cards" id="grid-cards" aria-live="polite"></section>
  </main>

  <footer>
    <div class="footer-inner">
      <div>
        <strong id="footer-titulo">Oficina de Turismo · Departamento de Desarrollo Económico</strong>
        <span id="footer-sub">Ilustre Municipalidad de San Antonio · Temporada 2026-2027</span><br />
        <span class="footer-accent" id="footer-lema">Herencia costera y memoria del litoral</span>
      </div>
      <div>
        <span id="footer-cta-1">¿Tienes un servicio turístico en San Antonio y quieres sumarte o actualizar tus datos?</span><br />
        <span id="footer-cta-2">Acércate a la Oficina de Turismo Municipal para integrarte al catastro oficial.</span>
      </div>
    </div>
  </footer>

  <script>
    const PRESTADORES = {datos_json};
    const FECHA_ACT = "{fecha_act}";
    const LANG_STORAGE_KEY = "turismo_san_antonio_lang_v1";
    const IDIOMAS_VALIDOS = ["es", "en", "pt", "fr", "it", "de", "zh", "ja", "ru"];

    const UI_ES = {{
      doc_title: "Catálogo de Servicios Turísticos · San Antonio 2026-2027",
      skip_link: "Saltar al contenido",
      kicker: "Oficina de Turismo · Ilustre Municipalidad de San Antonio · 2026-2027",
      nav_rutas: "Rutas audioguiadas",
      hero_h1: "Catálogo de Servicios Turísticos",
      hero_lema: "Herencia costera y memoria del litoral. Explora gastronomía local, alojamientos y oficios verificados de la comuna de San Antonio.",
      alianzas: "Alianzas: Enoturismo Chile · Chile Cultura",
      meta_total: "{{n}} prestadores verificados",
      bloque_todos: "Todos",
      bloque_sabores: "Sabores del Litoral",
      bloque_alojar: "Dónde Alojar",
      bloque_cultura: "Cultura, Patrimonio y Oficios",
      bloque_experiencias: "Experiencias, Tours y Movilidad",
      placeholder_buscar: "Buscar por nombre, sector o especialidad",
      opt_todos_sectores: "Todos los sectores",
      opt_todas_categorias: "Todas las categorías",
      btn_limpiar: "Limpiar",
      chips_label: "Filtros rápidos",
      chip_accesible: "Accesibilidad",
      chip_vegano: "Opción vegana o vegetariana",
      chip_ingles: "Atención en inglés",
      chip_whatsapp: "Con WhatsApp",
      mostrando_res: "Mostrando {{visibles}} de {{total}} servicios turísticos",
      actualizado_al: "Actualizado al {{fecha}}",
      btn_whatsapp: "WhatsApp",
      btn_llamar: "Llamar",
      btn_como_llegar: "Cómo llegar",
      btn_sitio_web: "Sitio web",
      vacio_h3: "Sin resultados para esta búsqueda",
      vacio_p: "Prueba quitando alguno de los filtros o seleccionando otro sector de San Antonio.",
      btn_limpiar_filtros: "Limpiar filtros",
      footer_titulo: "Oficina de Turismo · Departamento de Desarrollo Económico",
      footer_sub: "Ilustre Municipalidad de San Antonio · Temporada 2026-2027",
      footer_lema: "Herencia costera y memoria del litoral",
      footer_cta_1: "¿Tienes un servicio turístico en San Antonio y quieres sumarte o actualizar tus datos?",
      footer_cta_2: "Acércate a la Oficina de Turismo Municipal para integrarte al catastro oficial.",
      label_idioma: "Idioma",
      btn_instalar_app: "Instalar app",
      aviso_sin_conexion: "Sin conexión · Estás viendo el catálogo guardado en este dispositivo",
      destacado: "Destacado",
      aria_filtros: "Filtros del catálogo",
      aria_bloques: "Bloques temáticos",
      aria_buscar: "Buscar prestador",
      aria_sector: "Filtrar por sector",
      aria_categoria: "Filtrar por categoría"
    }};
    const i18nCache = {{}};
    let i18nActual = null;

    function t(clave, vars) {{
      let txt = (i18nActual && i18nActual.ui && i18nActual.ui[clave]) || UI_ES[clave] || "";
      if (vars && typeof vars === "object") {{
        Object.keys(vars).forEach(k => {{
          txt = txt.replaceAll("{{" + k + "}}", String(vars[k]));
        }});
      }}
      return txt;
    }}

    function trMapa(seccion, valor) {{
      if (!valor) return "";
      if (i18nActual && i18nActual[seccion] && i18nActual[seccion][valor]) {{
        return i18nActual[seccion][valor];
      }}
      return valor;
    }}

    function trSubtipoORubro(p) {{
      if (p.subtipo) return trMapa("subtipos", p.subtipo);
      return trMapa("rubros", p.rubro);
    }}

    function trTextoFicha(valor) {{
      const limpio = String(valor ?? "").trim();
      if (!limpio) return "";
      if (!i18nActual || estado.lang === "es") return limpio;
      const mapa = i18nActual.textos_fichas;
      if (!mapa) return limpio;
      if (mapa[limpio]) return mapa[limpio];
      const claveNorm = norm(limpio);
      const matchKey = Object.keys(mapa).find(k => norm(k) === claveNorm);
      return matchKey ? mapa[matchKey] : limpio;
    }}

    function trDescripcion(desc) {{
      const limpio = String(desc ?? "").trim();
      if (!limpio) return "";
      if (!i18nActual || estado.lang === "es") return limpio;
      const etiqDest = t("destacado") || "Destacado";
      const m = limpio.match(/^(.*?)\\s*\\|\\s*Destacado:\\s*(.+)$/i);
      if (m) {{
        const esp = trTextoFicha(m[1]);
        const dest = trTextoFicha(m[2]);
        return `${{esp}} | ${{etiqDest}}: ${{dest}}`;
      }}
      const mSolo = limpio.match(/^Destacado:\\s*(.+)$/i);
      if (mSolo) {{
        return `${{etiqDest}}: ${{trTextoFicha(mSolo[1])}}`;
      }}
      return trTextoFicha(limpio);
    }}

    function escaparRegex(s) {{
      return s.replace(/[.*+?^${{}}()|[\\]\\\\]/g, "\\\\$&");
    }}

    function patronSinTildes(clave) {{
      const mapa = {{
        a: "[aáAÁ]", e: "[eéEÉ]", i: "[iíIÍ]", o: "[oóOÓ]", u: "[uúüUÚÜ]", n: "[nñNÑ]"
      }};
      return clave.split("").map(ch => mapa[ch] || escaparRegex(ch)).join("");
    }}

    function reemplazarVocabUnaPasada(texto, mapaEntradas) {{
      const ordenadas = Object.entries(mapaEntradas)
        .filter(([, v]) => Boolean(v))
        .sort((a, b) => b[0].length - a[0].length);
      if (!ordenadas.length) return texto;
      const lookup = new Map(ordenadas.map(([k, v]) => [norm(k), v]));
      const patron = ordenadas.map(([k]) => patronSinTildes(k)).join("|");
      const re = new RegExp("(^|[^\\\\p{{L}}])(" + patron + ")(?=$|[^\\\\p{{L}}])", "giu");
      return texto.replace(re, (completo, pre, match) => {{
        const trad = lookup.get(norm(match));
        return trad ? pre + trad : completo;
      }});
    }}

    function trHorario(horario) {{
      const orig = String(horario ?? "");
      if (!orig || !i18nActual || estado.lang === "es" || !i18nActual.horarios_vocab) return orig;
      const vocab = i18nActual.horarios_vocab;
      let res = orig;

      // 1. Abreviaciones entre parentesis como (D), (L a J), ( V y S)
      if (vocab.abreviaciones) {{
        res = res.replace(/\\(([^)]+)\\)/g, (completo, interno) => {{
          const clave = "(" + norm(interno).replace(/\\s+/g, " ").trim() + ")";
          return vocab.abreviaciones[clave] || completo;
        }});
      }}

      // 2. Expresiones multipalabra y dias en una sola pasada (sin re-traducir reemplazos ni tocar horas)
      const mapaHor = Object.assign({{}}, vocab.expresiones || {{}}, vocab.dias || {{}});
      res = reemplazarVocabUnaPasada(res, mapaHor);

      // 3. Conectores contextuales (sin tocar "a.m." ni numeros)
      const con = vocab.conectores || {{}};
      if (con.a && con.a !== "a") {{
        res = res.replace(/(\\s)a(\\s)/gi, (_, p1, p2) => p1 + con.a + p2);
      }}
      if (con.de && con.de !== "de") {{
        res = res.replace(/(\\s)de(?=\\s+\\d)/gi, (_, p1) => p1 + con.de);
      }}
      if (con.y && con.y !== "y") {{
        res = res.replace(/(\\s)y(\\s)/gi, (_, p1, p2) => p1 + con.y + p2);
      }}
      return res;
    }}

    function trPagos(pagos) {{
      const orig = String(pagos ?? "");
      if (!orig || !i18nActual || estado.lang === "es" || !i18nActual.pagos_vocab) return orig;
      const vocab = i18nActual.pagos_vocab;
      let res = orig.trim();

      const mapaCompleto = Object.assign({{}}, vocab.frases || {{}}, vocab.terminos || {{}});
      for (const [aliasKey, canonKey] of Object.entries(vocab.alias || {{}})) {{
        if (mapaCompleto[canonKey]) {{
          mapaCompleto[aliasKey] = mapaCompleto[canonKey];
        }}
      }}

      // Reemplazo en una sola pasada Unicode (evita re-traducir "Bank transfer" o "Transferência")
      res = reemplazarVocabUnaPasada(res, mapaCompleto);
      if (vocab.conector_y && vocab.conector_y !== "y") {{
        res = res.replace(/(\\s)y(\\s)/gi, (_, p1, p2) => p1 + vocab.conector_y + p2);
      }}
      // Normalizar espacios alrededor de comas
      res = res.replace(/\\s+,/g, ",").replace(/\\s{{2,}}/g, " ").trim();
      return res;
    }}

    function leerIdiomaGuardado() {{
      try {{
        const raw = localStorage.getItem(LANG_STORAGE_KEY);
        return IDIOMAS_VALIDOS.includes(raw) ? raw : "es";
      }} catch {{
        return "es";
      }}
    }}

    function guardarIdioma(lang) {{
      try {{
        localStorage.setItem(LANG_STORAGE_KEY, lang);
      }} catch {{}}
    }}

    const BLOQUES_CONFIG = [
      {{ id: "todos", uiKey: "bloque_todos", nombre: "Todos", color: "#4C67A7" }},
      {{ id: "sabores", uiKey: "bloque_sabores", nombre: "Sabores del Litoral", color: "#F49935" }},
      {{ id: "alojar", uiKey: "bloque_alojar", nombre: "Dónde Alojar", color: "#16B7CB" }},
      {{ id: "cultura", uiKey: "bloque_cultura", nombre: "Cultura, Patrimonio y Oficios", color: "#EC6B83" }},
      {{ id: "experiencias", uiKey: "bloque_experiencias", nombre: "Experiencias, Tours y Movilidad", color: "#ADCC54" }}
    ];

    const ICONOS = {{
      pin: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>',
      clock: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
      phone: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>',
      card: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect width="20" height="14" x="2" y="5" rx="2"/><line x1="2" x2="22" y1="10" y2="10"/></svg>',
      mail: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect width="20" height="16" x="2" y="4" rx="2"/><path d="m22 7-8.97 5.7a1.94 1.94 0 0 1-2.06 0L2 7"/></svg>',
      msg: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/></svg>',
      ig: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><rect width="20" height="20" x="2" y="2" rx="5" ry="5"/><path d="M16 11.37A4 4 0 1 1 12.63 8 4 4 0 0 1 16 11.37z"/><line x1="17.5" x2="17.51" y1="6.5" y2="6.5"/></svg>',
      web: '<svg class="ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10Z"/></svg>'
    }};

    const estado = {{
      lang: "es",
      bloque: "todos",
      q: "",
      sector: "",
      subtipo: "",
      flags: new Set()
    }};

    const esc = (str) => String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

    const urlSegura = (u) => {{
      const s = String(u ?? "").trim();
      return /^(https?:\\/\\/|tel:)/i.test(s) ? s : null;
    }};

    const norm = (str) => String(str ?? "")
      .normalize("NFD").replace(/[\\u0300-\\u036f]/g, "").toLowerCase();

    function renderTabsBloques() {{
      const tabsEl = document.getElementById("tabs-bloques");
      tabsEl.innerHTML = "";
      BLOQUES_CONFIG.forEach(b => {{
        const count = b.id === "todos"
          ? PRESTADORES.length
          : PRESTADORES.filter(p => p.bloque_id === b.id).length;
        if (b.id !== "todos" && count === 0) return;
        const btn = document.createElement("button");
        btn.type = "button";
        btn.setAttribute("role", "tab");
        const activo = estado.bloque === b.id;
        btn.setAttribute("aria-selected", String(activo));
        btn.className = "tab-btn" + (activo ? " active" : "");
        btn.dataset.bloque = b.id;
        const etiqueta = t(b.uiKey) || b.nombre;
        btn.innerHTML = `<span class="dot" style="background:${{b.color}}"></span>${{esc(etiqueta)}} <span class="cnt">${{count}}</span>`;
        btn.addEventListener("click", () => {{
          estado.bloque = b.id;
          estado.subtipo = "";
          poblarSubtipos();
          actualizarTabsActivos();
          renderizar();
        }});
        tabsEl.appendChild(btn);
      }});
    }}

    function poblarControles() {{
      document.getElementById("meta-total").textContent = t("meta_total", {{ n: PRESTADORES.length }});
      renderTabsBloques();

      const sectores = [...new Set(PRESTADORES.map(p => p.sector).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es"));
      const selSec = document.getElementById("filtro-sector");
      selSec.innerHTML = "";
      const optTodos = document.createElement("option");
      optTodos.value = "";
      optTodos.textContent = t("opt_todos_sectores");
      selSec.appendChild(optTodos);
      sectores.forEach(s => {{
        const opt = document.createElement("option");
        opt.value = s;
        opt.textContent = s;
        selSec.appendChild(opt);
      }});
      selSec.value = estado.sector;

      poblarSubtipos();
    }}

    function poblarSubtipos() {{
      const selSub = document.getElementById("filtro-subtipo");
      selSub.innerHTML = "";
      const optTodas = document.createElement("option");
      optTodas.value = "";
      optTodas.textContent = t("opt_todas_categorias");
      selSub.appendChild(optTodas);
      const base = estado.bloque === "todos"
        ? PRESTADORES
        : PRESTADORES.filter(p => p.bloque_id === estado.bloque);
      const subtipos = [...new Set(base.map(p => p.subtipo || p.rubro).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es"));
      subtipos.forEach(st => {{
        const opt = document.createElement("option");
        opt.value = st;
        opt.textContent = trMapa("subtipos", st) !== st ? trMapa("subtipos", st) : trMapa("rubros", st);
        selSub.appendChild(opt);
      }});
      selSub.value = estado.subtipo;
    }}

    function actualizarTabsActivos() {{
      document.querySelectorAll(".tab-btn").forEach(btn => {{
        const activo = btn.dataset.bloque === estado.bloque;
        btn.classList.toggle("active", activo);
        btn.setAttribute("aria-selected", String(activo));
      }});
    }}

    function filtrar() {{
      const qNorm = norm(estado.q.trim());
      return PRESTADORES.filter(p => {{
        if (estado.bloque !== "todos" && p.bloque_id !== estado.bloque) return false;
        if (estado.sector && p.sector !== estado.sector) return false;
        if (estado.subtipo && (p.subtipo || p.rubro) !== estado.subtipo) return false;
        for (const f of estado.flags) {{
          if (!p.flags || !p.flags[f]) return false;
        }}
        if (qNorm) {{
          const texto = norm([
            p.nombre, p.rubro, p.subtipo, trMapa("rubros", p.rubro), trMapa("subtipos", p.subtipo),
            p.sector, p.direccion, p.descripcion, trDescripcion(p.descripcion),
            p.horario, trHorario(p.horario),
            p.pagos, trPagos(p.pagos),
            (p.atributos || []).join(" "),
            (p.atributos || []).map(a => trMapa("atributos", a)).join(" ")
          ].join(" "));
          if (!texto.includes(qNorm)) return false;
        }}
        return true;
      }});
    }}

    function crearTarjeta(p) {{
      const ubicacion = [p.direccion, p.sector].filter(Boolean).join(" · ");
      const attrsHtml = (p.atributos || []).slice(0, 6)
        .map(a => `<span class="tag-attr">${{esc(trMapa("atributos", a))}}</span>`).join("");

      const botones = [];
      const waSafe = urlSegura(p.whatsapp);
      const telSafe = (p.telefonos && p.telefonos.length > 0) ? urlSegura("tel:" + p.telefonos[0]) : null;
      const mapsSafe = urlSegura(p.maps_url);
      const igSafe = urlSegura(p.instagram_url);
      const webSafe = urlSegura(p.web);

      if (waSafe) {{
        botones.push(`<a class="btn-acc btn-primario" href="${{esc(waSafe)}}" target="_blank" rel="noopener noreferrer">${{ICONOS.msg}}${{esc(t("btn_whatsapp"))}}</a>`);
      }} else if (telSafe) {{
        botones.push(`<a class="btn-acc btn-primario" href="${{esc(telSafe)}}">${{ICONOS.phone}}${{esc(t("btn_llamar"))}}</a>`);
      }}
      if (mapsSafe) {{
        botones.push(`<a class="btn-acc" href="${{esc(mapsSafe)}}" target="_blank" rel="noopener noreferrer">${{ICONOS.pin}}${{esc(t("btn_como_llegar"))}}</a>`);
      }}
      if (igSafe) {{
        botones.push(`<a class="btn-acc" href="${{esc(igSafe)}}" target="_blank" rel="noopener noreferrer">${{ICONOS.ig}}${{esc(p.instagram)}}</a>`);
      }}
      if (webSafe) {{
        botones.push(`<a class="btn-acc" href="${{esc(webSafe)}}" target="_blank" rel="noopener noreferrer">${{ICONOS.web}}${{esc(t("btn_sitio_web"))}}</a>`);
      }}

      return `
        <article class="card" style="border-top-color: ${{esc(p.bloque_color)}}">
          <div>
            <div class="card-top">
              <span class="etiqueta-bloque">
                <span class="dot" style="background:${{esc(p.bloque_color)}}"></span>
                ${{esc(trMapa("bloques", p.bloque_nombre))}}
              </span>
            </div>
            <h2>${{esc(p.nombre)}}</h2>
            <div class="subtipo">${{esc(trSubtipoORubro(p))}}</div>
            ${{p.descripcion ? `<p class="desc">${{esc(trDescripcion(p.descripcion))}}</p>` : ''}}

            <ul class="datos-lista">
              ${{ubicacion ? `<li><span class="ico">${{ICONOS.pin}}</span><span class="dato-txt">${{esc(ubicacion)}}</span></li>` : ''}}
              ${{p.horario ? `<li><span class="ico">${{ICONOS.clock}}</span><span class="dato-txt">${{esc(trHorario(p.horario))}}</span></li>` : ''}}
              ${{p.telefonos && p.telefonos.length ? `<li><span class="ico">${{ICONOS.phone}}</span><span class="dato-txt">${{esc(p.telefonos.join(" / "))}}</span></li>` : ''}}
              ${{p.pagos ? `<li><span class="ico">${{ICONOS.card}}</span><span class="dato-txt">${{esc(trPagos(p.pagos))}}</span></li>` : ''}}
              ${{p.correo ? `<li><span class="ico">${{ICONOS.mail}}</span><span class="dato-txt">${{esc(p.correo)}}</span></li>` : ''}}
            </ul>
            ${{attrsHtml ? `<div class="tags-atributos">${{attrsHtml}}</div>` : ''}}
          </div>
          ${{botones.length ? `<div class="acciones">${{botones.join("")}}</div>` : ''}}
        </article>
      `;
    }}

    function renderizar() {{
      const lista = filtrar();
      const grid = document.getElementById("grid-cards");
      const cont = document.getElementById("contador-resultados");
      cont.textContent = t("mostrando_res", {{ visibles: lista.length, total: PRESTADORES.length }});

      if (lista.length === 0) {{
        grid.innerHTML = `
          <div class="vacio" style="grid-column: 1 / -1">
            <h3>${{esc(t("vacio_h3"))}}</h3>
            <p style="margin-bottom: 16px;">${{esc(t("vacio_p"))}}</p>
            <button type="button" class="btn-limpiar" id="btn-limpiar-vacio">${{esc(t("btn_limpiar_filtros"))}}</button>
          </div>
        `;
        const btnVacio = document.getElementById("btn-limpiar-vacio");
        if (btnVacio) btnVacio.addEventListener("click", limpiarFiltros);
        return;
      }}
      grid.innerHTML = lista.map(crearTarjeta).join("");
    }}

    document.getElementById("buscador").addEventListener("input", (e) => {{
      estado.q = e.target.value;
      renderizar();
    }});
    document.getElementById("filtro-sector").addEventListener("change", (e) => {{
      estado.sector = e.target.value;
      renderizar();
    }});
    document.getElementById("filtro-subtipo").addEventListener("change", (e) => {{
      estado.subtipo = e.target.value;
      renderizar();
    }});
    function limpiarFiltros() {{
      estado.bloque = "todos";
      estado.q = "";
      estado.sector = "";
      estado.subtipo = "";
      estado.flags.clear();
      document.getElementById("buscador").value = "";
      document.getElementById("filtro-sector").value = "";
      document.querySelectorAll(".chip").forEach(c => {{
        c.classList.remove("active");
        c.setAttribute("aria-pressed", "false");
      }});
      poblarSubtipos();
      actualizarTabsActivos();
      renderizar();
    }}

    document.querySelectorAll(".chip").forEach(ch => {{
      ch.addEventListener("click", () => {{
        const flag = ch.dataset.flag;
        const activar = !estado.flags.has(flag);
        if (activar) {{
          estado.flags.add(flag);
          ch.classList.add("active");
        }} else {{
          estado.flags.delete(flag);
          ch.classList.remove("active");
        }}
        ch.setAttribute("aria-pressed", String(activar));
        renderizar();
      }});
    }});
    function aplicarTextosCatalogo() {{
      document.documentElement.lang = estado.lang;
      document.title = t("doc_title");
      const sel = document.getElementById("selector-idioma");
      if (sel) sel.setAttribute("aria-label", t("label_idioma"));
      const setTxt = (id, key, vars) => {{
        const el = document.getElementById(id);
        if (el) el.textContent = t(key, vars);
      }};
      setTxt("skip-link", "skip_link");
      setTxt("hero-kicker", "kicker");
      setTxt("link-nav-rutas", "nav_rutas");
      setTxt("hero-h1", "hero_h1");
      setTxt("hero-lema", "hero_lema");
      setTxt("txt-alianzas", "alianzas");
      setTxt("meta-total", "meta_total", {{ n: PRESTADORES.length }});
      setTxt("btn-limpiar", "btn_limpiar");
      setTxt("chips-label", "chips_label");
      setTxt("fecha-actualizacion", "actualizado_al", {{ fecha: FECHA_ACT }});
      setTxt("footer-titulo", "footer_titulo");
      setTxt("footer-sub", "footer_sub");
      setTxt("footer-lema", "footer_lema");
      setTxt("footer-cta-1", "footer_cta_1");
      setTxt("footer-cta-2", "footer_cta_2");
      setTxt("txt-btn-instalar", "btn_instalar_app");
      setTxt("aviso-offline", "aviso_sin_conexion");

      const busc = document.getElementById("buscador");
      if (busc) {{
        busc.placeholder = t("placeholder_buscar");
        busc.setAttribute("aria-label", t("aria_buscar"));
      }}
      const setAria = (id, key) => {{
        const el = document.getElementById(id);
        if (el) el.setAttribute("aria-label", t(key));
      }};
      setAria("panel-filtros", "aria_filtros");
      setAria("tabs-bloques", "aria_bloques");
      setAria("filtro-sector", "aria_sector");
      setAria("filtro-subtipo", "aria_categoria");

      const mapaChips = {{
        accesible: "chip_accesible",
        vegano: "chip_vegano",
        ingles: "chip_ingles",
        whatsapp: "chip_whatsapp"
      }};
      document.querySelectorAll(".chip").forEach(ch => {{
        const k = mapaChips[ch.dataset.flag];
        if (k) ch.textContent = t(k);
      }});

      const linkRutas = document.getElementById("link-nav-rutas");
      if (linkRutas) {{
        linkRutas.href = estado.lang !== "es"
          ? `rutas.html?lang=${{encodeURIComponent(estado.lang)}}`
          : "rutas.html";
      }}
    }}

    async function cargarIdiomasDisponibles() {{
      const sel = document.getElementById("selector-idioma");
      if (!sel || typeof fetch !== "function") return ["es"];
      try {{
        const resp = await fetch("i18n/idiomas.json", {{ cache: "no-cache" }});
        if (!resp.ok) return ["es"];
        const data = await resp.json();
        const disp = Array.isArray(data && data.disponibles) ? data.disponibles : ["es"];
        const setDisp = new Set(["es", ...disp]);
        [...sel.options].forEach(opt => {{
          opt.disabled = !setDisp.has(opt.value);
        }});
        return [...setDisp];
      }} catch {{
        return ["es"];
      }}
    }}

    async function cambiarIdioma(nuevoLang, guardar = true) {{
      const lang = IDIOMAS_VALIDOS.includes(nuevoLang) ? nuevoLang : "es";
      const sel = document.getElementById("selector-idioma");

      if (lang === "es") {{
        estado.lang = "es";
        i18nActual = null;
      }} else {{
        let paquete = i18nCache[lang];
        if (!paquete && typeof fetch === "function") {{
          try {{
            const resp = await fetch(`i18n/catalogo_${{lang}}.json`, {{ cache: "no-cache" }});
            if (resp.ok) {{
              paquete = await resp.json();
              i18nCache[lang] = paquete;
            }}
          }} catch {{}}
        }}
        if (paquete) {{
          estado.lang = lang;
          i18nActual = paquete;
        }} else {{
          estado.lang = "es";
          i18nActual = null;
        }}
      }}

      if (sel) {{
        const opt = [...sel.options].find(o => o.value === estado.lang);
        if (opt) opt.disabled = false;
        sel.value = estado.lang;
      }}
      if (guardar) {{
        guardarIdioma(estado.lang);
      }}
      aplicarTextosCatalogo();
      poblarControles();
      renderizar();
    }}

    document.getElementById("selector-idioma").addEventListener("change", (ev) => {{
      cambiarIdioma(ev.target.value, true);
    }});

    document.getElementById("btn-limpiar").addEventListener("click", limpiarFiltros);

    poblarControles();
    aplicarTextosCatalogo();
    const paramsUrl = new URLSearchParams(window.location.search);
    const secParam = paramsUrl.get("sector");
    if (secParam) {{
      const selSec = document.getElementById("filtro-sector");
      const matchOpt = [...selSec.options].find(o => norm(o.value) === norm(secParam));
      if (matchOpt) {{
        estado.sector = matchOpt.value;
        selSec.value = matchOpt.value;
      }}
    }}
    renderizar();

    const langParam = paramsUrl.get("lang");
    const langInicial = (langParam && IDIOMAS_VALIDOS.includes(langParam))
      ? langParam
      : leerIdiomaGuardado();
    cargarIdiomasDisponibles().then((disponibles) => {{
      if (langInicial !== "es" && disponibles.includes(langInicial)) {{
        cambiarIdioma(langInicial, Boolean(langParam));
      }} else if (langParam && langInicial !== "es") {{
        cambiarIdioma(langInicial, true);
      }}
    }});

    // ================= PWA: SERVICE WORKER, INSTALACION Y AVISO OFFLINE =================
    function actualizarEstadoConexion() {{
      const aviso = document.getElementById("aviso-offline");
      if (!aviso) return;
      aviso.textContent = t("aviso_sin_conexion");
      aviso.hidden = navigator.onLine !== false;
    }}
    window.addEventListener("online", actualizarEstadoConexion);
    window.addEventListener("offline", actualizarEstadoConexion);
    actualizarEstadoConexion();

    let eventoInstalacionPwa = null;
    const btnInstalarPwa = document.getElementById("btn-instalar-app");
    window.addEventListener("beforeinstallprompt", (ev) => {{
      ev.preventDefault();
      eventoInstalacionPwa = ev;
      const txtInst = document.getElementById("txt-btn-instalar");
      if (txtInst) txtInst.textContent = t("btn_instalar_app");
      if (btnInstalarPwa) btnInstalarPwa.hidden = false;
    }});
    if (btnInstalarPwa) {{
      btnInstalarPwa.addEventListener("click", async () => {{
        if (!eventoInstalacionPwa) return;
        eventoInstalacionPwa.prompt();
        try {{ await eventoInstalacionPwa.userChoice; }} catch {{}}
        eventoInstalacionPwa = null;
        btnInstalarPwa.hidden = true;
      }});
    }}
    window.addEventListener("appinstalled", () => {{
      eventoInstalacionPwa = null;
      if (btnInstalarPwa) btnInstalarPwa.hidden = true;
    }});

    const ES_CONTEXTO_PWA =
      window.location.protocol === "https:" ||
      window.location.hostname === "localhost" ||
      window.location.hostname === "127.0.0.1";
    if ("serviceWorker" in navigator && ES_CONTEXTO_PWA) {{
      window.addEventListener("load", () => {{
        navigator.serviceWorker.register("./sw.js").catch(() => {{}});
      }});
    }}
  </script>
</body>
</html>
"""

def verificar_html_publico(html_txt: str, items: list):
    assert "#87BC70" not in html_txt.upper(), "Error: color prohibido detectado en HTML."
    assert not re.findall(r"\b\d{1,2}\.\d{3}\.\d{3}-[0-9Kk]\b", html_txt), "Error crítico: posible RUT expuesto en HTML."
    assert "transition: all" not in html_txt.lower(), "Error unslop: transition: all no permitido."
    assert "linear-gradient" not in html_txt.lower(), "Error unslop: degradado no permitido."
    assert "badge-sernatur" not in html_txt.lower(), "Error: etiqueta visual SERNATUR no debe mostrarse en fichas."
    assert 'name="description"' in html_txt, "Error QA/DIU: falta meta description."
    assert "aria-pressed" in html_txt and "aria-selected" in html_txt, "Error QA/DIU: faltan estados ARIA en filtros/tabs."
    assert 'rel="noopener"' not in html_txt, "Error seguridad: enlaces externos deben usar rel=noopener noreferrer."
    # Confirmar cero emojis en la interfaz
    emojis = re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", html_txt)
    assert len(emojis) == 0, f"Error unslop: emojis encontrados en UI: {set(emojis)}"
    # Confirmar cero llaves privadas
    privadas = {"RUT", "Razon_Social", "Patente", "Nombre_Dueno", "Telefono_Encargado", "Correo_Encargado"}
    for it in items:
        assert not (set(it.keys()) & privadas), "Error crítico: clave privada en JSON público."
        if it["rubro"] == "Alojamientos":
            assert it["sernatur_vigente"], f"Error legal: Alojamiento sin SERNATUR en catálogo web ({it['nombre']})."

def main():
    items = cargar_datos_publicos()
    html_final = generar_html(items)
    verificar_html_publico(html_final, items)

    ARCHIVO_HTML_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    ARCHIVO_HTML_SALIDA.write_text(html_final, encoding="utf-8")

    conteo = {}
    for it in items:
        conteo[it["bloque_nombre"]] = conteo.get(it["bloque_nombre"], 0) + 1

    print(f"Listo -> {ARCHIVO_HTML_SALIDA} ({len(items)} prestadores públicos, modo={MODO_PUBLICACION})")
    for b, c in conteo.items():
        print(f"  - {b}: {c}")

if __name__ == "__main__":
    main()
