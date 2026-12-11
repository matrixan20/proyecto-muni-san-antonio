import os
import re
from pathlib import Path
from datetime import datetime
from urllib.parse import quote_plus
import pandas as pd

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfbase.pdfmetrics import stringWidth
from PIL import Image, ImageDraw, ImageFont

# ================= CONFIGURACIÓN DE RUTAS =================
BASE_DIR = Path(__file__).resolve().parent.parent
ARCHIVO_EXCEL = BASE_DIR / "datos" / "CATASTRO_PST_2026_OPTIMIZADO.xlsx"
HOJA_CATALOGO = "Vista_Catalogo_Digital"
ARCHIVO_PDF_SALIDA = BASE_DIR / "salidas" / "Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf"
CARPETA_IG_SALIDA = BASE_DIR / "salidas" / "instagram_carruseles"

# "AUTORIZADOS" (público: solo Autoriza_Difusion_Municipal == SI) o "DEMO_INTERNA"
MODO_PUBLICACION = "AUTORIZADOS"

# Lista blanca estricta de campos públicos (nunca salen RUT, Razón Social, Patente ni encargados)
COLUMNAS_PUBLICAS_PERMITIDAS = {
    "ID_PST", "Rubro_Principal", "Subtipo", "Nombre_Fantasia", "Sector", "Direccion",
    "Especialidad_Descripcion", "Horario_Atencion", "Medios_Pago", "Telefono_Publico",
    "Instagram", "Facebook", "Web_o_Enlace", "Correo_Publico",
    "Atributos_y_Accesibilidad", "Registro_SERNATUR", "Estado_Catalogo",
}

# Paleta Oficial Oficina de Turismo (RRSS + Institucional, sin verde descartado)
# Contraste WCAG >= 4.5:1: texto oscuro #111827 sobre naranja, cian, rosa, oliva y amarillo;
# texto blanco #FEFEFE sobre azul institucional #4C67A7.
PALETA = {
    "azul_inst": "#4C67A7",
    "amarillo_inst": "#FEEE00",
    "blanco": "#FEFEFE",
    "naranja": "#F49935",
    "cian": "#16B7CB",
    "rosa": "#EC6B83",
    "oliva": "#ADCC54",
    "fondo": "#F5F7FA",
    "superficie_suave": "#EEF2F7",
    "texto": "#111827",
    "texto_suave": "#4B5565",
    "borde": "#DCE3EE",
}

BLOQUES_META = [
    {
        "id": "sabores",
        "nombre": "Sabores del Litoral",
        "color": "#F49935",
        "color_texto_btn": "#111827",
        "alianza": "Enoturismo Chile · Gastronomía local",
        "subtitulo": "Restaurantes, cafeterías, food trucks y picadas de San Antonio.",
        "rubros": {"Gastronomía"},
    },
    {
        "id": "alojar",
        "nombre": "Dónde Alojar",
        "color": "#16B7CB",
        "color_texto_btn": "#111827",
        "alianza": "Alojamientos con registro SERNATUR vigente · 2026-2027",
        "subtitulo": "Establecimientos de alojamiento verificados y registrados en SERNATUR.",
        "rubros": {"Alojamientos"},
    },
    {
        "id": "cultura",
        "nombre": "Cultura, Patrimonio y Oficios",
        "color": "#EC6B83",
        "color_texto_btn": "#111827",
        "alianza": "Chile Cultura · Paseo Bellamar y territorio",
        "subtitulo": "Artesanía local, oficios tradicionales y espacios culturales.",
        "rubros": {"Artesanía", "Servicios Culturales"},
    },
    {
        "id": "experiencias",
        "nombre": "Experiencias, Tours y Movilidad",
        "color": "#ADCC54",
        "color_texto_btn": "#111827",
        "alianza": "Herencia costera y memoria del litoral",
        "subtitulo": "Guías, agencias, transporte turístico, deporte y aventura.",
        "rubros": set(),
    },
]

IG_INVALIDOS = {"@la", "@el", "@los", "@las", "@cafe", "@de", "@san"}

# ================= FUENTES (Montserrat prioritario) =================
def localizar_fuentes():
    """Busca Montserrat TTF en ./fuentes o carpetas del sistema; usa Lato/Noto/DejaVu como fallback."""
    carpetas = [
        BASE_DIR / "fuentes",
        Path("fuentes"),
        Path("C:/Windows/Fonts"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts",
        Path("/usr/share/fonts/truetype/montserrat"),
        Path("/usr/share/fonts/truetype/lato"),
        Path("/usr/share/fonts/truetype/noto"),
        Path("/usr/share/fonts/truetype/dejavu"),
    ]
    candidatos = {
        "black": ["Montserrat-Black.ttf", "Montserrat-ExtraBold.ttf", "Montserrat-Bold.ttf",
                  "Lato-Black.ttf", "NotoSans-Black.ttf", "DejaVuSans-Bold.ttf"],
        "bold": ["Montserrat-Bold.ttf", "Montserrat-SemiBold.ttf",
                 "Lato-Bold.ttf", "NotoSans-Bold.ttf", "DejaVuSans-Bold.ttf"],
        "regular": ["Montserrat-Regular.ttf", "Lato-Regular.ttf",
                    "NotoSans-Regular.ttf", "DejaVuSans.ttf"],
        "light": ["Montserrat-Light.ttf", "Lato-Light.ttf",
                  "NotoSans-Light.ttf", "DejaVuSans-ExtraLight.ttf", "DejaVuSans.ttf"],
    }
    rutas = {}
    for peso, nombres in candidatos.items():
        encontrado = None
        for nombre in nombres:
            for d in carpetas:
                p = d / nombre
                if p.is_file():
                    encontrado = str(p)
                    break
            if encontrado:
                break
        rutas[peso] = encontrado
    return rutas

def registrar_fuentes_pdf(rutas):
    nombres_pdf = {}
    fallback = {"black": "Helvetica-Bold", "bold": "Helvetica-Bold", "regular": "Helvetica", "light": "Helvetica"}
    for peso, ruta in rutas.items():
        if ruta:
            tag = f"CatFont_{peso}"
            try:
                pdfmetrics.registerFont(TTFont(tag, ruta))
                nombres_pdf[peso] = tag
                continue
            except Exception:
                pass
        nombres_pdf[peso] = fallback[peso]
    return nombres_pdf

# ================= CARGA Y LIMPIEZA DE DATOS PÚBLICOS =================
def valor_limpio(val):
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    s = str(val).strip()
    return None if (not s or s.upper() == "NULL") else s

def limpiar_atributos(raw):
    s = valor_limpio(raw)
    if not s:
        return []
    out, vistos = [], set()
    for p in s.split(" | "):
        p = re.sub(r"\s*\(LLA DE RUEDAS\)", "", p.strip(), flags=re.IGNORECASE).strip()
        if not p or re.search(r":\s*\.+$", p):
            continue
        if p.lower() not in vistos:
            vistos.add(p.lower())
            out.append(p)
    return out

def extraer_telefonos_wa(tel_raw):
    s = valor_limpio(tel_raw)
    if not s:
        return [], None
    tels = [t.strip() for t in s.split(" / ") if t.strip()]
    wa = None
    for t in tels:
        dig = re.sub(r"\D", "", t)
        if len(dig) == 11 and dig.startswith("569"):
            wa = f"https://wa.me/{dig}"
            break
    return tels, wa

def limpiar_ig(ig_raw):
    s = valor_limpio(ig_raw)
    if not s:
        return None, None
    if "instagram.com" in s.lower():
        url = s if s.startswith("http") else f"https://{s}"
        handle = "@" + url.rstrip("/").split("/")[-1].split("?")[0]
        return handle, url
    if " " in s:
        return None, None
    handle = s if s.startswith("@") else f"@{s}"
    if len(handle) <= 4 or handle.lower() in IG_INVALIDOS:
        return None, None
    return handle, f"https://www.instagram.com/{handle.lstrip('@')}/"

def limpiar_web(web_raw):
    s = valor_limpio(web_raw)
    if not s:
        return None
    if s.startswith(("http://", "https://")):
        return s
    return f"https://{s}" if ("." in s and " " not in s) else None

def construir_maps(nombre, direccion, sector):
    partes = [p for p in (nombre, direccion, sector, "San Antonio, Valparaíso, Chile") if p]
    return "https://www.google.com/maps/search/?api=1&query=" + quote_plus(", ".join(partes)) if partes else None

def obtener_bloque(rubro):
    for b in BLOQUES_META[:3]:
        if rubro in b["rubros"]:
            return b
    return BLOQUES_META[3]

def cargar_prestadores():
    if not ARCHIVO_EXCEL.exists():
        raise FileNotFoundError(
            f"No se encontró {ARCHIVO_EXCEL}. Ejecuta primero scripts/optimizar_catastro_pst.py."
        )
    df = pd.read_excel(ARCHIVO_EXCEL, sheet_name=HOJA_CATALOGO, keep_default_na=False)
    df = df[[c for c in df.columns if c in COLUMNAS_PUBLICAS_PERMITIDAS]].copy()
    estados = {"LISTO_CATALOGO", "AUTORIZADO_FALTAN_DATOS"} if MODO_PUBLICACION == "AUTORIZADOS" else {
        "LISTO_CATALOGO", "AUTORIZADO_FALTAN_DATOS", "FALTA_CONFIRMAR_DIFUSION"
    }
    df = df[df["Estado_Catalogo"].isin(estados)].copy()

    items = []
    for _, r in df.iterrows():
        rubro = valor_limpio(r.get("Rubro_Principal")) or "Otros Servicios"
        sernatur_ok = (valor_limpio(r.get("Registro_SERNATUR")) == "SI")
        # Regla legal (Ley 20.423): nunca publicar alojamientos sin registro SERNATUR vigente
        if rubro == "Alojamientos" and not sernatur_ok:
            continue
        nombre = valor_limpio(r.get("Nombre_Fantasia"))
        if not nombre:
            continue
        bloque = obtener_bloque(rubro)
        sector = valor_limpio(r.get("Sector")) or "San Antonio"
        direccion = valor_limpio(r.get("Direccion"))
        tels, wa = extraer_telefonos_wa(r.get("Telefono_Publico"))
        ig_h, ig_u = limpiar_ig(r.get("Instagram"))
        web = limpiar_web(r.get("Web_o_Enlace"))
        horario = valor_limpio(r.get("Horario_Atencion"))
        if horario:
            horario = re.sub(r"\s*\n\s*", " · ", horario)
        items.append({
            "id": valor_limpio(r.get("ID_PST")),
            "bloque": bloque,
            "rubro": rubro,
            "subtipo": valor_limpio(r.get("Subtipo")) or rubro,
            "nombre": nombre,
            "sector": sector,
            "direccion": direccion,
            "descripcion": valor_limpio(r.get("Especialidad_Descripcion")),
            "horario": horario,
            "pagos": valor_limpio(r.get("Medios_Pago")),
            "telefonos": tels,
            "whatsapp": wa,
            "instagram": ig_h,
            "instagram_url": ig_u,
            "web": web,
            "correo": valor_limpio(r.get("Correo_Publico")),
            "maps_url": construir_maps(nombre, direccion, sector),
            "atributos": limpiar_atributos(r.get("Atributos_y_Accesibilidad")),
            "sernatur": sernatur_ok,
        })
    orden = {b["id"]: i for i, b in enumerate(BLOQUES_META)}
    items.sort(key=lambda x: (orden[x["bloque"]["id"]], x["sector"].lower(), x["nombre"].lower()))
    return items

# ================= UTILIDADES DE TEXTO WRAP (PDF) =================
def wrap_text_pdf(texto, font_name, font_size, max_width, max_lines=2):
    if not texto:
        return []
    palabras = texto.split()
    lineas, actual = [], ""
    for pal in palabras:
        prueba = f"{actual} {pal}".strip()
        if stringWidth(prueba, font_name, font_size) <= max_width:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
                actual = pal
            else:
                corte = pal
                while len(corte) > 4 and stringWidth(corte + "...", font_name, font_size) > max_width:
                    corte = corte[:-1]
                lineas.append(corte + "...")
                actual = ""
            if len(lineas) == max_lines:
                break
    if actual and len(lineas) < max_lines:
        lineas.append(actual)
    elif actual and len(lineas) == max_lines:
        ult = lineas[-1]
        while len(ult) > 4 and stringWidth(ult + "...", font_name, font_size) > max_width:
            ult = ult[:-1]
        lineas[-1] = ult.rstrip(" ,.-") + "..."
    return lineas

def hex_color(h):
    return colors.HexColor(h)

# ================= GENERADOR DE PDF INTERACTIVO (A4, UNSLOP + IDENTIDAD MUNICIPAL) =================
def generar_pdf_interactivo(items, fuentes_pdf):
    ARCHIVO_PDF_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    W, H = A4
    M = 14 * mm
    c = canvas.Canvas(str(ARCHIVO_PDF_SALIDA), pagesize=A4)
    c.setTitle("Catálogo de Servicios Turísticos · San Antonio 2026-2027")
    c.setAuthor("Oficina de Turismo · Ilustre Municipalidad de San Antonio")
    c.setSubject("Herencia costera y memoria del litoral - Catálogo interactivo 2026-2027")

    F_BLK = fuentes_pdf["black"]
    F_BLD = fuentes_pdf["bold"]
    F_REG = fuentes_pdf["regular"]
    F_LGT = fuentes_pdf["light"]

    bloques_activos = []
    for b in BLOQUES_META:
        sub = [x for x in items if x["bloque"]["id"] == b["id"]]
        if sub:
            bloques_activos.append((b, sub))

    pag_inicio_bloque = {}
    pag_cursor = 3
    for b, sub in bloques_activos:
        pag_inicio_bloque[b["id"]] = pag_cursor
        pag_cursor += (len(sub) + 5) // 6
    total_paginas = pag_cursor
    fecha_hoy = datetime.now().strftime("%d/%m/%Y")

    def dibujar_banda_colores(y, alto=3.2 * mm, x_ini=0, ancho_total=W):
        ancho_seg = ancho_total / 4.0
        for idx, col_hex in enumerate([PALETA["naranja"], PALETA["cian"], PALETA["rosa"], PALETA["oliva"]]):
            c.setFillColor(hex_color(col_hex))
            c.rect(x_ini + idx * ancho_seg, y, ancho_seg + 0.5, alto, stroke=0, fill=1)

    def dibujar_header_footer(titulo_seccion, color_seccion, num_pag, destino_btn="indice", texto_btn="Volver al índice"):
        c.setFillColor(hex_color(PALETA["azul_inst"]))
        c.rect(0, H - 18 * mm, W, 18 * mm, stroke=0, fill=1)
        c.setFillColor(hex_color(color_seccion))
        c.rect(0, H - 19.6 * mm, W, 1.6 * mm, stroke=0, fill=1)

        c.setFillColor(hex_color(PALETA["blanco"]))
        c.setFont(F_BLK, 12.5)
        c.drawString(M, H - 11.8 * mm, titulo_seccion)

        btn_w, btn_h = 34 * mm, 7.5 * mm
        btn_x, btn_y = W - M - btn_w, H - 13 * mm
        c.setFillColor(hex_color(PALETA["blanco"]))
        c.roundRect(btn_x, btn_y, btn_w, btn_h, 4, stroke=0, fill=1)
        c.setFillColor(hex_color(PALETA["azul_inst"]))
        c.setFont(F_BLD, 8)
        c.drawCentredString(btn_x + btn_w / 2, btn_y + 2.3 * mm, texto_btn)
        c.linkRect("", destino_btn, (btn_x, btn_y, btn_x + btn_w, btn_y + btn_h), relative=0, Border="[0 0 0]")

        c.setStrokeColor(hex_color(PALETA["borde"]))
        c.setLineWidth(0.6)
        c.line(M, 11.5 * mm, W - M, 11.5 * mm)
        c.setFillColor(hex_color(PALETA["texto_suave"]))
        c.setFont(F_LGT, 7.5)
        c.drawString(M, 7.2 * mm, "Oficina de Turismo · Ilustre Municipalidad de San Antonio · Herencia costera y memoria del litoral (2026-2027)")
        c.setFont(F_BLD, 8)
        c.drawRightString(W - M, 7.2 * mm, f"{num_pag} / {total_paginas}")

    # ---------------- PÁGINA 1: PORTADA EDITORIAL (SIN BLOBS NI CÍRCULOS DE IA) ----------------
    c.bookmarkPage("portada")
    c.addOutlineEntry("Portada", "portada", level=0)

    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    dibujar_banda_colores(H - 5 * mm, alto=5 * mm)
    dibujar_banda_colores(0, alto=5 * mm)

    card_m = 18 * mm
    c.setFillColor(hex_color(PALETA["blanco"]))
    c.roundRect(card_m, 34 * mm, W - 2 * card_m, H - 68 * mm, 10, stroke=0, fill=1)
    dibujar_banda_colores(H - 34 * mm - 4.5 * mm, alto=4.5 * mm, x_ini=card_m, ancho_total=W - 2 * card_m)

    # Kicker institucional limpio
    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLD, 9.2)
    c.drawString(card_m + 14 * mm, H - 56 * mm, "Oficina de Turismo · Ilustre Municipalidad de San Antonio")

    # Línea de acento corta
    c.setFillColor(hex_color(PALETA["naranja"]))
    c.rect(card_m + 14 * mm, H - 61 * mm, 24 * mm, 1.4 * mm, stroke=0, fill=1)

    # Título principal (Montserrat Black)
    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLK, 36)
    c.drawString(card_m + 14 * mm, H - 82 * mm, "Catálogo de")
    c.drawString(card_m + 14 * mm, H - 97 * mm, "Servicios")
    c.drawString(card_m + 14 * mm, H - 112 * mm, "Turísticos")

    # Etiqueta temporada (contraste > 12:1)
    c.setFillColor(hex_color(PALETA["amarillo_inst"]))
    c.roundRect(card_m + 14 * mm, H - 129 * mm, 42 * mm, 10.5 * mm, 4, stroke=0, fill=1)
    c.setFillColor(hex_color(PALETA["texto"]))
    c.setFont(F_BLK, 13)
    c.drawCentredString(card_m + 35 * mm, H - 125.6 * mm, "2026 - 2027")

    # Concepto central (Montserrat Light)
    c.setFillColor(hex_color(PALETA["texto"]))
    c.setFont(F_LGT, 17.5)
    c.drawString(card_m + 14 * mm, H - 148 * mm, "Herencia costera y memoria del litoral")

    c.setFillColor(hex_color(PALETA["texto_suave"]))
    c.setFont(F_REG, 10.5)
    bajada = wrap_text_pdf(
        "Guía interactiva para vecinos y visitantes de San Antonio. Explora gastronomía local, alojamientos registrados en SERNATUR y oficios del territorio con enlaces directos a WhatsApp, Google Maps e Instagram.",
        F_REG, 10.5, W - 2 * card_m - 28 * mm, max_lines=4
    )
    y_b = H - 161 * mm
    for ln in bajada:
        c.drawString(card_m + 14 * mm, y_b, ln)
        y_b -= 5.4 * mm

    # Ficha territorial sobria
    c.setFillColor(hex_color(PALETA["fondo"]))
    c.setStrokeColor(hex_color(PALETA["borde"]))
    c.setLineWidth(0.75)
    c.roundRect(card_m + 14 * mm, 76 * mm, W - 2 * card_m - 28 * mm, 36 * mm, 6, stroke=1, fill=1)

    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLD, 9.2)
    c.drawString(card_m + 20 * mm, 104 * mm, "Territorio, hitos y alianzas")
    c.setFillColor(hex_color(PALETA["texto"]))
    c.setFont(F_LGT, 9.3)
    c.drawString(card_m + 20 * mm, 96.5 * mm, "Hitos prioritarios: Paseo Bellamar · Ex Estación · Punta Panul")
    c.drawString(card_m + 20 * mm, 89.5 * mm, "Alianzas: Enoturismo Chile · Chile Cultura")
    c.setFont(F_BLD, 9.0)
    c.setFillColor(hex_color(PALETA["texto"]))
    c.drawString(card_m + 20 * mm, 81.5 * mm, f"{len(items)} prestadores verificados · Actualizado al {fecha_hoy}")

    # Acción primaria única
    bx, by, bw, bh = card_m + 14 * mm, 50 * mm, 64 * mm, 12.5 * mm
    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.roundRect(bx, by, bw, bh, 5, stroke=0, fill=1)
    c.setFillColor(hex_color(PALETA["blanco"]))
    c.setFont(F_BLK, 10.5)
    c.drawCentredString(bx + bw / 2, by + 4.3 * mm, "Explorar el catálogo  >")
    c.linkRect("", "indice", (bx, by, bx + bw, by + bh), relative=0, Border="[0 0 0]")

    c.showPage()

    # ---------------- PÁGINA 2: ÍNDICE INTERACTIVO ----------------
    c.bookmarkPage("indice")
    c.addOutlineEntry("Índice Interactivo", "indice", level=0)
    c.setFillColor(hex_color(PALETA["fondo"]))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    dibujar_header_footer("Índice interactivo", PALETA["amarillo_inst"], 2, destino_btn="portada", texto_btn="Ver portada")

    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLK, 22)
    c.drawString(M, H - 36 * mm, "¿Qué quieres descubrir hoy?")
    c.setFillColor(hex_color(PALETA["texto_suave"]))
    c.setFont(F_LGT, 11)
    c.drawString(M, H - 43.5 * mm, "Selecciona un bloque temático para ir directo a sus servicios verificados.")

    y_idx = H - 56 * mm
    for b, sub in bloques_activos:
        bh_box = 31 * mm
        c.setFillColor(hex_color(PALETA["blanco"]))
        c.setStrokeColor(hex_color(PALETA["borde"]))
        c.setLineWidth(0.8)
        c.roundRect(M, y_idx - bh_box, W - 2 * M, bh_box, 8, stroke=1, fill=1)

        c.setFillColor(hex_color(b["color"]))
        c.rect(M + 0.5, y_idx - bh_box + 0.5, 4.5 * mm, bh_box - 1, stroke=0, fill=1)

        c.setFillColor(hex_color(PALETA["texto"]))
        c.setFont(F_BLK, 15)
        c.drawString(M + 11 * mm, y_idx - 10.5 * mm, b["nombre"])

        c.setFillColor(hex_color(PALETA["texto_suave"]))
        c.setFont(F_LGT, 9.5)
        c.drawString(M + 11 * mm, y_idx - 17.5 * mm, b["subtitulo"])

        c.setFillColor(hex_color(PALETA["azul_inst"]))
        c.setFont(F_BLD, 8.5)
        c.drawString(M + 11 * mm, y_idx - 24.5 * mm, f"{b['alianza']}  ·  {len(sub)} prestadores")

        px = W - M - 29 * mm
        py = y_idx - bh_box + 9 * mm
        c.setFillColor(hex_color(b["color"]))
        c.roundRect(px, py, 23 * mm, 13 * mm, 5, stroke=0, fill=1)
        c.setFillColor(hex_color(b["color_texto_btn"]))
        c.setFont(F_BLK, 9.2)
        c.drawCentredString(px + 11.5 * mm, py + 4.5 * mm, f"Pág. {pag_inicio_bloque[b['id']]} >")

        c.linkRect("", f"bloque_{b['id']}", (M, y_idx - bh_box, W - M, y_idx), relative=0, Border="[0 0 0]")
        y_idx -= (bh_box + 7 * mm)

    # Caja guía de botones sobria (1 primario institucional + 3 secundarios con borde)
    y_guia_top = 78 * mm
    y_guia_bot = 22 * mm
    c.setFillColor(hex_color(PALETA["blanco"]))
    c.setStrokeColor(hex_color(PALETA["borde"]))
    c.roundRect(M, y_guia_bot, W - 2 * M, y_guia_top - y_guia_bot, 8, stroke=1, fill=1)

    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLK, 10.5)
    c.drawString(M + 8 * mm, y_guia_top - 10 * mm, "Cómo usar los enlaces interactivos de cada ficha")

    leyenda = [
        (True, "WhatsApp", "Abre un chat directo con el prestador para consultar disponibilidad o reservas."),
        (False, "Cómo llegar", "Abre la ubicación del establecimiento directamente en Google Maps."),
        (False, "Instagram", "Te lleva al perfil oficial del local para revisar cartas, fotos y novedades."),
        (False, "Sitio web", "Abre la página web oficial o carta digital del servicio turístico."),
    ]
    y_l = y_guia_top - 20.5 * mm
    for es_prim, etiq, desc_l in leyenda:
        if es_prim:
            c.setFillColor(hex_color(PALETA["azul_inst"]))
            c.roundRect(M + 8 * mm, y_l - 1.5 * mm, 24 * mm, 6.2 * mm, 3, stroke=0, fill=1)
            c.setFillColor(hex_color(PALETA["blanco"]))
        else:
            c.setFillColor(hex_color(PALETA["superficie_suave"]))
            c.setStrokeColor(hex_color(PALETA["borde"]))
            c.roundRect(M + 8 * mm, y_l - 1.5 * mm, 24 * mm, 6.2 * mm, 3, stroke=1, fill=1)
            c.setFillColor(hex_color(PALETA["texto"]))
        c.setFont(F_BLD, 7.6)
        c.drawCentredString(M + 20 * mm, y_l + 0.5 * mm, etiq)

        c.setFillColor(hex_color(PALETA["texto"]))
        c.setFont(F_LGT, 8.8)
        c.drawString(M + 36 * mm, y_l + 0.5 * mm, desc_l)
        y_l -= 8.8 * mm

    c.showPage()

    # ---------------- PÁGINAS DE FICHAS POR BLOQUE ----------------
    def dibujar_ficha(p, x, y_top, cw, ch):
        c.setFillColor(hex_color(PALETA["blanco"]))
        c.setStrokeColor(hex_color(PALETA["borde"]))
        c.setLineWidth(0.75)
        c.roundRect(x, y_top - ch, cw, ch, 6, stroke=1, fill=1)

        c.setFillColor(hex_color(p["bloque"]["color"]))
        c.rect(x + 0.6, y_top - 2.8 * mm, cw - 1.2, 2.8 * mm, stroke=0, fill=1)

        pad_x = 4.5 * mm
        inner_w = cw - 2 * pad_x
        cur_y = y_top - 8.2 * mm

        # Subtipo y sector (sentence case limpio)
        c.setFillColor(hex_color(PALETA["texto_suave"]))
        c.setFont(F_BLD, 7.4)
        c.drawString(x + pad_x, cur_y, f"{p['subtipo']} · {p['sector']}")

        if p["sernatur"]:
            sw = 24 * mm
            c.setFillColor(hex_color(PALETA["superficie_suave"]))
            c.setStrokeColor(hex_color(PALETA["azul_inst"]))
            c.setLineWidth(0.5)
            c.roundRect(x + cw - pad_x - sw, cur_y - 1.2 * mm, sw, 4.8 * mm, 2.5, stroke=1, fill=1)
            c.setFillColor(hex_color(PALETA["azul_inst"]))
            c.setFont(F_BLD, 6.4)
            c.drawCentredString(x + cw - pad_x - sw / 2, cur_y + 0.3 * mm, "SERNATUR")

        cur_y -= 5.4 * mm

        # Nombre del prestador (Montserrat Black)
        c.setFillColor(hex_color(PALETA["texto"]))
        c.setFont(F_BLK, 11.2)
        for ln in wrap_text_pdf(p["nombre"], F_BLK, 11.2, inner_w, max_lines=2):
            c.drawString(x + pad_x, cur_y, ln)
            cur_y -= 4.4 * mm

        # Descripción breve (Montserrat Light)
        if p["descripcion"]:
            c.setFillColor(hex_color(PALETA["texto_suave"]))
            c.setFont(F_LGT, 7.9)
            for ln in wrap_text_pdf(p["descripcion"], F_LGT, 7.9, inner_w, max_lines=2):
                c.drawString(x + pad_x, cur_y, ln)
                cur_y -= 3.5 * mm
            cur_y -= 1.2 * mm

        def linea_dato(etiqueta, valor, max_l=2):
            nonlocal cur_y
            if not valor or cur_y < (y_top - ch + 18 * mm):
                return
            txt = f"{etiqueta}: {valor}"
            c.setFillColor(hex_color(PALETA["texto"]))
            c.setFont(F_REG, 7.5)
            for ln in wrap_text_pdf(txt, F_REG, 7.5, inner_w, max_lines=max_l):
                if cur_y < (y_top - ch + 16.5 * mm):
                    break
                c.drawString(x + pad_x, cur_y, ln)
                cur_y -= 3.4 * mm

        ubic = " · ".join([v for v in (p["direccion"], p["sector"]) if v])
        linea_dato("Ubicación", ubic, max_l=2)
        linea_dato("Horario", p["horario"], max_l=2)
        if p["telefonos"]:
            linea_dato("Teléfono", " / ".join(p["telefonos"]), max_l=1)
        linea_dato("Pagos", p["pagos"], max_l=1)

        if p["atributos"] and cur_y >= (y_top - ch + 15.5 * mm):
            tags_txt = " · ".join(p["atributos"][:4])
            c.setFillColor(hex_color(PALETA["azul_inst"]))
            c.setFont(F_BLD, 6.8)
            for ln in wrap_text_pdf(tags_txt, F_BLD, 6.8, inner_w, max_lines=1):
                c.drawString(x + pad_x, cur_y - 0.5 * mm, ln)

        # Barra de acciones: 1 acción primaria en azul institucional + secundarias sobrias
        y_btn = y_top - ch + 3.8 * mm
        h_btn = 6.2 * mm
        c.setStrokeColor(hex_color(PALETA["borde"]))
        c.setLineWidth(0.5)
        c.line(x + pad_x, y_btn + h_btn + 1.8 * mm, x + cw - pad_x, y_btn + h_btn + 1.8 * mm)

        acciones = []
        if p["whatsapp"]:
            acciones.append(("WhatsApp", p["whatsapp"], True))
        elif p["telefonos"]:
            acciones.append(("Llamar", f"tel:{p['telefonos'][0]}", True))
        if p["maps_url"]:
            acciones.append(("Maps", p["maps_url"], False))
        if p["instagram_url"]:
            acciones.append(("Instagram", p["instagram_url"], False))
        if p["web"]:
            acciones.append(("Web", p["web"], False))

        bx = x + pad_x
        gap_b = 2.0 * mm
        for label, url, es_prim in acciones:
            bw = max(stringWidth(label, F_BLD, 7.2) + 5.5 * mm, 15.5 * mm)
            if bx + bw > x + cw - pad_x + 0.5:
                break
            if es_prim:
                c.setFillColor(hex_color(PALETA["azul_inst"]))
                c.roundRect(bx, y_btn, bw, h_btn, 3, stroke=0, fill=1)
                c.setFillColor(hex_color(PALETA["blanco"]))
            else:
                c.setFillColor(hex_color(PALETA["superficie_suave"]))
                c.setStrokeColor(hex_color(PALETA["borde"]))
                c.setLineWidth(0.6)
                c.roundRect(bx, y_btn, bw, h_btn, 3, stroke=1, fill=1)
                c.setFillColor(hex_color(PALETA["texto"]))
            c.setFont(F_BLD, 7.2)
            c.drawCentredString(bx + bw / 2, y_btn + 1.9 * mm, label)
            c.linkURL(url, (bx, y_btn, bx + bw, y_btn + h_btn), relative=0, Border="[0 0 0]")
            bx += bw + gap_b

    num_pag = 3
    gap_x = 5.5 * mm
    gap_y = 5.0 * mm
    col_w = (W - 2 * M - gap_x) / 2.0

    for b, sub in bloques_activos:
        for i in range(0, len(sub), 6):
            lote = sub[i:i + 6]
            c.setFillColor(hex_color(PALETA["fondo"]))
            c.rect(0, 0, W, H, stroke=0, fill=1)

            if i == 0:
                c.bookmarkPage(f"bloque_{b['id']}")
                c.addOutlineEntry(f"{b['nombre']} ({len(sub)})", f"bloque_{b['id']}", level=0)

            dibujar_header_footer(b["nombre"], b["color"], num_pag)

            y_inicio_grid = H - 24 * mm
            if i == 0:
                c.setFillColor(hex_color(PALETA["blanco"]))
                c.setStrokeColor(hex_color(PALETA["borde"]))
                c.setLineWidth(0.8)
                c.roundRect(M, H - 36.5 * mm, W - 2 * M, 12.5 * mm, 5, stroke=1, fill=1)
                c.setFillColor(hex_color(b["color"]))
                c.rect(M + 0.5, H - 36.5 * mm + 0.5, 3 * mm, 12.5 * mm - 1, stroke=0, fill=1)
                c.setFillColor(hex_color(PALETA["texto"]))
                c.setFont(F_BLD, 8.8)
                c.drawString(M + 6.5 * mm, H - 29.2 * mm, f"{b['alianza']} · {len(sub)} servicios verificados")
                c.setFillColor(hex_color(PALETA["texto_suave"]))
                c.setFont(F_LGT, 8.2)
                c.drawString(M + 6.5 * mm, H - 34 * mm, b["subtitulo"])
                y_inicio_grid = H - 40.5 * mm

            area_h = y_inicio_grid - 16 * mm
            card_h = (area_h - 2 * gap_y) / 3.0

            for j, p in enumerate(lote):
                fila = j // 2
                col = j % 2
                cx = M + col * (col_w + gap_x)
                cy_top = y_inicio_grid - fila * (card_h + gap_y)
                dibujar_ficha(p, cx, cy_top, col_w, card_h)

            c.showPage()
            num_pag += 1

    # ---------------- CONTRAPORTADA ----------------
    c.bookmarkPage("cierre")
    c.addOutlineEntry("Información Institucional", "cierre", level=0)
    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.rect(0, 0, W, H, stroke=0, fill=1)
    dibujar_banda_colores(H - 5 * mm, alto=5 * mm)
    dibujar_banda_colores(0, alto=5 * mm)

    c.setFillColor(hex_color(PALETA["blanco"]))
    c.roundRect(22 * mm, 44 * mm, W - 44 * mm, H - 88 * mm, 10, stroke=0, fill=1)

    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLD, 9.5)
    c.drawCentredString(W / 2, H - 70 * mm, "Oficina de Turismo · Departamento de Desarrollo Económico")

    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLK, 25)
    c.drawCentredString(W / 2, H - 86 * mm, "Redescubre San Antonio")

    c.setFillColor(hex_color(PALETA["texto"]))
    c.setFont(F_LGT, 13.5)
    c.drawCentredString(W / 2, H - 98 * mm, "Herencia costera y memoria del litoral · 2026-2027")

    c.setStrokeColor(hex_color(PALETA["naranja"]))
    c.setLineWidth(2)
    c.line(W / 2 - 24 * mm, H - 107 * mm, W / 2 + 24 * mm, H - 107 * mm)

    c.setFillColor(hex_color(PALETA["texto_suave"]))
    c.setFont(F_REG, 10.5)
    cierre_lns = [
        "¿Tienes un restaurante, alojamiento registrado en SERNATUR,",
        "oficio artesanal o servicio turístico en San Antonio?",
        "",
        "Acércate a la Oficina de Turismo Municipal (Ilustre Municipalidad",
        "de San Antonio) para incorporarte o actualizar tus datos en el",
        "Catálogo Digital de Servicios Turísticos 2026-2027.",
    ]
    yc = H - 122 * mm
    for ln in cierre_lns:
        c.drawCentredString(W / 2, yc, ln)
        yc -= 6.2 * mm

    qr_box = 44 * mm
    qr_y = 84 * mm
    c.setFillColor(hex_color(PALETA["fondo"]))
    c.setStrokeColor(hex_color(PALETA["azul_inst"]))
    c.setLineWidth(1.0)
    c.setDash(3, 3)
    c.roundRect(W / 2 - qr_box / 2, qr_y, qr_box, qr_box, 6, stroke=1, fill=1)
    c.setDash()
    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.setFont(F_BLD, 8.5)
    c.drawCentredString(W / 2, qr_y + 24 * mm, "Espacio para código QR")
    c.setFillColor(hex_color(PALETA["texto_suave"]))
    c.setFont(F_LGT, 7.8)
    c.drawCentredString(W / 2, qr_y + 18 * mm, "Catálogo Web Interactivo")

    bx, by, bw, bh = W / 2 - 28 * mm, 58 * mm, 56 * mm, 11.5 * mm
    c.setFillColor(hex_color(PALETA["azul_inst"]))
    c.roundRect(bx, by, bw, bh, 5, stroke=0, fill=1)
    c.setFillColor(hex_color(PALETA["blanco"]))
    c.setFont(F_BLK, 9.5)
    c.drawCentredString(W / 2, by + 3.9 * mm, "Volver al índice")
    c.linkRect("", "indice", (bx, by, bx + bw, by + bh), relative=0, Border="[0 0 0]")

    c.save()
    return total_paginas

# ================= CARRUSELES INSTAGRAM (4:5 = 1080x1350 px, UNSLOP) =================
def cargar_fuente_pil(ruta, size):
    if ruta:
        try:
            return ImageFont.truetype(ruta, size)
        except Exception:
            pass
    return ImageFont.load_default()

def wrap_pil(draw, text, font, max_w, max_lines=2):
    if not text:
        return []
    palabras = text.split()
    lineas, actual = [], ""
    for pal in palabras:
        prueba = f"{actual} {pal}".strip()
        if draw.textlength(prueba, font=font) <= max_w:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
                actual = pal
            else:
                lineas.append(pal[:28] + "...")
                actual = ""
            if len(lineas) == max_lines:
                break
    if actual and len(lineas) < max_lines:
        lineas.append(actual)
    elif actual and len(lineas) == max_lines:
        ult = lineas[-1]
        while len(ult) > 4 and draw.textlength(ult + "...", font=font) > max_w:
            ult = ult[:-1]
        lineas[-1] = ult.rstrip(" ,.-") + "..."
    return lineas

def dividir_en_lotes_equilibrados(lista, max_por_slide=4):
    n = len(lista)
    if n == 0:
        return []
    n_slides = (n + max_por_slide - 1) // max_por_slide
    base = n // n_slides
    extra = n % n_slides
    lotes, idx = [], 0
    for i in range(n_slides):
        tam = base + (1 if i < extra else 0)
        lotes.append(lista[idx:idx + tam])
        idx += tam
    return lotes

def generar_carruseles_instagram(items, rutas_fuentes):
    CARPETA_IG_SALIDA.mkdir(parents=True, exist_ok=True)
    W, H = 1080, 1350  # Formato Feed Instagram 4:5

    f_blk_76 = cargar_fuente_pil(rutas_fuentes["black"], 76)
    f_blk_52 = cargar_fuente_pil(rutas_fuentes["black"], 52)
    f_blk_38 = cargar_fuente_pil(rutas_fuentes["black"], 38)
    f_blk_32 = cargar_fuente_pil(rutas_fuentes["black"], 32)
    f_bld_26 = cargar_fuente_pil(rutas_fuentes["bold"], 26)
    f_bld_22 = cargar_fuente_pil(rutas_fuentes["bold"], 22)
    f_reg_24 = cargar_fuente_pil(rutas_fuentes["regular"], 24)
    f_lgt_34 = cargar_fuente_pil(rutas_fuentes["light"], 34)
    f_lgt_24 = cargar_fuente_pil(rutas_fuentes["light"], 24)
    f_lgt_22 = cargar_fuente_pil(rutas_fuentes["light"], 22)

    generados = {}

    def barra_4_colores(draw, y, alto=16):
        seg = W // 4
        for idx, ch in enumerate([PALETA["naranja"], PALETA["cian"], PALETA["rosa"], PALETA["oliva"]]):
            draw.rectangle([idx * seg, y, (idx + 1) * seg + 2, y + alto], fill=ch)

    orden_post = 1
    for b in BLOQUES_META:
        sub = [x for x in items if x["bloque"]["id"] == b["id"]]
        if not sub:
            continue

        dir_post = CARPETA_IG_SALIDA / f"post_{orden_post:02d}_{b['id']}"
        dir_post.mkdir(parents=True, exist_ok=True)
        for viejo in dir_post.glob("*.png"):
            viejo.unlink()
        archivos_post = []

        lotes_con_titulo = []
        if len(sub) > 16:
            for sec in ["Barrancas", "Llolleo", "San Antonio"]:
                sec_items = [x for x in sub if x["sector"].startswith(sec)]
                sec_items.sort(key=lambda x: (not x["sernatur"], x["instagram"] is None, x["whatsapp"] is None, x["nombre"].lower()))
                if sec_items:
                    lotes_con_titulo.append((f"Sector {sec} · Destacados", sec_items[:4]))
        else:
            for lote in dividir_en_lotes_equilibrados(sub, max_por_slide=4):
                lotes_con_titulo.append(("Servicios verificados · San Antonio 2026-2027", lote))

        total_slides = 2 + len(lotes_con_titulo)

        # -------- SLIDE 1: PORTADA EDITORIAL LIMPIA (SIN BLOBS) --------
        img = Image.new("RGB", (W, H), PALETA["azul_inst"])
        draw = ImageDraw.Draw(img)
        barra_4_colores(draw, 0, 18)
        barra_4_colores(draw, H - 18, 18)

        draw.rounded_rectangle([72, 112, W - 72, H - 112], radius=24, fill=PALETA["blanco"])
        draw.rectangle([72, 112, W - 72, 128], fill=b["color"])

        # Kicker con contraste >= 4.5:1
        draw.rounded_rectangle([120, 184, 740, 240], radius=12, fill=b["color"])
        draw.text((148, 198), "Catálogo de Servicios Turísticos · 2026-2027", fill=b["color_texto_btn"], font=f_bld_22)

        y_t = 304
        for ln in wrap_pil(draw, b["nombre"], f_blk_76, W - 240, max_lines=3):
            draw.text((120, y_t), ln, fill=PALETA["azul_inst"], font=f_blk_76)
            y_t += 90

        y_t += 16
        draw.rectangle([120, y_t, 280, y_t + 8], fill=b["color"])
        y_t += 36

        for ln in wrap_pil(draw, b["subtitulo"], f_lgt_34, W - 240, max_lines=3):
            draw.text((120, y_t), ln, fill=PALETA["texto"], font=f_lgt_34)
            y_t += 48

        y_t += 28
        draw.text((120, y_t), "Herencia costera y memoria del litoral", fill=PALETA["texto_suave"], font=f_bld_26)
        draw.text((120, y_t + 44), b["alianza"], fill=PALETA["azul_inst"], font=f_lgt_24)

        draw.rounded_rectangle([120, H - 356, W - 120, H - 260], radius=16, fill=PALETA["fondo"], outline=PALETA["borde"], width=2)
        sufijo_srv = "servicio verificado" if len(sub) == 1 else "servicios verificados"
        draw.text((156, H - 326), f"{len(sub)} {sufijo_srv} en San Antonio", fill=PALETA["azul_inst"], font=f_blk_32)

        draw.rounded_rectangle([120, H - 228, 540, H - 160], radius=14, fill=PALETA["azul_inst"])
        draw.text((156, H - 210), "Desliza para descubrir  >", fill=PALETA["blanco"], font=f_bld_26)
        draw.text((W - 210, H - 208), f"1 / {total_slides}", fill=PALETA["texto_suave"], font=f_bld_26)

        p1 = dir_post / "slide_01_portada.png"
        img.save(p1, "PNG")
        archivos_post.append(p1.name)

        # -------- SLIDES DE FICHAS --------
        for s_idx, (sub_hdr, lote) in enumerate(lotes_con_titulo, start=2):
            img = Image.new("RGB", (W, H), PALETA["fondo"])
            draw = ImageDraw.Draw(img)

            draw.rectangle([0, 0, W, 136], fill=PALETA["azul_inst"])
            draw.rectangle([0, 136, W, 148], fill=b["color"])
            draw.text((64, 32), b["nombre"], fill=PALETA["blanco"], font=f_blk_38)
            draw.text((64, 86), sub_hdr, fill=PALETA["amarillo_inst"], font=f_lgt_24)
            draw.text((W - 145, 50), f"{s_idx} / {total_slides}", fill=PALETA["blanco"], font=f_bld_26)

            n_cards = len(lote)
            gap = 32 if n_cards <= 2 else (28 if n_cards == 3 else 24)
            card_h = 340 if n_cards <= 2 else (285 if n_cards == 3 else 250)
            bloque_total_h = n_cards * card_h + (n_cards - 1) * gap
            area_top, area_bot = 180, H - 86
            y_card = area_top + max(0, (area_bot - area_top - bloque_total_h) // 2)

            for p in lote:
                draw.rounded_rectangle([60, y_card, W - 60, y_card + card_h], radius=18, fill=PALETA["blanco"], outline=PALETA["borde"], width=2)
                draw.rectangle([60, y_card + 12, 72, y_card + card_h - 12], fill=b["color"])

                draw.text((104, y_card + 24), f"{p['subtipo']} · {p['sector']}", fill=PALETA["texto_suave"], font=f_bld_22)
                if p["sernatur"]:
                    draw.rounded_rectangle([W - 265, y_card + 20, W - 86, y_card + 54], radius=10, fill=PALETA["superficie_suave"], outline=PALETA["azul_inst"], width=2)
                    draw.text((W - 242, y_card + 25), "SERNATUR", fill=PALETA["azul_inst"], font=f_bld_22)

                nom_lns = wrap_pil(draw, p["nombre"], f_blk_38, W - 260, max_lines=1)
                draw.text((104, y_card + 60), nom_lns[0], fill=PALETA["texto"], font=f_blk_38)

                ubic = " · ".join([v for v in (p["direccion"], p["sector"]) if v])
                ubic_lns = wrap_pil(draw, f"Dirección: {ubic}", f_reg_24, W - 210, max_lines=1)
                if ubic_lns:
                    draw.text((104, y_card + 116), ubic_lns[0], fill=PALETA["texto"], font=f_reg_24)

                if p["horario"]:
                    hor_lns = wrap_pil(draw, f"Horario: {p['horario']}", f_lgt_24, W - 210, max_lines=1)
                    if hor_lns:
                        draw.text((104, y_card + 154), hor_lns[0], fill=PALETA["texto_suave"], font=f_lgt_24)

                if n_cards <= 2 and p["descripcion"]:
                    desc_lns = wrap_pil(draw, p["descripcion"], f_lgt_24, W - 210, max_lines=2)
                    yd = y_card + 194
                    for dl in desc_lns:
                        draw.text((104, yd), dl, fill=PALETA["texto_suave"], font=f_lgt_24)
                        yd += 32

                contacto_parts = []
                if p["instagram"]:
                    contacto_parts.append(f"IG: {p['instagram']}")
                if p["telefonos"]:
                    contacto_parts.append(f"Tel: {p['telefonos'][0]}")
                if not contacto_parts and p["web"]:
                    contacto_parts.append(f"Web: {re.sub(r'^https?://', '', p['web']).rstrip('/')}")
                if not contacto_parts and p["correo"]:
                    contacto_parts.append(p["correo"])

                if contacto_parts:
                    c_txt = "  ·  ".join(contacto_parts)
                    y_bar = y_card + card_h - 64
                    draw.rounded_rectangle([104, y_bar, W - 96, y_bar + 44], radius=10, fill=PALETA["fondo"])
                    c_lns = wrap_pil(draw, c_txt, f_bld_22, W - 230, max_lines=1)
                    draw.text((124, y_bar + 9), c_lns[0], fill=PALETA["azul_inst"], font=f_bld_22)

                y_card += card_h + gap

            draw.text((64, H - 56), "Oficina de Turismo · Ilustre Municipalidad de San Antonio · 2026-2027", fill=PALETA["texto_suave"], font=f_lgt_22)
            p_slide = dir_post / f"slide_{s_idx:02d}_fichas.png"
            img.save(p_slide, "PNG")
            archivos_post.append(p_slide.name)

        # -------- SLIDE FINAL: CIERRE / CTA --------
        img = Image.new("RGB", (W, H), PALETA["azul_inst"])
        draw = ImageDraw.Draw(img)
        barra_4_colores(draw, 0, 18)
        barra_4_colores(draw, H - 18, 18)

        draw.rounded_rectangle([84, 140, W - 84, H - 140], radius=24, fill=PALETA["blanco"])
        draw.rounded_rectangle([140, 212, 690, 268], radius=12, fill=b["color"])
        draw.text((168, 227), f"Conoce el bloque completo ({len(sub)} servicios)", fill=b["color_texto_btn"], font=f_bld_22)

        y_c = 328
        for ln in wrap_pil(draw, "Explora el catálogo interactivo completo", f_blk_52, W - 280, max_lines=3):
            draw.text((140, y_c), ln, fill=PALETA["azul_inst"], font=f_blk_52)
            y_c += 66

        y_c += 24
        cierre_txt = "Encuentra botones directos a WhatsApp, Google Maps e Instagram y filtra por sector en el enlace de nuestra biografía."
        for ln in wrap_pil(draw, cierre_txt, f_lgt_34, W - 280, max_lines=4):
            draw.text((140, y_c), ln, fill=PALETA["texto"], font=f_lgt_34)
            y_c += 46

        draw.rounded_rectangle([350, 810, 730, 1036], radius=18, fill=PALETA["fondo"], outline=PALETA["azul_inst"], width=3)
        draw.text((W // 2, 902), "Espacio para código QR", fill=PALETA["azul_inst"], font=f_blk_32, anchor="mm")
        draw.text((W // 2, 954), "o usa el enlace en la bio", fill=PALETA["texto_suave"], font=f_lgt_24, anchor="mm")

        draw.text((140, H - 245), "Oficina de Turismo · Municipalidad de San Antonio", fill=PALETA["azul_inst"], font=f_bld_26)
        draw.text((140, H - 208), "Herencia costera y memoria del litoral · 2026-2027", fill=PALETA["texto_suave"], font=f_lgt_24)
        draw.text((W - 220, H - 225), f"{total_slides} / {total_slides}", fill=PALETA["texto_suave"], font=f_bld_26)

        p_end = dir_post / f"slide_{total_slides:02d}_cierre.png"
        img.save(p_end, "PNG")
        archivos_post.append(p_end.name)

        generados[dir_post.name] = archivos_post
        orden_post += 1

    return generados

# ================= VERIFICACIÓN AUTOMÁTICA =================
def verificar_salidas(items):
    # 1. Regla legal SERNATUR
    for it in items:
        if it["rubro"] == "Alojamientos":
            assert it["sernatur"], f"Error legal: Alojamiento sin SERNATUR vigente en PDF/IG ({it['nombre']})."
    # 2. Paleta sin color prohibido
    assert "#87BC70" not in " ".join(PALETA.values()).upper(), "Error: color prohibido #87BC70 en paleta."
    # 3. Verificación del PDF generado (cero fugas de RUT y enlaces presentes)
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(ARCHIVO_PDF_SALIDA))
        txt_all = "\n".join((p.extract_text() or "") for p in reader.pages)
        assert not re.findall(r"\b\d{1,2}\.\d{3}\.\d{3}-[0-9Kk]\b", txt_all), "Error crítico: posible RUT expuesto en PDF."
        n_links = sum(
            1 for p in reader.pages for a in (p.get("/Annots") or [])
            if a.get_object().get("/Subtype") == "/Link"
        )
        assert n_links > 0, "Error: el PDF no contiene enlaces interactivos."
        print(f"[VERIFICADO] PDF auditado: 0 fugas de RUT, {n_links} enlaces interactivos activos, 0 alojamientos sin SERNATUR.")
    except ImportError:
        print("[INFO] pypdf no instalado: verificación legal de items aprobada (instala pypdf si quieres auditar texto del PDF).")

def main():
    rutas_fuentes = localizar_fuentes()
    fuentes_pdf = registrar_fuentes_pdf(rutas_fuentes)
    items = cargar_prestadores()

    total_pags = generar_pdf_interactivo(items, fuentes_pdf)
    carruseles = generar_carruseles_instagram(items, rutas_fuentes)
    verificar_salidas(items)

    print(f"PDF interactivo generado -> {ARCHIVO_PDF_SALIDA} ({total_pags} páginas, {len(items)} prestadores)")
    print(f"Fuente detectada (black): {rutas_fuentes['black'] or 'Helvetica-Bold (fallback)'}")
    print(f"Carruseles Instagram (1080x1350 px) en -> {CARPETA_IG_SALIDA}/")
    for carpeta, slides in carruseles.items():
        print(f"  - {carpeta}: {len(slides)} láminas ({', '.join(slides)})")

if __name__ == "__main__":
    main()
