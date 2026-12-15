"""Compresion controlada e idempotente de audioguias .mp3 para Turismo San Antonio.

Uso:
    python scripts/comprimir_audios.py --prueba
    python scripts/comprimir_audios.py --aplicar --bitrate 32k

Caracteristicas:
- Usa ffmpeg del sistema o, como respaldo portatil, el binario de `imageio-ffmpeg`.
- Modo `--prueba`: toma solo `web/audios/san_antonio/2.- Paseo Bellamar.mp3` y genera
  muestras en `salidas/prueba_audio/` (48k y 32k mono 24 kHz) sin tocar el original.
- Modo `--aplicar`: respalda originales en `datos/respaldo_audios_originales/` (fuera de Git),
  es idempotente (omite archivos que ya esten <= bitrate objetivo) y usa escritura atomica.
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
AUDIOS_DIR = (ROOT / "web" / "audios").resolve()
MUESTRA_ORIGEN = AUDIOS_DIR / "san_antonio" / "2.- Paseo Bellamar.mp3"
SALIDA_PRUEBA = ROOT / "salidas" / "prueba_audio"
RESPALDO_DIR = ROOT / "datos" / "respaldo_audios_originales"

SAMPLE_RATE_HZ = 24000
CANALES_MONO = 1


def localizar_ffmpeg() -> str:
    """Busca ffmpeg en PATH y, si falta, recurre a imageio-ffmpeg."""
    en_path = shutil.which("ffmpeg")
    if en_path:
        return en_path
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        print(
            "ERROR: No se encontro 'ffmpeg' en PATH ni 'imageio-ffmpeg' instalado.\n"
            "Instala el respaldo portatil con: pip install imageio-ffmpeg",
            file=sys.stderr,
        )
        raise SystemExit(1)


def obtener_bitrate_kbps(ffmpeg_exe: str, archivo: pathlib.Path) -> int | None:
    """Lee el bitrate promedio en kbps desde la salida estandar de ffmpeg -i."""
    proc = subprocess.run(
        [ffmpeg_exe, "-hide_banner", "-i", str(archivo)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    m = re.search(r"bitrate:\s*(\d+)\s*kb/s", proc.stderr)
    return int(m.group(1)) if m else None


def comprimir_archivo(
    ffmpeg_exe: str, origen: pathlib.Path, destino: pathlib.Path, bitrate: str
) -> int:
    """Convierte a MP3 mono 24 kHz con escritura atomica (.tmp.mp3 -> destino)."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_name(f"{destino.stem}.tmp.mp3")
    cmd = [
        ffmpeg_exe,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(origen),
        "-ac",
        str(CANALES_MONO),
        "-ar",
        str(SAMPLE_RATE_HZ),
        "-c:a",
        "libmp3lame",
        "-b:a",
        bitrate,
        str(temporal),
    ]
    try:
        subprocess.run(cmd, check=True)
        tamano = temporal.stat().st_size
        if tamano <= 0:
            raise RuntimeError(f"El archivo comprimido quedo vacio: {destino.name}")
        os.replace(temporal, destino)
        return tamano
    except Exception:
        if temporal.exists():
            temporal.unlink(missing_ok=True)
        raise


def parsear_bitrate_kbps(bitrate: str) -> int:
    m = re.fullmatch(r"(\d+)k", bitrate.strip().lower())
    if not m:
        raise ValueError(f"Bitrate invalido '{bitrate}'. Usa formato como '32k' o '48k'.")
    kbps = int(m.group(1))
    if kbps < 16 or kbps > 320:
        raise ValueError(f"Bitrate fuera de rango seguro (16k..320k): {bitrate}")
    return kbps


def ejecutar_prueba(ffmpeg_exe: str) -> int:
    if not MUESTRA_ORIGEN.exists():
        print(f"ERROR: No existe el audio de muestra: {MUESTRA_ORIGEN}", file=sys.stderr)
        return 1

    tam_orig = MUESTRA_ORIGEN.stat().st_size
    br_orig = obtener_bitrate_kbps(ffmpeg_exe, MUESTRA_ORIGEN)
    SALIDA_PRUEBA.mkdir(parents=True, exist_ok=True)

    pruebas = [
        ("48k mono 24 kHz", "48k", SALIDA_PRUEBA / "prueba_48k_mono.mp3"),
        ("32k mono 24 kHz", "32k", SALIDA_PRUEBA / "prueba_32k_mono.mp3"),
    ]

    filas = [
        (
            "Original (sin tocar)",
            f"{br_orig} kbps" if br_orig else "N/D",
            tam_orig,
            0.0,
        )
    ]

    for etiqueta, br, dest in pruebas:
        tam = comprimir_archivo(ffmpeg_exe, MUESTRA_ORIGEN, dest, br)
        br_real = obtener_bitrate_kbps(ffmpeg_exe, dest)
        ahorro = (1.0 - (tam / tam_orig)) * 100.0 if tam_orig > 0 else 0.0
        filas.append((etiqueta, f"{br_real or br} kbps", tam, ahorro))

    print(f"\nPrueba de compresion sobre: {MUESTRA_ORIGEN.relative_to(ROOT).as_posix()}")
    print(f"Muestras guardadas en:      {SALIDA_PRUEBA.relative_to(ROOT).as_posix()}/\n")
    print(f"{'Variante':<24} {'Bitrate':<12} {'Peso (KB)':>12} {'Peso (MB)':>11} {'Ahorro':>10}")
    print("-" * 73)
    for nombre, br_txt, tam_b, ahorro in filas:
        kb = tam_b / 1024.0
        mb = tam_b / (1024.0 * 1024.0)
        ahorro_txt = "—" if ahorro == 0.0 else f"-{ahorro:.1f}%"
        print(f"{nombre:<24} {br_txt:<12} {kb:>10.1f} KB {mb:>8.2f} MB {ahorro_txt:>10}")
    print("-" * 73)
    print("Escucha ambas muestras antes de ejecutar --aplicar.")
    return 0


def ejecutar_lote(ffmpeg_exe: str, bitrate: str) -> int:
    objetivo_kbps = parsear_bitrate_kbps(bitrate)
    mp3s = sorted(AUDIOS_DIR.rglob("*.mp3"))
    if not mp3s:
        print("No se encontraron archivos .mp3 en web/audios/.")
        return 1

    RESPALDO_DIR.mkdir(parents=True, exist_ok=True)
    total_antes = 0
    total_despues = 0
    comprimidos = 0
    omitidos = 0

    print(f"Aplicando compresion en lote a {len(mp3s)} audios (mono 24 kHz, {bitrate})...")
    for archivo in mp3s:
        resuelto = archivo.resolve()
        if not resuelto.is_relative_to(AUDIOS_DIR):
            raise ValueError(f"Ruta fuera de web/audios/: {archivo}")

        rel = resuelto.relative_to(AUDIOS_DIR)
        tam_antes = resuelto.stat().st_size
        total_antes += tam_antes

        br_actual = obtener_bitrate_kbps(ffmpeg_exe, resuelto)
        if br_actual is not None and br_actual <= objetivo_kbps + 2:
            print(f"  [OMITIDO] {rel.as_posix()} (ya esta en {br_actual} kbps <= {objetivo_kbps} kbps)")
            total_despues += tam_antes
            omitidos += 1
            continue

        # Respaldo idempotente: nunca sobreescribir el respaldo original si ya existe
        respaldo = RESPALDO_DIR / rel
        if not respaldo.exists():
            respaldo.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(resuelto, respaldo)

        tam_despues = comprimir_archivo(ffmpeg_exe, resuelto, resuelto, bitrate)
        total_despues += tam_despues
        comprimidos += 1
        ahorro = (1.0 - (tam_despues / tam_antes)) * 100.0 if tam_antes > 0 else 0.0
        print(
            f"  [OK]      {rel.as_posix()} | {tam_antes/1024:.0f} KB -> {tam_despues/1024:.0f} KB (-{ahorro:.1f}%)"
        )

    ahorro_total = (1.0 - (total_despues / total_antes)) * 100.0 if total_antes > 0 else 0.0
    print(
        f"\nResumen: {comprimidos} comprimidos, {omitidos} omitidos | "
        f"{total_antes/(1024*1024):.2f} MB -> {total_despues/(1024*1024):.2f} MB (-{ahorro_total:.1f}%)."
    )
    print(f"Respaldos originales en: {RESPALDO_DIR.relative_to(ROOT).as_posix()}/ (ignorado por Git).")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Comprime audioguias .mp3 a mono 24 kHz de forma segura e idempotente."
    )
    grupo = parser.add_mutually_exclusive_group(required=True)
    grupo.add_argument(
        "--prueba",
        action="store_true",
        help="Genera muestras 48k y 32k de Paseo Bellamar en salidas/prueba_audio/ sin tocar originales.",
    )
    grupo.add_argument(
        "--aplicar",
        action="store_true",
        help="Comprime en lote web/audios/ respaldando primero los originales en datos/.",
    )
    parser.add_argument(
        "--bitrate",
        default="32k",
        help="Bitrate objetivo para --aplicar (ej. 32k o 48k). Por defecto: 32k.",
    )
    args = parser.parse_args(argv)

    ffmpeg_exe = localizar_ffmpeg()
    if args.prueba:
        return ejecutar_prueba(ffmpeg_exe)
    return ejecutar_lote(ffmpeg_exe, args.bitrate)


if __name__ == "__main__":
    raise SystemExit(main())
