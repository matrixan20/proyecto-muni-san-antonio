"""Generador idempotente de iconos PWA oficiales para Turismo San Antonio (2026-2027).

Genera en web/icons/:
  - icon-192.png (192x192)
  - icon-512.png (512x512)
  - icon-maskable-512.png (512x512, zona segura amplia para mascaras Android)
  - apple-touch-icon.png (180x180 para iOS)

Identidad visual oficial: Azul Institucional (#4C67A7), Cian (#16B7CB),
Amarillo Institucional (#FEEE00), Blanco (#FEFEFE) y tipografia Montserrat Black.
"""

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
ICONS_DIR = BASE_DIR / "web" / "icons"
FUENTE_BLACK = BASE_DIR / "fuentes" / "Montserrat-Black.ttf"

AZUL_INST = (0x4C, 0x67, 0xA7)
CIAN = (0x16, 0xB7, 0xCB)
AMARILLO_INST = (0xFE, 0xEE, 0x00)
BLANCO = (0xFE, 0xFE, 0xFE)


def renderizar_icono(tam: int, maskable: bool = False) -> Image.Image:
    # Supersampling 4x para bordes y tipografia nitidos en cualquier tamano
    escala = 4
    s = tam * escala
    img = Image.new("RGB", (s, s), AZUL_INST)
    draw = ImageDraw.Draw(img)

    # Factor de zona segura: 0.62 en maskable (margen ~19% por lado), 0.78 en icono estandar
    zona = 0.60 if maskable else 0.76
    cx, cy = s / 2.0, s / 2.0

    # Arco geometrico costero sutil en la parte superior del monograma (Cian)
    radio_marco = s * (zona * 0.48)
    grosor_marco = max(4, int(s * (0.018 if maskable else 0.022)))
    if not maskable:
        draw.rounded_rectangle(
            [
                int(s * 0.07),
                int(s * 0.07),
                int(s * 0.93),
                int(s * 0.93),
            ],
            radius=int(s * 0.14),
            outline=CIAN,
            width=grosor_marco,
        )

    # Monograma "SA" en Montserrat Black
    tam_fuente = int(s * (0.31 if maskable else 0.40))
    font = ImageFont.truetype(str(FUENTE_BLACK), tam_fuente)
    texto = "SA"
    bbox = draw.textbbox((0, 0), texto, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = cx - tw / 2.0 - bbox[0]
    ty = cy - th / 2.0 - bbox[1] - s * (0.055 if maskable else 0.065)
    draw.text((tx, ty), texto, font=font, fill=BLANCO)

    # Motivo geometrico costero minimalista bajo "SA": barra Amarillo + barra Cian
    ancho_barra = s * (0.34 if maskable else 0.46)
    alto_barra = max(6, int(s * (0.036 if maskable else 0.044)))
    y_barra = ty + bbox[3] + s * (0.055 if maskable else 0.065)
    x0 = cx - ancho_barra / 2.0
    x_mid = x0 + ancho_barra * 0.56
    gap = s * 0.018
    radio_b = alto_barra // 2

    draw.rounded_rectangle(
        [int(x0), int(y_barra), int(x_mid - gap / 2), int(y_barra + alto_barra)],
        radius=radio_b,
        fill=AMARILLO_INST,
    )
    draw.rounded_rectangle(
        [int(x_mid + gap / 2), int(y_barra), int(x0 + ancho_barra), int(y_barra + alto_barra)],
        radius=radio_b,
        fill=CIAN,
    )

    return img.resize((tam, tam), Image.Resampling.LANCZOS)


def main():
    if not FUENTE_BLACK.exists():
        raise FileNotFoundError(f"Falta fuente oficial Montserrat Black en {FUENTE_BLACK}")

    ICONS_DIR.mkdir(parents=True, exist_ok=True)
    especificaciones = [
        ("icon-192.png", 192, False),
        ("icon-512.png", 512, False),
        ("icon-maskable-512.png", 512, True),
        ("apple-touch-icon.png", 180, False),
    ]
    for nombre, tam, maskable in especificaciones:
        out = ICONS_DIR / nombre
        img = renderizar_icono(tam, maskable=maskable)
        img.save(out, "PNG", optimize=True)
        print(f"Listo -> {out} ({tam}x{tam}, maskable={maskable})")


if __name__ == "__main__":
    main()
