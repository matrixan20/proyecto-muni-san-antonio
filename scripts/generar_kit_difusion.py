"""Generador reproducible e idempotente del Kit de Difusión Oficial 2026-2027.

Oficina de Turismo · Ilustre Municipalidad de San Antonio.
Concepto editorial: "Herencia costera y memoria del litoral".

Uso:
    python scripts/generar_kit_difusion.py
    python scripts/generar_kit_difusion.py --base-url https://turismo.sanantonio.cl

Genera en salidas/kit_difusion/:
  1. Afiche_QR_Turismo_San_Antonio_A4_ES_EN.pdf (A4 vectorial, Paleta Institucional)
  2. Afiche_QR_Turismo_San_Antonio_A4_ES_EN.png (A4 300 DPI, 2480x3508 px)
  3. QR_Catalogo_Servicios.png (1200x1200 px, nivel H)
  4. QR_Rutas_Audioguiadas.png (1200x1200 px, nivel H)
  5. IG_Carrusel_Rutas_01_Portada.png (1080x1350 px, Paleta RRSS)
  6. IG_Carrusel_Rutas_02_Borde_Costero.png (1080x1350 px, Paleta RRSS)
  7. IG_Carrusel_Rutas_03_Naturaleza_Maipo.png (1080x1350 px, Paleta RRSS)
  8. IG_Carrusel_Rutas_04_Lo_Gallardo_QR.png (1080x1350 px, Paleta RRSS + QR)
  9. IG_Story_Temporada_2026_2027.png (1080x1920 px, Paleta RRSS + zonas seguras)
 10. COPY_RRSS_2026_2027.md (textos listos para publicar)
"""

from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path
from urllib.parse import urlparse

import qrcode
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
KIT_DIR = BASE_DIR / "salidas" / "kit_difusion"
DEFAULT_BASE_URL = "https://matrixan20.github.io/proyecto-muni-san-antonio"

# Paletas separadas estrictamente segun manual oficial (prohibido el verde descartado)
PALETA_INST = {
    "azul": "#4C67A7",
    "amarillo": "#FEEE00",
    "blanco": "#FEFEFE",
    "fondo": "#F5F7FA",
    "texto": "#111827",
    "texto_sec": "#4B5565",
    "borde": "#D4DCE8",
}

PALETA_RRSS = {
    "cian": "#16B7CB",
    "naranja": "#F49935",
    "rosa": "#EC6B83",
    "oliva": "#ADCC54",
    "blanco": "#FEFEFE",
    "fondo": "#F5F7FA",
    "texto": "#111827",
    "texto_sec": "#4B5565",
    "borde": "#DCE3EE",
}


def hex_rgb(hx: str) -> tuple[int, int, int]:
    hx = hx.lstrip("#")
    return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))


def c_hex(hx: str):
    return colors.HexColor(hx)


def normalizar_base_url(url: str) -> str:
    limpia = str(url or "").strip().rstrip("/")
    parsed = urlparse(limpia)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"--base-url inválida: '{url}'. Usa una URL completa https://...")
    return limpia


def leer_metricas_reales() -> tuple[int, int]:
    """Lee conteos reales (Temperatura 0.0) desde web/index.html y web/rutas_datos.js."""
    n_prestadores = 83
    n_rutas = 5
    idx_path = WEB_DIR / "index.html"
    if idx_path.exists():
        raw_idx = idx_path.read_text(encoding="utf-8")
        m = re.search(r"const\s+PRESTADORES\s*=\s*(\[.*?\]);", raw_idx, re.S)
        if m:
            try:
                n_prestadores = len(json.loads(m.group(1)))
            except Exception:
                pass
    rut_path = WEB_DIR / "rutas_datos.js"
    if rut_path.exists():
        raw_rut = rut_path.read_text(encoding="utf-8")
        m = re.search(r"window\.RUTAS_SAN_ANTONIO\s*=\s*(\[.*\]);", raw_rut, re.S)
        if m:
            try:
                n_rutas = len(json.loads(m.group(1)))
            except Exception:
                pass
    return n_prestadores, n_rutas


def localizar_fuentes() -> dict[str, str]:
    carpetas = [
        BASE_DIR / "fuentes",
        Path("C:/Windows/Fonts"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts",
    ]
    candidatos = {
        "black": ["Montserrat-Black.ttf"],
        "bold": ["Montserrat-Bold.ttf"],
        "regular": ["Montserrat-Regular.ttf"],
        "light": ["Montserrat-Light.ttf"],
    }
    rutas = {}
    for peso, nombres in candidatos.items():
        encontrado = None
        for nombre in nombres:
            for carpeta in carpetas:
                p = carpeta / nombre
                if p.exists():
                    encontrado = str(p)
                    break
            if encontrado:
                break
        if not encontrado:
            raise FileNotFoundError(f"Falta la fuente oficial Montserrat ({peso}) en {BASE_DIR / 'fuentes'}.")
        rutas[peso] = encontrado
    return rutas


def registrar_fuentes_pdf(rutas: dict[str, str]) -> dict[str, str]:
    mapa = {}
    for clave, nombre_pdf in [
        ("black", "Mont-Kit-Black"),
        ("bold", "Mont-Kit-Bold"),
        ("regular", "Mont-Kit-Reg"),
        ("light", "Mont-Kit-Light"),
    ]:
        if nombre_pdf not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(nombre_pdf, rutas[clave]))
        mapa[clave] = nombre_pdf
    return mapa


def crear_qr_pil(url: str, size_px: int, quiet_modules: int = 4) -> Image.Image:
    """Genera un QR de alta correccion (H) con modulos nitidos NEAREST y zona tranquila generosa."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=quiet_modules,
    )
    qr.add_data(url)
    qr.make(fit=True)
    img_raw = qr.make_image(fill_color=PALETA_INST["texto"], back_color=PALETA_INST["blanco"]).convert("RGB")
    # Escalar con NEAREST para preservar bordes 100% nitidos en imprenta y escaneo rapido
    side = img_raw.width
    escala = max(1, size_px // side)
    qr_scaled = img_raw.resize((side * escala, side * escala), Image.Resampling.NEAREST)
    lienzo = Image.new("RGB", (size_px, size_px), hex_rgb(PALETA_INST["blanco"]))
    ox = (size_px - qr_scaled.width) // 2
    oy = (size_px - qr_scaled.height) // 2
    lienzo.paste(qr_scaled, (ox, oy))
    return lienzo


def wrap_pil(draw: ImageDraw.ImageDraw, texto: str, font: ImageFont.FreeTypeFont, max_w: int) -> list[str]:
    palabras = str(texto).split()
    lineas, actual = [], ""
    for p in palabras:
        cand = f"{actual} {p}".strip() if actual else p
        if draw.textlength(cand, font=font) <= max_w:
            actual = cand
        else:
            if actual:
                lineas.append(actual)
            if draw.textlength(p, font=font) > max_w:
                trozo = ""
                for ch in p:
                    if draw.textlength(trozo + ch, font=font) <= max_w:
                        trozo += ch
                    else:
                        if trozo:
                            lineas.append(trozo)
                        trozo = ch
                actual = trozo
            else:
                actual = p
    if actual:
        lineas.append(actual)
    return lineas


def wrap_pdf(texto: str, fuente: str, tam: float, max_w: float) -> list[str]:
    palabras = str(texto).split()
    lineas, actual = [], ""
    for p in palabras:
        cand = f"{actual} {p}".strip() if actual else p
        if stringWidth(cand, fuente, tam) <= max_w:
            actual = cand
        else:
            if actual:
                lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas


def dibujar_franja_rrss(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int):
    colores = [PALETA_RRSS["naranja"], PALETA_RRSS["cian"], PALETA_RRSS["rosa"], PALETA_RRSS["oliva"]]
    tramo = w / 4.0
    for idx, col in enumerate(colores):
        draw.rectangle([int(x + idx * tramo), y, int(x + (idx + 1) * tramo) + 1, y + h], fill=hex_rgb(col))


# ================= 1. AFICHE QR A4 BILINGUE (PDF + PNG 300 DPI) =================
def generar_afiche_pdf(url_catalogo: str, url_rutas: str, qr_cat_path: Path, qr_rut_path: Path, fuentes: dict[str, str], n_prest: int, n_rutas: int) -> Path:
    out_pdf = KIT_DIR / "Afiche_QR_Turismo_San_Antonio_A4_ES_EN.pdf"
    c = canvas.Canvas(str(out_pdf), pagesize=A4, invariant=1)
    c.setTitle("Afiche QR Oficial · Turismo San Antonio 2026-2027 (ES / EN)")
    c.setAuthor("Oficina de Turismo · Ilustre Municipalidad de San Antonio")
    c.setSubject("Afiche bilingüe de códigos QR para terminal de cruceros y puntos de información")

    w, h = A4
    m = 16 * mm
    uw = w - 2 * m

    # Fondo suave
    c.setFillColor(c_hex(PALETA_INST["fondo"]))
    c.rect(0, 0, w, h, stroke=0, fill=1)

    # Cabecera Institucional (#4C67A7 + acento #FEEE00)
    hero_h = 56 * mm
    c.setFillColor(c_hex(PALETA_INST["azul"]))
    c.rect(0, h - hero_h, w, hero_h, stroke=0, fill=1)
    c.setFillColor(c_hex(PALETA_INST["amarillo"]))
    c.rect(0, h - hero_h - 3.2 * mm, w, 3.2 * mm, stroke=0, fill=1)

    c.setFillColor(c_hex(PALETA_INST["amarillo"]))
    c.setFont(fuentes["bold"], 8.6)
    c.drawString(m, h - 13.5 * mm, "OFICINA DE TURISMO · ILUSTRE MUNICIPALIDAD DE SAN ANTONIO · 2026-2027")

    c.setFillColor(c_hex(PALETA_INST["blanco"]))
    c.setFont(fuentes["black"], 27)
    c.drawString(m, h - 27.5 * mm, "Descubre San Antonio")

    c.setFillColor(c_hex("#E8EFFC"))
    c.setFont(fuentes["light"], 13.5)
    c.drawString(m, h - 37.5 * mm, "Discover San Antonio  ·  Guía Digital Oficial / Official Digital Guide")

    c.setFillColor(c_hex(PALETA_INST["amarillo"]))
    c.setFont(fuentes["bold"], 8.8)
    c.drawString(m, h - 48.5 * mm, "Herencia costera y memoria del litoral   |   Coastal Heritage & Living Memory")

    # Dos bloques QR principales
    bloques = [
        {
            "num": "01",
            "accent": PALETA_INST["azul"],
            "accent_txt": PALETA_INST["blanco"],
            "tit_es": "Catálogo de Servicios Turísticos",
            "tit_en": "Tourist Services Catalog",
            "desc_es": f"Explora {n_prest} prestadores verificados: gastronomía local, alojamientos registrados y artesanía.",
            "desc_en": f"Explore {n_prest} verified local services: gastronomy, certified lodging and local crafts.",
            "meta": "ES · EN · PT  |  WhatsApp, horarios y ubicación en mapa",
            "url": url_catalogo,
            "qr": qr_cat_path,
        },
        {
            "num": "02",
            "accent": PALETA_INST["amarillo"],
            "accent_txt": PALETA_INST["texto"],
            "tit_es": "Rutas Audioguiadas GPS",
            "tit_en": "GPS Audio Walking Tours",
            "desc_es": f"Recorre {n_rutas} circuitos peatonales a tu ritmo con mapa, audioguías y Pasaporte del Litoral.",
            "desc_en": f"Walk {n_rutas} self-guided routes at your own pace with map, audio stories and offline mode.",
            "meta": "ES · EN · PT  |  Funciona sin señal / Works offline",
            "url": url_rutas,
            "qr": qr_rut_path,
        },
    ]

    y_top = h - hero_h - 12 * mm
    card_h = 84 * mm
    gap = 9 * mm

    for b in bloques:
        cy = y_top - card_h
        c.setFillColor(c_hex(PALETA_INST["blanco"]))
        c.setStrokeColor(c_hex(PALETA_INST["borde"]))
        c.setLineWidth(1.0)
        c.roundRect(m, cy, uw, card_h, 4 * mm, stroke=1, fill=1)

        # Banda lateral institucional
        c.setFillColor(c_hex(b["accent"]))
        c.roundRect(m, cy, 3.6 * mm, card_h, 1.8 * mm, stroke=0, fill=1)
        c.rect(m + 1.8 * mm, cy, 1.8 * mm, card_h, stroke=0, fill=1)

        # Zona izquierda de texto
        tx = m + 9 * mm
        txt_w = 96 * mm

        # Pastilla numerada
        c.setFillColor(c_hex(b["accent"]))
        c.roundRect(tx, cy + card_h - 14 * mm, 13 * mm, 7.2 * mm, 2 * mm, stroke=0, fill=1)
        c.setFillColor(c_hex(b["accent_txt"]))
        c.setFont(fuentes["black"], 9.5)
        c.drawCentredString(tx + 6.5 * mm, cy + card_h - 11.7 * mm, b["num"])

        # Titulo ES + subtitulo EN
        c.setFillColor(c_hex(PALETA_INST["texto"]))
        c.setFont(fuentes["black"], 14.5)
        ty = cy + card_h - 22.5 * mm
        for ln in wrap_pdf(b["tit_es"], fuentes["black"], 14.5, txt_w):
            c.drawString(tx, ty, ln)
            ty -= 5.8 * mm

        c.setFillColor(c_hex(PALETA_INST["azul"]))
        c.setFont(fuentes["light"], 11.2)
        c.drawString(tx, ty - 0.5 * mm, b["tit_en"])
        ty -= 7.2 * mm

        # Descripcion ES
        c.setFillColor(c_hex(PALETA_INST["texto"]))
        c.setFont(fuentes["regular"], 8.6)
        for ln in wrap_pdf(b["desc_es"], fuentes["regular"], 8.6, txt_w):
            c.drawString(tx, ty, ln)
            ty -= 3.9 * mm

        ty -= 1.8 * mm
        # Descripcion EN
        c.setFillColor(c_hex(PALETA_INST["texto_sec"]))
        c.setFont(fuentes["light"], 8.4)
        for ln in wrap_pdf(b["desc_en"], fuentes["light"], 8.4, txt_w):
            c.drawString(tx, ty, ln)
            ty -= 3.8 * mm

        # Etiqueta de caracteristicas
        c.setFillColor(c_hex(PALETA_INST["fondo"]))
        c.setStrokeColor(c_hex(PALETA_INST["borde"]))
        c.setLineWidth(0.6)
        c.roundRect(tx, cy + 12.5 * mm, txt_w, 7.2 * mm, 2 * mm, stroke=1, fill=1)
        c.setFillColor(c_hex(PALETA_INST["texto"]))
        c.setFont(fuentes["bold"], 7.6)
        c.drawString(tx + 3 * mm, cy + 14.9 * mm, b["meta"])

        # URL legible y clicable
        c.setFillColor(c_hex(PALETA_INST["azul"]))
        c.setFont(fuentes["bold"], 7.4)
        c.drawString(tx, cy + 6.2 * mm, b["url"])
        url_w = stringWidth(b["url"], fuentes["bold"], 7.4)
        c.linkURL(b["url"], (tx, cy + 4.5 * mm, tx + url_w, cy + 10 * mm), relative=0)

        # Zona derecha: QR de alto contraste con marco limpio
        qr_size = 62 * mm
        qx = m + uw - qr_size - 7 * mm
        qy = cy + (card_h - qr_size) / 2.0 + 3.0 * mm
        c.setFillColor(c_hex(PALETA_INST["blanco"]))
        c.setStrokeColor(c_hex(PALETA_INST["azul"]))
        c.setLineWidth(1.4)
        c.roundRect(qx - 1.5 * mm, qy - 1.5 * mm, qr_size + 3 * mm, qr_size + 3 * mm, 2.5 * mm, stroke=1, fill=1)
        c.drawImage(str(b["qr"]), qx, qy, width=qr_size, height=qr_size, preserveAspectRatio=True)

        c.setFillColor(c_hex(PALETA_INST["texto"]))
        c.setFont(fuentes["black"], 7.8)
        c.drawCentredString(qx + qr_size / 2.0, cy + 5.2 * mm, "ESCANEA AQUÍ  ·  SCAN HERE")

        y_top = cy - gap

    # Franja de instruccion en Amarillo Institucional (#FEEE00 + texto oscuro #111827)
    ins_h = 15 * mm
    ins_y = 26 * mm
    c.setFillColor(c_hex(PALETA_INST["amarillo"]))
    c.roundRect(m, ins_y, uw, ins_h, 3 * mm, stroke=0, fill=1)
    c.setFillColor(c_hex(PALETA_INST["texto"]))
    c.setFont(fuentes["black"], 9.5)
    c.drawCentredString(w / 2.0, ins_y + 8.6 * mm, "Apunta la cámara de tu celular al código QR · Acceso gratuito sin registro")
    c.setFont(fuentes["regular"], 8.4)
    c.drawCentredString(w / 2.0, ins_y + 3.4 * mm, "Point your smartphone camera at the QR code · Free access, no sign-up required")

    # Pie institucional
    pie_h = 19 * mm
    c.setFillColor(c_hex(PALETA_INST["azul"]))
    c.rect(0, 0, w, pie_h, stroke=0, fill=1)
    c.setFillColor(c_hex(PALETA_INST["blanco"]))
    c.setFont(fuentes["bold"], 8.8)
    c.drawCentredString(w / 2.0, 10.6 * mm, "Oficina de Turismo · Ilustre Municipalidad de San Antonio")
    c.setFillColor(c_hex(PALETA_INST["amarillo"]))
    c.setFont(fuentes["light"], 8.2)
    c.drawCentredString(w / 2.0, 5.2 * mm, "Herencia costera y memoria del litoral · Temporada 2026-2027")

    c.showPage()
    c.save()
    return out_pdf


def generar_afiche_png_300dpi(url_catalogo: str, url_rutas: str, qr_cat_img: Image.Image, qr_rut_img: Image.Image, rutas_fuentes: dict[str, str], n_prest: int, n_rutas: int) -> Path:
    """Version PNG A4 a 300 DPI (2480x3508 px) con identica paleta institucional."""
    W, H = 2480, 3508
    m = 189
    uw = W - 2 * m
    img = Image.new("RGB", (W, H), hex_rgb(PALETA_INST["fondo"]))
    draw = ImageDraw.Draw(img)

    f_kicker = ImageFont.truetype(rutas_fuentes["bold"], 36)
    f_h1 = ImageFont.truetype(rutas_fuentes["black"], 112)
    f_sub = ImageFont.truetype(rutas_fuentes["light"], 56)
    f_tag = ImageFont.truetype(rutas_fuentes["bold"], 36)
    f_num = ImageFont.truetype(rutas_fuentes["black"], 40)
    f_ctit = ImageFont.truetype(rutas_fuentes["black"], 60)
    f_csub = ImageFont.truetype(rutas_fuentes["light"], 46)
    f_body = ImageFont.truetype(rutas_fuentes["regular"], 36)
    f_body_l = ImageFont.truetype(rutas_fuentes["light"], 35)
    f_meta = ImageFont.truetype(rutas_fuentes["bold"], 32)
    f_url = ImageFont.truetype(rutas_fuentes["bold"], 30)
    f_scan = ImageFont.truetype(rutas_fuentes["black"], 32)
    f_ins1 = ImageFont.truetype(rutas_fuentes["black"], 40)
    f_ins2 = ImageFont.truetype(rutas_fuentes["regular"], 35)

    # Cabecera
    hero_h = 660
    draw.rectangle([0, 0, W, hero_h], fill=hex_rgb(PALETA_INST["azul"]))
    draw.rectangle([0, hero_h, W, hero_h + 38], fill=hex_rgb(PALETA_INST["amarillo"]))

    draw.text((m, 118), "OFICINA DE TURISMO · ILUSTRE MUNICIPALIDAD DE SAN ANTONIO · 2026-2027", font=f_kicker, fill=hex_rgb(PALETA_INST["amarillo"]))
    draw.text((m, 200), "Descubre San Antonio", font=f_h1, fill=hex_rgb(PALETA_INST["blanco"]))
    draw.text((m, 352), "Discover San Antonio  ·  Guía Digital Oficial / Official Digital Guide", font=f_sub, fill=hex_rgb("#E8EFFC"))
    draw.text((m, 472), "Herencia costera y memoria del litoral   |   Coastal Heritage & Living Memory", font=f_tag, fill=hex_rgb(PALETA_INST["amarillo"]))

    bloques = [
        {
            "num": "01",
            "accent": PALETA_INST["azul"],
            "accent_txt": PALETA_INST["blanco"],
            "tit_es": "Catálogo de Servicios Turísticos",
            "tit_en": "Tourist Services Catalog",
            "desc_es": f"Explora {n_prest} prestadores verificados: gastronomía local, alojamientos registrados y artesanía.",
            "desc_en": f"Explore {n_prest} verified local services: gastronomy, certified lodging and local crafts.",
            "meta": "ES · EN · PT  |  WhatsApp, horarios y ubicación en mapa",
            "url": url_catalogo,
            "qr": qr_cat_img,
        },
        {
            "num": "02",
            "accent": PALETA_INST["amarillo"],
            "accent_txt": PALETA_INST["texto"],
            "tit_es": "Rutas Audioguiadas GPS",
            "tit_en": "GPS Audio Walking Tours",
            "desc_es": f"Recorre {n_rutas} circuitos peatonales a tu ritmo con mapa, audioguías y Pasaporte del Litoral.",
            "desc_en": f"Walk {n_rutas} self-guided routes at your own pace with map, audio stories and offline mode.",
            "meta": "ES · EN · PT  |  Funciona sin señal / Works offline",
            "url": url_rutas,
            "qr": qr_rut_img,
        },
    ]

    y = hero_h + 142
    card_h = 992
    gap = 106
    for b in bloques:
        draw.rounded_rectangle([m, y, m + uw, y + card_h], radius=46, fill=hex_rgb(PALETA_INST["blanco"]), outline=hex_rgb(PALETA_INST["borde"]), width=4)
        draw.rounded_rectangle([m, y, m + 42, y + card_h], radius=20, fill=hex_rgb(b["accent"]))
        draw.rectangle([m + 21, y, m + 42, y + card_h], fill=hex_rgb(b["accent"]))

        tx = m + 106
        txt_w = 1134
        # Pastilla numerada
        draw.rounded_rectangle([tx, y + 72, tx + 152, y + 156], radius=22, fill=hex_rgb(b["accent"]))
        nb = draw.textbbox((0, 0), b["num"], font=f_num)
        draw.text((tx + 76 - (nb[2] - nb[0]) / 2 - nb[0], y + 114 - (nb[3] - nb[1]) / 2 - nb[1]), b["num"], font=f_num, fill=hex_rgb(b["accent_txt"]))

        ty = y + 190
        for ln in wrap_pil(draw, b["tit_es"], f_ctit, txt_w):
            draw.text((tx, ty), ln, font=f_ctit, fill=hex_rgb(PALETA_INST["texto"]))
            ty += 70
        draw.text((tx, ty + 4), b["tit_en"], font=f_csub, fill=hex_rgb(PALETA_INST["azul"]))
        ty += 82

        for ln in wrap_pil(draw, b["desc_es"], f_body, txt_w):
            draw.text((tx, ty), ln, font=f_body, fill=hex_rgb(PALETA_INST["texto"]))
            ty += 48
        ty += 22
        for ln in wrap_pil(draw, b["desc_en"], f_body_l, txt_w):
            draw.text((tx, ty), ln, font=f_body_l, fill=hex_rgb(PALETA_INST["texto_sec"]))
            ty += 46

        # Barra meta
        my = y + card_h - 230
        draw.rounded_rectangle([tx, my, tx + txt_w, my + 84], radius=20, fill=hex_rgb(PALETA_INST["fondo"]), outline=hex_rgb(PALETA_INST["borde"]), width=3)
        draw.text((tx + 34, my + 24), b["meta"], font=f_meta, fill=hex_rgb(PALETA_INST["texto"]))
        draw.text((tx, y + card_h - 114), b["url"], font=f_url, fill=hex_rgb(PALETA_INST["azul"]))

        # QR derecha
        qr_sz = 732
        qx = m + uw - qr_sz - 82
        qy = y + (card_h - qr_sz) // 2 - 36
        draw.rounded_rectangle([qx - 18, qy - 18, qx + qr_sz + 18, qy + qr_sz + 18], radius=28, fill=hex_rgb(PALETA_INST["blanco"]), outline=hex_rgb(PALETA_INST["azul"]), width=6)
        qr_fit = b["qr"].resize((qr_sz, qr_sz), Image.Resampling.NEAREST)
        img.paste(qr_fit, (qx, qy))
        sb = draw.textbbox((0, 0), "ESCANEA AQUÍ  ·  SCAN HERE", font=f_scan)
        draw.text((qx + qr_sz / 2 - (sb[2] - sb[0]) / 2, y + card_h - 102), "ESCANEA AQUÍ  ·  SCAN HERE", font=f_scan, fill=hex_rgb(PALETA_INST["texto"]))

        y += card_h + gap

    # Franja instruccion
    ins_y = H - 486
    ins_h = 180
    draw.rounded_rectangle([m, ins_y, m + uw, ins_y + ins_h], radius=34, fill=hex_rgb(PALETA_INST["amarillo"]))
    t1 = "Apunta la cámara de tu celular al código QR · Acceso gratuito sin registro"
    t2 = "Point your smartphone camera at the QR code · Free access, no sign-up required"
    b1 = draw.textbbox((0, 0), t1, font=f_ins1)
    b2 = draw.textbbox((0, 0), t2, font=f_ins2)
    draw.text((W / 2 - (b1[2] - b1[0]) / 2, ins_y + 38), t1, font=f_ins1, fill=hex_rgb(PALETA_INST["texto"]))
    draw.text((W / 2 - (b2[2] - b2[0]) / 2, ins_y + 102), t2, font=f_ins2, fill=hex_rgb(PALETA_INST["texto"]))

    # Pie
    pie_y = H - 224
    draw.rectangle([0, pie_y, W, H], fill=hex_rgb(PALETA_INST["azul"]))
    p1 = "Oficina de Turismo · Ilustre Municipalidad de San Antonio"
    p2 = "Herencia costera y memoria del litoral · Temporada 2026-2027"
    bp1 = draw.textbbox((0, 0), p1, font=f_kicker)
    bp2 = draw.textbbox((0, 0), p2, font=f_body_l)
    draw.text((W / 2 - (bp1[2] - bp1[0]) / 2, pie_y + 56), p1, font=f_kicker, fill=hex_rgb(PALETA_INST["blanco"]))
    draw.text((W / 2 - (bp2[2] - bp2[0]) / 2, pie_y + 118), p2, font=f_body_l, fill=hex_rgb(PALETA_INST["amarillo"]))

    out_png = KIT_DIR / "Afiche_QR_Turismo_San_Antonio_A4_ES_EN.png"
    img.save(out_png, "PNG", dpi=(300, 300), optimize=True)
    return out_png


# ================= 2. CARRUSEL INSTAGRAM 4:5 (1080x1350 px, PALETA RRSS) =================
def crear_base_carrusel(accent_hex: str, kicker: str, num_slide: str, rutas_fuentes: dict[str, str]):
    W, H = 1080, 1350
    img = Image.new("RGB", (W, H), hex_rgb(PALETA_RRSS["blanco"]))
    draw = ImageDraw.Draw(img)

    # Franja territorial superior fina + barra de acento de bloque
    dibujar_franja_rrss(draw, 0, 0, W, 14)
    draw.rectangle([0, 14, W, 32], fill=hex_rgb(accent_hex))

    f_kick = ImageFont.truetype(rutas_fuentes["bold"], 24)
    f_pie = ImageFont.truetype(rutas_fuentes["light"], 24)
    f_slide = ImageFont.truetype(rutas_fuentes["black"], 24)

    # Kicker sobre pastilla sobria con contraste >= 4.5:1
    m = 72
    kw = int(draw.textlength(kicker, font=f_kick)) + 40
    draw.rounded_rectangle([m, 84, m + kw, 132], radius=10, fill=hex_rgb(accent_hex))
    draw.text((m + 20, 93), kicker, font=f_kick, fill=hex_rgb(PALETA_RRSS["texto"]))

    # Pie editorial uniforme
    draw.line([(m, H - 108), (W - m, H - 108)], fill=hex_rgb(PALETA_RRSS["borde"]), width=2)
    draw.text((m, H - 80), "Oficina de Turismo San Antonio · 2026-2027", font=f_pie, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
    sw = int(draw.textlength(num_slide, font=f_slide))
    draw.text((W - m - sw, H - 82), num_slide, font=f_slide, fill=hex_rgb(PALETA_RRSS["texto"]))
    return img, draw


def generar_carrusel_ig(url_rutas: str, qr_rut_img: Image.Image, rutas_fuentes: dict[str, str], n_rutas: int) -> list[Path]:
    m = 72
    uw = 1080 - 2 * m
    f_h1 = ImageFont.truetype(rutas_fuentes["black"], 64)
    f_h1_sm = ImageFont.truetype(rutas_fuentes["black"], 54)
    f_sub = ImageFont.truetype(rutas_fuentes["light"], 34)
    f_card_t = ImageFont.truetype(rutas_fuentes["black"], 30)
    f_card_d = ImageFont.truetype(rutas_fuentes["regular"], 25)
    f_num = ImageFont.truetype(rutas_fuentes["black"], 28)
    f_badge = ImageFont.truetype(rutas_fuentes["bold"], 24)
    f_url = ImageFont.truetype(rutas_fuentes["bold"], 22)

    salidas = []

    # --- Slide 01: Portada ---
    img, draw = crear_base_carrusel(PALETA_RRSS["cian"], "OFICINA DE TURISMO · LANZAMIENTO 2026-2027", "01 / 04", rutas_fuentes)
    y = 172
    for ln in wrap_pil(draw, "Recorre San Antonio a tu ritmo", f_h1, uw):
        draw.text((m, y), ln, font=f_h1, fill=hex_rgb(PALETA_RRSS["texto"]))
        y += 76
    y += 12
    for ln in wrap_pil(draw, f"Rutas Audioguiadas 2026-2027 · {n_rutas} circuitos peatonales con historia viva del litoral.", f_sub, uw):
        draw.text((m, y), ln, font=f_sub, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
        y += 46

    y += 38
    features = [
        ("01", PALETA_RRSS["naranja"], "Directo en tu celular", "Mapa peatonal interactivo con paradas numeradas y flechas de dirección."),
        ("02", PALETA_RRSS["cian"], "Multi-idioma para visitantes", "Disponible en español, inglés y portugués para residentes y turistas."),
        ("03", PALETA_RRSS["oliva"], "Funciona sin señal móvil", "Guarda la ruta antes de salir y escucha los relatos incluso sin internet."),
    ]
    for num, col, tit, desc in features:
        ch = 172
        draw.rounded_rectangle([m, y, m + uw, y + ch], radius=20, fill=hex_rgb(PALETA_RRSS["fondo"]), outline=hex_rgb(PALETA_RRSS["borde"]), width=2)
        draw.rounded_rectangle([m, y, m + 16, y + ch], radius=8, fill=hex_rgb(col))
        draw.rectangle([m + 8, y, m + 16, y + ch], fill=hex_rgb(col))

        draw.rounded_rectangle([m + 40, y + 32, m + 106, y + 86], radius=12, fill=hex_rgb(col))
        nb = draw.textbbox((0, 0), num, font=f_num)
        draw.text((m + 73 - (nb[2] - nb[0]) / 2 - nb[0], y + 59 - (nb[3] - nb[1]) / 2 - nb[1]), num, font=f_num, fill=hex_rgb(PALETA_RRSS["texto"]))

        draw.text((m + 130, y + 34), tit, font=f_card_t, fill=hex_rgb(PALETA_RRSS["texto"]))
        dy = y + 80
        for ln in wrap_pil(draw, desc, f_card_d, uw - 160):
            draw.text((m + 130, dy), ln, font=f_card_d, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
            dy += 34
        y += ch + 26

    # Concepto editorial
    draw.text((m, 1170), "Herencia costera y memoria del litoral  ·  Desliza para conocer los circuitos", font=f_badge, fill=hex_rgb(PALETA_RRSS["texto"]))
    p1 = KIT_DIR / "IG_Carrusel_Rutas_01_Portada.png"
    img.save(p1, "PNG", optimize=True)
    salidas.append(p1)

    # --- Slide 02: Borde Costero (Paseo Bellamar, Ex Estacion, Punta Panul) ---
    img, draw = crear_base_carrusel(PALETA_RRSS["naranja"], "CIRCUITO 01 · BORDE COSTERO URBANO", "02 / 04", rutas_fuentes)
    y = 172
    for ln in wrap_pil(draw, "Paseo Bellamar, Ex Estación y Punta Panul", f_h1_sm, uw):
        draw.text((m, y), ln, font=f_h1_sm, fill=hex_rgb(PALETA_RRSS["texto"]))
        y += 66
    y += 12
    for ln in wrap_pil(draw, "Herencia portuaria, comercio tradicional y miradores abiertos hacia la bahía de San Antonio.", f_sub, uw):
        draw.text((m, y), ln, font=f_sub, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
        y += 44

    y += 32
    hitos_bc = [
        ("01", "Paseo Bellamar", "Borde costero emblemático junto a Caleta Pacheco Altamirano, artesanía y memoria ferroviaria."),
        ("02", "Ex Estación y Plaza de Armas", "Centro cívico donde llegó el primer tren de 1912 y creció el comercio porteño."),
        ("03", "Faro Punta Panul", "Hito marítimo histórico sobre el acantilado con panorámica del puerto y el Pacífico."),
    ]
    for num, tit, desc in hitos_bc:
        ch = 166
        draw.rounded_rectangle([m, y, m + uw, y + ch], radius=18, fill=hex_rgb(PALETA_RRSS["fondo"]), outline=hex_rgb(PALETA_RRSS["borde"]), width=2)
        draw.rounded_rectangle([m + 28, y + 28, m + 92, y + 80], radius=12, fill=hex_rgb(PALETA_RRSS["naranja"]))
        nb = draw.textbbox((0, 0), num, font=f_num)
        draw.text((m + 60 - (nb[2] - nb[0]) / 2 - nb[0], y + 54 - (nb[3] - nb[1]) / 2 - nb[1]), num, font=f_num, fill=hex_rgb(PALETA_RRSS["texto"]))
        draw.text((m + 114, y + 30), tit, font=f_card_t, fill=hex_rgb(PALETA_RRSS["texto"]))
        dy = y + 74
        for ln in wrap_pil(draw, desc, f_card_d, uw - 144):
            draw.text((m + 114, dy), ln, font=f_card_d, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
            dy += 34
        y += ch + 22

    # Franja metricas limpias
    draw.rounded_rectangle([m, y + 10, m + uw, y + 84], radius=14, fill=hex_rgb(PALETA_RRSS["naranja"]))
    draw.text((m + 32, y + 32), "7 paradas con audioguía  ·  4,6 km estimados  ·  Chile Cultura", font=f_badge, fill=hex_rgb(PALETA_RRSS["texto"]))
    p2 = KIT_DIR / "IG_Carrusel_Rutas_02_Borde_Costero.png"
    img.save(p2, "PNG", optimize=True)
    salidas.append(p2)

    # --- Slide 03: Naturaleza Maipo y Ojos de Mar ---
    img, draw = crear_base_carrusel(PALETA_RRSS["cian"], "CIRCUITO 02 · NATURALEZA Y HUMEDAL COSTERO", "03 / 04", rutas_fuentes)
    y = 172
    for ln in wrap_pil(draw, "Desembocadura Río Maipo y Ojos de Mar", f_h1_sm, uw):
        draw.text((m, y), ln, font=f_h1_sm, fill=hex_rgb(PALETA_RRSS["texto"]))
        y += 66
    y += 12
    for ln in wrap_pil(draw, "Donde el río abraza el mar: santuario de aves migratorias, lagunas costeras y pesca tradicional.", f_sub, uw):
        draw.text((m, y), ln, font=f_sub, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
        y += 44

    y += 32
    hitos_maipo = [
        ("01", "Más de 190 especies de aves", "Sitio IBA clave para garzas, playeros, cisnes y aves migratorias en Chile central."),
        ("02", "Tradición pesquera viva", "Relatos de la pesca artesanal del chinchorro y la convivencia entre río y océano."),
        ("03", "Lagunas Ojos de Mar", "Espejos de agua costeros con leyendas locales y recorrido por senderos habilitados."),
    ]
    for num, tit, desc in hitos_maipo:
        ch = 166
        draw.rounded_rectangle([m, y, m + uw, y + ch], radius=18, fill=hex_rgb(PALETA_RRSS["fondo"]), outline=hex_rgb(PALETA_RRSS["borde"]), width=2)
        draw.rounded_rectangle([m + 28, y + 28, m + 92, y + 80], radius=12, fill=hex_rgb(PALETA_RRSS["cian"]))
        nb = draw.textbbox((0, 0), num, font=f_num)
        draw.text((m + 60 - (nb[2] - nb[0]) / 2 - nb[0], y + 54 - (nb[3] - nb[1]) / 2 - nb[1]), num, font=f_num, fill=hex_rgb(PALETA_RRSS["texto"]))
        draw.text((m + 114, y + 30), tit, font=f_card_t, fill=hex_rgb(PALETA_RRSS["texto"]))
        dy = y + 74
        for ln in wrap_pil(draw, desc, f_card_d, uw - 144):
            draw.text((m + 114, dy), ln, font=f_card_d, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
            dy += 34
        y += ch + 22

    draw.rounded_rectangle([m, y + 10, m + uw, y + 84], radius=14, fill=hex_rgb(PALETA_RRSS["cian"]))
    draw.text((m + 32, y + 32), "6 paradas con audioguía  ·  3,8 km planos  ·  Cuida las aves", font=f_badge, fill=hex_rgb(PALETA_RRSS["texto"]))
    p3 = KIT_DIR / "IG_Carrusel_Rutas_03_Naturaleza_Maipo.png"
    img.save(p3, "PNG", optimize=True)
    salidas.append(p3)

    # --- Slide 04: Lo Gallardo + Alianzas + QR funcional ---
    img, draw = crear_base_carrusel(PALETA_RRSS["rosa"], "CIRCUITO 03 · PATRIMONIO RURAL Y SABORES", "04 / 04", rutas_fuentes)
    y = 172
    for ln in wrap_pil(draw, "Lo Gallardo: patrimonio, amasanderías y leyendas", f_h1_sm, uw):
        draw.text((m, y), ln, font=f_h1_sm, fill=hex_rgb(PALETA_RRSS["texto"]))
        y += 66
    y += 10
    for ln in wrap_pil(draw, "Oficio cantero, pan amasado en horno de barro, Puente Viejo y desvío cultural 3b.", f_sub, uw):
        draw.text((m, y), ln, font=f_sub, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
        y += 44

    # Alianzas organicas (Chile Cultura + Enoturismo Chile)
    y += 26
    al_w = (uw - 24) // 2
    draw.rounded_rectangle([m, y, m + al_w, y + 114], radius=16, fill=hex_rgb(PALETA_RRSS["rosa"]))
    draw.text((m + 24, y + 22), "Chile Cultura", font=f_card_t, fill=hex_rgb(PALETA_RRSS["texto"]))
    draw.text((m + 24, y + 62), "Difusión cultural y patrimonio", font=f_card_d, fill=hex_rgb(PALETA_RRSS["texto"]))

    ax2 = m + al_w + 24
    draw.rounded_rectangle([ax2, y, ax2 + al_w, y + 114], radius=16, fill=hex_rgb(PALETA_RRSS["oliva"]))
    draw.text((ax2 + 24, y + 22), "Enoturismo Chile", font=f_card_t, fill=hex_rgb(PALETA_RRSS["texto"]))
    draw.text((ax2 + 24, y + 62), "Gastronomía y tradición rural", font=f_card_d, fill=hex_rgb(PALETA_RRSS["texto"]))

    # Tarjeta QR funcional hacia <base-url>/rutas.html
    y += 148
    qcard_h = 376
    draw.rounded_rectangle([m, y, m + uw, y + qcard_h], radius=22, fill=hex_rgb(PALETA_RRSS["fondo"]), outline=hex_rgb(PALETA_RRSS["borde"]), width=2)
    draw.rounded_rectangle([m, y, m + 16, y + qcard_h], radius=8, fill=hex_rgb(PALETA_RRSS["rosa"]))
    draw.rectangle([m + 8, y, m + 16, y + qcard_h], fill=hex_rgb(PALETA_RRSS["rosa"]))

    qx = m + uw - 324 - 28
    qy = y + (qcard_h - 324) // 2
    draw.rounded_rectangle([qx - 8, qy - 8, qx + 332, qy + 332], radius=16, fill=hex_rgb(PALETA_RRSS["blanco"]), outline=hex_rgb(PALETA_RRSS["texto"]), width=3)
    img.paste(qr_rut_img.resize((324, 324), Image.Resampling.NEAREST), (qx, qy))

    tx = m + 42
    tw_qr = qx - tx - 32
    ty = y + 40
    for ln in wrap_pil(draw, "Escanea y abre las 5 rutas audioguiadas", f_card_t, tw_qr):
        draw.text((tx, ty), ln, font=f_card_t, fill=hex_rgb(PALETA_RRSS["texto"]))
        ty += 38
    ty += 12
    for ln in wrap_pil(draw, "Guarda cualquier ruta en tu celular para escuchar los relatos sin señal móvil.", f_card_d, tw_qr):
        draw.text((tx, ty), ln, font=f_card_d, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
        ty += 34
    ty += 18
    for ln in wrap_pil(draw, url_rutas, f_url, tw_qr):
        draw.text((tx, ty), ln, font=f_url, fill=hex_rgb(PALETA_RRSS["texto"]))
        ty += 28

    p4 = KIT_DIR / "IG_Carrusel_Rutas_04_Lo_Gallardo_QR.png"
    img.save(p4, "PNG", optimize=True)
    salidas.append(p4)
    return salidas


# ================= 3. STORY VERTICAL 9:16 (1080x1920 px, ZONAS SEGURAS IG) =================
def generar_story_ig(url_catalogo: str, qr_cat_img: Image.Image, rutas_fuentes: dict[str, str], n_prest: int, n_rutas: int) -> Path:
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), hex_rgb(PALETA_RRSS["blanco"]))
    draw = ImageDraw.Draw(img)

    # Franja territorial superior e inferior sutiles (fuera del area interactiva)
    dibujar_franja_rrss(draw, 0, 0, W, 20)
    dibujar_franja_rrss(draw, 0, H - 20, W, 20)

    m = 80
    uw = W - 2 * m
    # Zonas seguras Instagram: contenido principal estricto entre y=270 y y=1620
    f_kick = ImageFont.truetype(rutas_fuentes["bold"], 26)
    f_h1 = ImageFont.truetype(rutas_fuentes["black"], 68)
    f_sub = ImageFont.truetype(rutas_fuentes["light"], 34)
    f_big = ImageFont.truetype(rutas_fuentes["black"], 62)
    f_stat = ImageFont.truetype(rutas_fuentes["bold"], 26)
    f_stat_d = ImageFont.truetype(rutas_fuentes["regular"], 22)
    f_cta = ImageFont.truetype(rutas_fuentes["black"], 32)
    f_url = ImageFont.truetype(rutas_fuentes["bold"], 22)
    f_pie = ImageFont.truetype(rutas_fuentes["light"], 24)

    y = 276
    kicker = "TEMPORADA ESTIVAL 2026-2027 · SAN ANTONIO"
    kw = int(draw.textlength(kicker, font=f_kick)) + 44
    draw.rounded_rectangle([m, y, m + kw, y + 54], radius=12, fill=hex_rgb(PALETA_RRSS["oliva"]))
    draw.text((m + 22, y + 11), kicker, font=f_kick, fill=hex_rgb(PALETA_RRSS["texto"]))

    y += 86
    for ln in wrap_pil(draw, "Tu guía digital del litoral en un escaneo", f_h1, uw):
        draw.text((m, y), ln, font=f_h1, fill=hex_rgb(PALETA_RRSS["texto"]))
        y += 80

    y += 16
    for ln in wrap_pil(draw, "Herencia costera y memoria del litoral. Explora servicios verificados y paseos audioguiados.", f_sub, uw):
        draw.text((m, y), ln, font=f_sub, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
        y += 46

    # Dos tarjetas de cifras (tabular-nums)
    y += 42
    cw = (uw - 24) // 2
    ch = 216
    tarjetas = [
        (m, PALETA_RRSS["naranja"], str(n_prest), "Prestadores autorizados", "Gastronomía, alojamiento y oficios"),
        (m + cw + 24, PALETA_RRSS["cian"], str(n_rutas), "Rutas audioguiadas", "Mapa GPS, 3 idiomas y modo offline"),
    ]
    for tx, col, cifra, tit, sub in tarjetas:
        draw.rounded_rectangle([tx, y, tx + cw, y + ch], radius=20, fill=hex_rgb(PALETA_RRSS["fondo"]), outline=hex_rgb(PALETA_RRSS["borde"]), width=2)
        draw.rounded_rectangle([tx, y, tx + cw, y + 16], radius=12, fill=hex_rgb(col))
        draw.rectangle([tx, y + 8, tx + cw, y + 16], fill=hex_rgb(col))
        draw.text((tx + 28, y + 32), cifra, font=f_big, fill=hex_rgb(PALETA_RRSS["texto"]))
        draw.text((tx + 28, y + 112), tit, font=f_stat, fill=hex_rgb(PALETA_RRSS["texto"]))
        dy = y + 148
        for ln in wrap_pil(draw, sub, f_stat_d, cw - 52):
            draw.text((tx + 28, dy), ln, font=f_stat_d, fill=hex_rgb(PALETA_RRSS["texto_sec"]))
            dy += 28

    # Tarjeta QR centrada y escaneable dentro de la zona segura (termina <= 1600)
    y += ch + 44
    qbox_h = 560
    draw.rounded_rectangle([m, y, m + uw, y + qbox_h], radius=24, fill=hex_rgb(PALETA_RRSS["fondo"]), outline=hex_rgb(PALETA_RRSS["borde"]), width=2)
    draw.rounded_rectangle([m, y, m + uw, y + 14], radius=10, fill=hex_rgb(PALETA_RRSS["rosa"]))
    draw.rectangle([m, y + 7, m + uw, y + 14], fill=hex_rgb(PALETA_RRSS["rosa"]))

    qr_sz = 344
    qx = (W - qr_sz) // 2
    qy = y + 40
    draw.rounded_rectangle([qx - 10, qy - 10, qx + qr_sz + 10, qy + qr_sz + 10], radius=18, fill=hex_rgb(PALETA_RRSS["blanco"]), outline=hex_rgb(PALETA_RRSS["texto"]), width=3)
    img.paste(qr_cat_img.resize((qr_sz, qr_sz), Image.Resampling.NEAREST), (qx, qy))

    cta = "Escanea para abrir el Catálogo Digital"
    cb = draw.textbbox((0, 0), cta, font=f_cta)
    draw.text((W / 2 - (cb[2] - cb[0]) / 2, qy + qr_sz + 32), cta, font=f_cta, fill=hex_rgb(PALETA_RRSS["texto"]))

    ub = draw.textbbox((0, 0), url_catalogo, font=f_url)
    draw.text((W / 2 - (ub[2] - ub[0]) / 2, qy + qr_sz + 82), url_catalogo, font=f_url, fill=hex_rgb(PALETA_RRSS["texto_sec"]))

    al = "Oficina de Turismo San Antonio  ·  Enoturismo Chile  ·  Chile Cultura"
    ab = draw.textbbox((0, 0), al, font=f_pie)
    draw.text((W / 2 - (ab[2] - ab[0]) / 2, qy + qr_sz + 122), al, font=f_pie, fill=hex_rgb(PALETA_RRSS["texto_sec"]))

    out = KIT_DIR / "IG_Story_Temporada_2026_2027.png"
    img.save(out, "PNG", optimize=True)
    return out


# ================= 4. TEXTOS SUGERIDOS PARA RRSS =================
def generar_copy_md(url_catalogo: str, url_rutas: str, n_prest: int, n_rutas: int) -> Path:
    contenido = f"""# Copys Sugeridos para Redes Sociales · Turismo San Antonio (2026-2027)

Textos listos para copiar y pegar junto a las piezas gráficas generadas en `salidas/kit_difusion/`.
Enfoque editorial: **Herencia costera y memoria del litoral**.

> **Nota de calendario editorial:** alterna siempre el atractivo entre publicaciones consecutivas (no subir dos posteos seguidos sobre el mismo lugar o producto).

---

## 1. Carrusel Instagram 4:5 — Lanzamiento Rutas Audioguiadas 2026-2027

**Piezas:** `IG_Carrusel_Rutas_01_Portada.png` a `IG_Carrusel_Rutas_04_Lo_Gallardo_QR.png`

**Copy sugerido:**
> Recorre San Antonio a tu ritmo con las nuevas Rutas Audioguiadas 2026-2027.
>
> Desde el borde costero del Paseo Bellamar, la Ex Estación y Punta Panul hasta el humedal de la Desembocadura del Río Maipo, Ojos de Mar y las tradiciones rurales de Lo Gallardo, ya puedes caminar {n_rutas} circuitos peatonales directo desde tu celular.
>
> - Mapa interactivo con paradas numeradas y relatos en audio.
> - Disponible en español, inglés y portugués.
> - Botón "Guardar ruta sin señal" para escuchar los audios en zonas con baja cobertura.
>
> En alianza con Chile Cultura y Enoturismo Chile, ponemos en valor la herencia costera y la memoria del litoral para residentes y visitantes.
>
> Abre las rutas gratis aquí: {url_rutas}
>
> #TurismoSanAntonio #SanAntonioChile #LitoralCentral #RutasAudioguiadas #HerenciaCostera #ChileCultura #EnoturismoChile

**Texto alternativo accesible (Alt text):**
- Lámina 1: Portada de las Rutas Audioguiadas 2026-2027 de la Oficina de Turismo de San Antonio, disponibles en celular, en varios idiomas y en modo sin señal.
- Lámina 2: Circuito Borde Costero destacando Paseo Bellamar, Ex Estación y Faro Punta Panul.
- Lámina 3: Circuito Desembocadura Río Maipo y Ojos de Mar, sitio de observación de más de 190 especies de aves y pesca del chinchorro.
- Lámina 4: Circuito Lo Gallardo con patrimonio rural, amasanderías y leyendas, alianzas Chile Cultura y Enoturismo Chile, y código QR hacia las rutas.

---

## 2. Story Vertical 9:16 — Temporada Estival 2026-2027

**Pieza:** `IG_Story_Temporada_2026_2027.png`

**Sticker de enlace sugerido:**
- URL: `{url_catalogo}`
- Texto del sticker: `Abrir Catálogo Digital`

**Texto breve de acompañamiento (opcional):**
> Planifica tu visita a San Antonio esta temporada 2026-2027: {n_prest} prestadores turísticos verificados y {n_rutas} rutas audioguiadas en un solo lugar. @desarrolloturistico.sanantonio

---

## 3. Mensaje breve para difusión con prestadores locales (WhatsApp / Correo)

> Hola, compartimos la nueva Guía Digital 2026-2027 de la Oficina de Turismo de San Antonio. Reúne el Catálogo de Servicios Turísticos verificados ({url_catalogo}) y las {n_rutas} Rutas Audioguiadas gratuitas ({url_rutas}), con opción de uso sin señal para turistas y cruceristas. Puedes imprimir el afiche QR adjunto o compartir el enlace con tus clientes.
"""
    out = KIT_DIR / "COPY_RRSS_2026_2027.md"
    out.write_text(contenido, encoding="utf-8")
    return out


# ================= AUDITORIA AUTOMATICA =================
def verificar_kit(pdf_path: Path, md_path: Path):
    todas_paletas = " ".join(list(PALETA_INST.values()) + list(PALETA_RRSS.values())).upper()
    assert "#87BC70" not in todas_paletas, "Error: color prohibido #87BC70 detectado."
    from pypdf import PdfReader

    reader = PdfReader(str(pdf_path))
    txt_pdf = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert not re.findall(r"\b\d{1,2}\.\d{3}\.\d{3}-[0-9Kk]\b", txt_pdf), "Error: posible RUT en afiche PDF."
    emojis_pdf = re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", txt_pdf)
    assert len(emojis_pdf) == 0, f"Error unslop: emojis en PDF: {set(emojis_pdf)}"
    n_links = sum(
        1 for p in reader.pages for a in (p.get("/Annots") or [])
        if a.get_object().get("/Subtype") == "/Link"
    )
    assert n_links >= 2, f"Se esperaban al menos 2 enlaces clicables en afiche PDF, encontrados {n_links}."

    txt_md = md_path.read_text(encoding="utf-8")
    assert not re.findall(r"\b\d{1,2}\.\d{3}\.\d{3}-[0-9Kk]\b", txt_md), "Error: posible RUT en COPY_RRSS."
    print(f"[VERIFICADO] Kit auditado: 0 fugas de RUT, 0 emojis en afiche, 0 uso de #87BC70, {n_links} enlaces PDF activos.")


def main():
    parser = argparse.ArgumentParser(description="Genera el Kit de Difusión 2026-2027 de Turismo San Antonio.")
    parser.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"URL base del sitio publicado sin slash final (por defecto: {DEFAULT_BASE_URL})",
    )
    args = parser.parse_args()
    base_url = normalizar_base_url(args.base_url)
    url_catalogo = f"{base_url}/index.html"
    url_rutas = f"{base_url}/rutas.html"

    KIT_DIR.mkdir(parents=True, exist_ok=True)
    rutas_fuentes = localizar_fuentes()
    fuentes_pdf = registrar_fuentes_pdf(rutas_fuentes)
    n_prest, n_rutas = leer_metricas_reales()

    # 1. QRs individuales 1200x1200 px (Error Correction H)
    qr_cat_img = crear_qr_pil(url_catalogo, 1200, quiet_modules=4)
    qr_rut_img = crear_qr_pil(url_rutas, 1200, quiet_modules=4)
    qr_cat_path = KIT_DIR / "QR_Catalogo_Servicios.png"
    qr_rut_path = KIT_DIR / "QR_Rutas_Audioguiadas.png"
    qr_cat_img.save(qr_cat_path, "PNG", optimize=True)
    qr_rut_img.save(qr_rut_path, "PNG", optimize=True)

    # 2. Afiche QR A4 ES/EN (PDF vectorial + PNG 300 DPI)
    pdf_path = generar_afiche_pdf(url_catalogo, url_rutas, qr_cat_path, qr_rut_path, fuentes_pdf, n_prest, n_rutas)
    png_afiche = generar_afiche_png_300dpi(url_catalogo, url_rutas, qr_cat_img, qr_rut_img, rutas_fuentes, n_prest, n_rutas)

    # 3. Carrusel Instagram 4:5 (4 laminas)
    carrusel_paths = generar_carrusel_ig(url_rutas, qr_rut_img, rutas_fuentes, n_rutas)

    # 4. Story Vertical 9:16
    story_path = generar_story_ig(url_catalogo, qr_cat_img, rutas_fuentes, n_prest, n_rutas)

    # 5. Copys sugeridos RRSS
    copy_path = generar_copy_md(url_catalogo, url_rutas, n_prest, n_rutas)

    verificar_kit(pdf_path, copy_path)
    print(f"Kit de difusión generado en -> {KIT_DIR}")
    print(f"  - Base URL  : {base_url}")
    print(f"  - QRs H     : {qr_cat_path.name}, {qr_rut_path.name}")
    print(f"  - Afiche A4 : {pdf_path.name}, {png_afiche.name}")
    print(f"  - Carrusel  : {', '.join(p.name for p in carrusel_paths)}")
    print(f"  - Story     : {story_path.name}")
    print(f"  - Copys     : {copy_path.name}")


if __name__ == "__main__":
    main()
