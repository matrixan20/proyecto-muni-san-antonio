import asyncio
import json
import subprocess
import sys
from pathlib import Path

import edge_tts
from PIL import Image, ImageDraw, ImageFont

# Reutilizar la fuente unica de pasos, textos, paletas y laminas anotadas
sys.path.insert(0, str(Path(__file__).resolve().parent))
import generar_manual_pdf as manual

BASE_DIR = manual.BASE_DIR
VIDEO_TMP_DIR = manual.CAPTURAS_DIR / "video_tmp"
ARCHIVO_VIDEO_SALIDA = BASE_DIR / "salidas" / "Tutorial_Equipo_Turismo_San_Antonio_2026_2027.mp4"

VOZ_ES_CL = "es-CL-CatalinaNeural"
PAUSA_ESCENA_SEG = 0.6
VIDEO_W, VIDEO_H = 1280, 720
PALETA = manual.PALETA


def hex_rgb(hx):
    hx = hx.lstrip("#")
    return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16))


def cargar_fuentes_pil(rutas):
    return {
        "black_46": ImageFont.truetype(rutas["black"], 46),
        "black_34": ImageFont.truetype(rutas["black"], 34),
        "black_26": ImageFont.truetype(rutas["black"], 26),
        "black_22": ImageFont.truetype(rutas["black"], 22),
        "bold_22": ImageFont.truetype(rutas["bold"], 22),
        "bold_20": ImageFont.truetype(rutas["bold"], 20),
        "bold_18": ImageFont.truetype(rutas["bold"], 18),
        "reg_20": ImageFont.truetype(rutas["regular"], 20),
        "reg_18": ImageFont.truetype(rutas["regular"], 18),
        "reg_16": ImageFont.truetype(rutas["regular"], 16),
        "light_24": ImageFont.truetype(rutas["light"], 24),
        "light_20": ImageFont.truetype(rutas["light"], 20),
    }


def wrap_pil(draw, texto, font, max_w):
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


def dibujar_franja(draw, x, y, w, h=6):
    cols = [PALETA["naranja"], PALETA["cian"], PALETA["rosa"], PALETA["oliva"]]
    tramo = w / 4.0
    for i, col in enumerate(cols):
        draw.rectangle([int(x + i * tramo), y, int(x + (i + 1) * tramo) + 1, y + h], fill=hex_rgb(col))


def dibujar_barra_inferior(draw, fuentes, titulo, num_escena, total_escenas):
    bar_h = 56
    y0 = VIDEO_H - bar_h
    dibujar_franja(draw, 0, y0 - 4, VIDEO_W, 4)
    draw.rectangle([0, y0, VIDEO_W, VIDEO_H], fill=hex_rgb(PALETA["azul_inst"]))

    draw.text((28, y0 + 16), titulo, font=fuentes["bold_20"], fill=hex_rgb(PALETA["blanco"]))

    badge_txt = f"Paso {num_escena} de {total_escenas}"
    bw = int(draw.textlength(badge_txt, font=fuentes["bold_18"])) + 28
    bx = VIDEO_W - 28 - bw
    draw.rounded_rectangle([bx, y0 + 12, bx + bw, y0 + 44], radius=8, fill=hex_rgb(PALETA["amarillo_inst"]))
    draw.text((bx + 14, y0 + 17), badge_txt, font=fuentes["bold_18"], fill=hex_rgb(PALETA["texto"]))


def render_slide_portada(fuentes, out_path, num_escena, total_escenas):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), hex_rgb(PALETA["azul_inst"]))
    draw = ImageDraw.Draw(img)

    # Banda superior territorial
    dibujar_franja(draw, 0, 0, VIDEO_W, 10)

    draw.text((80, 120), manual.GUIA_METADATA["kicker"], font=fuentes["bold_18"], fill=hex_rgb(PALETA["amarillo_inst"]))
    draw.text((80, 170), "Tutorial de Operación", font=fuentes["black_46"], fill=hex_rgb(PALETA["blanco"]))
    draw.text((80, 232), "Catálogo y Rutas Audioguiadas", font=fuentes["black_46"], fill=hex_rgb(PALETA["blanco"]))

    y = 315
    for ln in wrap_pil(draw, manual.GUIA_METADATA["subtitulo"], fuentes["light_24"], VIDEO_W - 180):
        draw.text((80, y), ln, font=fuentes["light_24"], fill=hex_rgb("#E8EFFC"))
        y += 36

    # Tarjeta limpia de contenido del video
    card_y = 435
    draw.rounded_rectangle([80, card_y, VIDEO_W - 80, card_y + 150], radius=14, fill=hex_rgb(PALETA["blanco"]))
    draw.text((112, card_y + 22), "En este video aprenderás:", font=fuentes["black_22"], fill=hex_rgb(PALETA["azul_inst"]))
    items = [
        ("1", PALETA["naranja"], "Actualizar el catálogo desde Excel con ACTUALIZAR_CATALOGO.bat"),
        ("2", PALETA["cian"], "Editar circuitos, usar Trazo libre y crear nuevas rutas desde el navegador"),
        ("3", PALETA["oliva"], "Publicar con PUBLICAR_WEB.bat, usar Modo demo y cuidar la privacidad (Ley 21.719)"),
    ]
    iy = card_y + 58
    for num, col, txt in items:
        draw.ellipse([112, iy, 136, iy + 24], fill=hex_rgb(col))
        draw.text((119, iy + 2), num, font=fuentes["bold_18"], fill=hex_rgb(PALETA["texto"]))
        draw.text((150, iy + 2), txt, font=fuentes["reg_18"], fill=hex_rgb(PALETA["texto"]))
        iy += 28

    draw.text((80, 616), f"{manual.GUIA_METADATA['concepto']}  ·  Temporada 2026-2027", font=fuentes["bold_18"], fill=hex_rgb("#DDE6F7"))
    dibujar_barra_inferior(draw, fuentes, "Oficina de Turismo · San Antonio 2026-2027", num_escena, total_escenas)
    img.save(out_path, "PNG", optimize=True)


def render_slide_flujo(fuentes, flujo, out_path, num_escena, total_escenas):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), hex_rgb(PALETA["fondo"]))
    draw = ImageDraw.Draw(img)

    # Cabecera limpia
    draw.rectangle([0, 0, VIDEO_W, 86], fill=hex_rgb(PALETA["azul_inst"]))
    dibujar_franja(draw, 0, 86, VIDEO_W, 6)
    draw.text((56, 26), flujo["titulo"], font=fuentes["black_34"], fill=hex_rgb(PALETA["blanco"]))

    draw.text((56, 118), flujo["subtitulo"], font=fuentes["light_20"], fill=hex_rgb(PALETA["texto_sec"]))

    # 4 cajas con flechas
    margin_x = 56
    gap = 34
    n = len(flujo["pasos"])
    box_w = int((VIDEO_W - 2 * margin_x - gap * (n - 1)) / n)
    box_y0, box_y1 = 186, 565

    for idx, paso in enumerate(flujo["pasos"]):
        bx0 = margin_x + idx * (box_w + gap)
        bx1 = bx0 + box_w
        draw.rounded_rectangle(
            [bx0, box_y0, bx1, box_y1],
            radius=14,
            fill=hex_rgb(PALETA["blanco"]),
            outline=hex_rgb(PALETA["borde"]),
            width=2,
        )
        draw.rounded_rectangle([bx0, box_y0, bx1, box_y0 + 18], radius=14, fill=hex_rgb(paso["color"]))
        draw.rectangle([bx0, box_y0 + 10, bx1, box_y0 + 18], fill=hex_rgb(paso["color"]))

        cx, cy = bx0 + 42, box_y0 + 62
        r = 24
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=hex_rgb(paso["color"]))
        bbox = draw.textbbox((0, 0), paso["num"], font=fuentes["black_26"])
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text((cx - tw / 2 - bbox[0], cy - th / 2 - bbox[1]), paso["num"], font=fuentes["black_26"], fill=hex_rgb(paso["color_txt"]))

        ty = box_y0 + 108
        for ln in wrap_pil(draw, paso["titulo"], fuentes["black_22"], box_w - 36):
            draw.text((bx0 + 18, ty), ln, font=fuentes["black_22"], fill=hex_rgb(PALETA["texto"]))
            ty += 28

        dy = ty + 14
        for ln in wrap_pil(draw, paso["detalle"], fuentes["reg_18"], box_w - 36):
            draw.text((bx0 + 18, dy), ln, font=fuentes["reg_18"], fill=hex_rgb(PALETA["texto_sec"]))
            dy += 25

        if idx < n - 1:
            ay = (box_y0 + box_y1) // 2
            ax1 = bx1 + 5
            ax2 = bx1 + gap - 6
            draw.line([(ax1, ay), (ax2 - 12, ay)], fill=hex_rgb(PALETA["azul_inst"]), width=5)
            draw.polygon([(ax2, ay), (ax2 - 14, ay - 9), (ax2 - 14, ay + 9)], fill=hex_rgb(PALETA["azul_inst"]))

    dibujar_barra_inferior(draw, fuentes, flujo["titulo"], num_escena, total_escenas)
    img.save(out_path, "PNG", optimize=True)


def render_slide_captura(fuentes, lamina, img_anotada_path, out_path, num_escena, total_escenas):
    canvas_img = Image.new("RGB", (VIDEO_W, VIDEO_H), hex_rgb(PALETA["fondo"]))
    draw = ImageDraw.Draw(canvas_img)

    # Ajustar captura anotada sobre la zona superior dejando intacta la barra editorial inferior (60px)
    zona_h = VIDEO_H - 60
    src = Image.open(img_anotada_path).convert("RGB")
    ratio = min((VIDEO_W - 24) / src.width, (zona_h - 16) / src.height)
    nw, nh = int(src.width * ratio), int(src.height * ratio)
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    ox = (VIDEO_W - nw) // 2
    oy = (zona_h - nh) // 2

    draw.rounded_rectangle(
        [ox - 4, oy - 4, ox + nw + 4, oy + nh + 4],
        radius=10,
        fill=hex_rgb(PALETA["blanco"]),
        outline=hex_rgb(PALETA["borde"]),
        width=2,
    )
    canvas_img.paste(resized, (ox, oy))

    dibujar_barra_inferior(draw, fuentes, lamina.get("titulo_video", lamina["titulo"]), num_escena, total_escenas)
    canvas_img.save(out_path, "PNG", optimize=True)


def render_slide_privacidad(fuentes, out_path, num_escena, total_escenas):
    img = Image.new("RGB", (VIDEO_W, VIDEO_H), hex_rgb(PALETA["fondo"]))
    draw = ImageDraw.Draw(img)

    draw.rectangle([0, 0, VIDEO_W, 86], fill=hex_rgb(PALETA["azul_inst"]))
    dibujar_franja(draw, 0, 86, VIDEO_W, 6)
    draw.text((56, 26), "Privacidad Obligatoria · Ley 21.719", font=fuentes["black_34"], fill=hex_rgb(PALETA["blanco"]))

    # Recuadro principal destacado
    bx0, by0, bx1, by1 = 64, 134, VIDEO_W - 64, 560
    draw.rounded_rectangle(
        [bx0, by0, bx1, by1],
        radius=16,
        fill=hex_rgb(PALETA["alerta_bg"]),
        outline=hex_rgb(PALETA["naranja"]),
        width=4,
    )
    draw.rectangle([bx0, by0, bx0 + 18, by1], fill=hex_rgb(PALETA["azul_inst"]))

    draw.text((bx0 + 42, by0 + 28), "REGLAS NO NEGOCIABLES ANTES DE PUBLICAR", font=fuentes["black_26"], fill=hex_rgb(PALETA["alerta_txt"]))

    ry = by0 + 88
    for idx, regla in enumerate(manual.REGLAS_PRIVACIDAD, start=1):
        cx, cy = bx0 + 58, ry + 14
        draw.ellipse([cx - 18, cy - 18, cx + 18, cy + 18], fill=hex_rgb(PALETA["azul_inst"]))
        draw.text((cx - 6, cy - 12), str(idx), font=fuentes["bold_20"], fill=hex_rgb(PALETA["blanco"]))
        ty = ry
        for ln in wrap_pil(draw, regla, fuentes["reg_20"], (bx1 - bx0) - 125):
            draw.text((bx0 + 92, ty), ln, font=fuentes["reg_20"], fill=hex_rgb(PALETA["texto"]))
            ty += 28
        ry = ty + 24

    draw.text(
        (64, 592),
        "Ante cualquier duda, consulta el botón Ayuda en el editor o revisa Manual_Equipo_Turismo_San_Antonio_2026_2027.pdf.",
        font=fuentes["bold_18"],
        fill=hex_rgb(PALETA["texto_sec"]),
    )

    dibujar_barra_inferior(draw, fuentes, "Privacidad y Cierre · Oficina de Turismo San Antonio", num_escena, total_escenas)
    img.save(out_path, "PNG", optimize=True)


async def sintetizar_narraciones(escenas):
    for esc in escenas:
        mp3_path = VIDEO_TMP_DIR / f"{esc['id']}.mp3"
        comm = edge_tts.Communicate(esc["guion"], VOZ_ES_CL)
        await comm.save(str(mp3_path))
        esc["mp3"] = mp3_path


def duracion_media_seg(ruta_media):
    res = subprocess.run(
        [
            "ffprobe",
            "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(ruta_media),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return float(res.stdout.strip())


def ensamblar_video(escenas):
    segmentos = []
    for esc in escenas:
        dur_audio = duracion_media_seg(esc["mp3"])
        dur_total = dur_audio + PAUSA_ESCENA_SEG
        seg_mp4 = VIDEO_TMP_DIR / f"{esc['id']}.mp4"
        cmd = [
            "ffmpeg", "-y", "-v", "error",
            "-loop", "1", "-framerate", "30", "-i", str(esc["png"]),
            "-i", str(esc["mp3"]),
            "-filter_complex", f"[1:a]apad=pad_dur={PAUSA_ESCENA_SEG},aresample=44100[a]",
            "-map", "0:v", "-map", "[a]",
            "-t", f"{dur_total:.3f}",
            "-c:v", "libx264", "-tune", "stillimage", "-preset", "medium", "-crf", "24",
            "-pix_fmt", "yuv420p", "-r", "30",
            "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-ar", "44100",
            str(seg_mp4),
        ]
        subprocess.run(cmd, check=True)
        segmentos.append(seg_mp4)
        print(f"  - Escena {esc['id']}: {dur_total:.1f}s")

    lista_txt = VIDEO_TMP_DIR / "lista_escenas.txt"
    lista_txt.write_text(
        "\n".join(f"file '{seg.resolve().as_posix()}'" for seg in segmentos) + "\n",
        encoding="utf-8",
    )

    ARCHIVO_VIDEO_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(lista_txt),
            "-c", "copy", "-movflags", "+faststart",
            str(ARCHIVO_VIDEO_SALIDA),
        ],
        check=True,
    )


def verificar_video():
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_streams", "-show_format",
            "-of", "json",
            str(ARCHIVO_VIDEO_SALIDA),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    info = json.loads(res.stdout)
    streams = info.get("streams", [])
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    a_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    assert v_stream is not None, "Error: el MP4 no tiene stream de video."
    assert a_stream is not None, "Error: el MP4 no tiene stream de audio."
    assert v_stream.get("codec_name") == "h264", f"Codec esperado h264, encontrado {v_stream.get('codec_name')}"
    assert v_stream.get("pix_fmt") == "yuv420p", f"pix_fmt esperado yuv420p, encontrado {v_stream.get('pix_fmt')}"
    assert v_stream.get("width") == VIDEO_W and v_stream.get("height") == VIDEO_H, "Resolución debe ser 1280x720."
    assert a_stream.get("codec_name") == "aac", f"Audio esperado aac, encontrado {a_stream.get('codec_name')}"

    dur = float(info["format"]["duration"])
    tam_mb = ARCHIVO_VIDEO_SALIDA.stat().st_size / (1024 * 1024)
    assert tam_mb < 15.0, f"Video demasiado pesado ({tam_mb:.2f} MB >= 15 MB)."
    print(
        f"[VERIFICADO] Video MP4 OK -> {ARCHIVO_VIDEO_SALIDA.name} | "
        f"{v_stream['codec_name']} {v_stream['width']}x{v_stream['height']} {v_stream['pix_fmt']} + {a_stream['codec_name']} | "
        f"Duración: {dur:.1f}s ({int(dur // 60)}:{int(dur % 60):02d}) | Tamaño: {tam_mb:.2f} MB"
    )


def main():
    VIDEO_TMP_DIR.mkdir(parents=True, exist_ok=True)
    rutas_fuentes = manual.localizar_fuentes()
    fuentes_pil = cargar_fuentes_pil(rutas_fuentes)

    # Asegurar que las laminas anotadas existan y esten al dia
    laminas_por_id = {lam["id"]: lam for lam in manual.LAMINAS_CAPTURAS}
    rutas_anotadas = {}
    faltan = any(not (manual.CAPTURAS_DIR / lam["archivo_anotado"]).exists() for lam in manual.LAMINAS_CAPTURAS)
    if faltan:
        rutas_anotadas = manual.main()
    else:
        for lam in manual.LAMINAS_CAPTURAS:
            rutas_anotadas[lam["id"]] = manual.CAPTURAS_DIR / lam["archivo_anotado"]

    escenas = [
        {"id": "01_portada", "tipo": "portada", "guion": manual.GUIA_METADATA["guion_intro"]},
        {"id": "02_flujo_excel", "tipo": "flujo", "flujo": manual.FLUJO_CATALOGO_EXCEL, "guion": manual.FLUJO_CATALOGO_EXCEL["guion_video"]},
        {"id": "03_catalogo", "tipo": "captura", "lamina": laminas_por_id["01_catalogo"], "guion": laminas_por_id["01_catalogo"]["guion_video"]},
        {"id": "04_editor", "tipo": "captura", "lamina": laminas_por_id["02_editor"], "guion": laminas_por_id["02_editor"]["guion_video"]},
        {"id": "05_iniciar_nueva_ruta", "tipo": "captura", "lamina": laminas_por_id["03a_iniciar_nueva_ruta"], "guion": laminas_por_id["03a_iniciar_nueva_ruta"]["guion_video"]},
        {"id": "06_nueva_ruta_modal", "tipo": "captura", "lamina": laminas_por_id["03b_nueva_ruta_modal"], "guion": laminas_por_id["03b_nueva_ruta_modal"]["guion_video"]},
        {"id": "07_flujo_publicar", "tipo": "flujo", "flujo": manual.FLUJO_PUBLICAR_WEB, "guion": manual.FLUJO_PUBLICAR_WEB["guion_video"]},
        {"id": "08_rutas_demo", "tipo": "captura", "lamina": laminas_por_id["04_rutas_demo"], "guion": laminas_por_id["04_rutas_demo"]["guion_video"]},
        {"id": "09_privacidad", "tipo": "privacidad", "guion": manual.GUION_PRIVACIDAD_CIERRE},
    ]

    total = len(escenas)
    for idx, esc in enumerate(escenas, start=1):
        png_path = VIDEO_TMP_DIR / f"slide_{esc['id']}.png"
        if esc["tipo"] == "portada":
            render_slide_portada(fuentes_pil, png_path, idx, total)
        elif esc["tipo"] == "flujo":
            render_slide_flujo(fuentes_pil, esc["flujo"], png_path, idx, total)
        elif esc["tipo"] == "captura":
            render_slide_captura(fuentes_pil, esc["lamina"], rutas_anotadas[esc["lamina"]["id"]], png_path, idx, total)
        elif esc["tipo"] == "privacidad":
            render_slide_privacidad(fuentes_pil, png_path, idx, total)
        esc["png"] = png_path

    print(f"Sintetizando {total} locuciones con edge-tts ({VOZ_ES_CL})...")
    asyncio.run(sintetizar_narraciones(escenas))

    print("Ensamblando video tutorial HD (1280x720, H.264 + AAC) con ffmpeg...")
    ensamblar_video(escenas)
    verificar_video()


if __name__ == "__main__":
    main()
