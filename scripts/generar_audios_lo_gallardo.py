"""Genera los 7 audios .mp3 de la ruta Lo Gallardo usando voz neuronal chilena (edge-tts).

Uso:
    python scripts/generar_audios_lo_gallardo.py
    python scripts/generar_audios_lo_gallardo.py --voz es-CL-LorenzoNeural --forzar

Caracteristicas:
- Unica fuente de verdad: lee los relatos directamente desde web/rutas_datos.js.
- Idempotente por defecto: si el .mp3 ya existe y pesa > 0 bytes, no lo regenera salvo --forzar.
- Escritura atomica (.tmp.mp3 -> .mp3) para evitar archivos truncados.
- Verifica que todas las rutas destino permanezcan dentro de web/audios/lo_gallardo/.
"""

from __future__ import annotations

import argparse
import asyncio
import copy
import json
import os
import pathlib
import re
import sys

try:
    import edge_tts
except ImportError:
    print(
        "ERROR: Falta la libreria 'edge-tts'. Instalala con: pip install edge-tts",
        file=sys.stderr,
    )
    raise SystemExit(1)

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
RUTAS_JS_PATH = WEB_DIR / "rutas_datos.js"
AUDIOS_DIR = (WEB_DIR / "audios" / "lo_gallardo").resolve()

VOCES_PERMITIDAS = ("es-CL-CatalinaNeural", "es-CL-LorenzoNeural")
VOZ_DEFECTO = "es-CL-CatalinaNeural"

ARCHIVOS_PARADAS = {
    1: "audios/lo_gallardo/1. Escuela Poeta Huidobro.mp3",
    2: "audios/lo_gallardo/2. Canteras de Lo Gallardo.mp3",
    3: "audios/lo_gallardo/3. Amasanderías de Lo Gallardo.mp3",
    4: "audios/lo_gallardo/4. Plaza del Río.mp3",
    5: "audios/lo_gallardo/5. Chacras.mp3",
    6: "audios/lo_gallardo/6. Puente Caído de Lo Gallardo.mp3",
}
ARCHIVO_DESVIO = "audios/lo_gallardo/3b. Desvío Capilla y Casa de la Momo.mp3"


def leer_rutas_js(path: pathlib.Path) -> tuple[str, list[dict]]:
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"^(.*?window\.RUTAS_SAN_ANTONIO\s*=\s*)(\[.*\])(\s*;\s*)$", raw, re.S)
    if not m:
        raise ValueError(f"No se pudo parsear window.RUTAS_SAN_ANTONIO en {path}")
    return m.group(1), json.loads(m.group(2))


def escribir_rutas_js(path: pathlib.Path, encabezado: str, rutas: list[dict]) -> None:
    json_txt = json.dumps(rutas, ensure_ascii=False, indent=2)
    json_txt = re.sub(
        r"\[\s*(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\s*\]",
        r"[\1, \2]",
        json_txt,
    )
    path.write_text(f"{encabezado}{json_txt};\n", encoding="utf-8", newline="\n")


def ruta_segura_mp3(ruta_relativa: str) -> pathlib.Path:
    """Valida que el archivo destino quede estrictamente dentro de web/audios/lo_gallardo/."""
    destino = (WEB_DIR / ruta_relativa).resolve()
    if not destino.is_relative_to(AUDIOS_DIR) or destino.suffix.lower() != ".mp3":
        raise ValueError(f"Ruta de audio fuera de directorio permitido: {ruta_relativa}")
    return destino


def recolectar_piezas_lo_gallardo(rutas: list[dict]) -> tuple[dict, list[tuple[str, str, str]], bool]:
    """Devuelve (ruta_lo_gallardo, [(etiqueta, ruta_relativa, texto_relato), ...], hubo_cambios_audio)."""
    ruta_lg = next((r for r in rutas if r.get("id") == "lo_gallardo"), None)
    if not ruta_lg:
        raise ValueError("No se encontro la ruta 'lo_gallardo' en web/rutas_datos.js")

    piezas: list[tuple[str, str, str]] = []
    cambios_audio = False

    paradas_por_orden = {p["orden"]: p for p in ruta_lg.get("paradas", [])}
    for orden in (1, 2, 3):
        p = paradas_por_orden[orden]
        rel = ARCHIVOS_PARADAS[orden]
        if p.get("audio") != rel:
            p["audio"] = rel
            cambios_audio = True
        piezas.append((f"Parada {orden}: {p['nombre']}", rel, str(p.get("relato", "")).strip()))

    desvio = ruta_lg.get("desvio_opcional")
    if isinstance(desvio, dict) and str(desvio.get("relato", "")).strip():
        if desvio.get("audio") != ARCHIVO_DESVIO:
            desvio["audio"] = ARCHIVO_DESVIO
            cambios_audio = True
        piezas.append((f"Desvio 3b: {desvio.get('nombre', 'Desvio opcional')}", ARCHIVO_DESVIO, str(desvio["relato"]).strip()))
    else:
        raise ValueError("Falta 'desvio_opcional.relato' en 'lo_gallardo' dentro de web/rutas_datos.js")

    for orden in (4, 5, 6):
        p = paradas_por_orden[orden]
        rel = ARCHIVOS_PARADAS[orden]
        if p.get("audio") != rel:
            p["audio"] = rel
            cambios_audio = True
        piezas.append((f"Parada {orden}: {p['nombre']}", rel, str(p.get("relato", "")).strip()))

    return ruta_lg, piezas, cambios_audio


async def sintetizar_mp3(texto: str, voz: str, destino: pathlib.Path) -> int:
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporal = destino.with_suffix(".tmp.mp3")
    try:
        comunicador = edge_tts.Communicate(text=texto, voice=voz)
        await comunicador.save(str(temporal))
        tamano = temporal.stat().st_size
        if tamano <= 0:
            raise RuntimeError(f"Audio generado vacio para {destino.name}")
        os.replace(temporal, destino)
        return tamano
    except Exception:
        if temporal.exists():
            temporal.unlink(missing_ok=True)
        raise


async def ejecutar_generacion(
    piezas: list[tuple[str, str, str]], voz: str, forzar: bool
) -> tuple[int, int]:
    generados = 0
    omitidos = 0
    for etiqueta, ruta_rel, relato in piezas:
        if not relato:
            raise ValueError(f"Relato vacio en {etiqueta}")
        destino = ruta_segura_mp3(ruta_rel)
        if not forzar and destino.exists() and destino.stat().st_size > 0:
            print(f"  [OMITIDO] {destino.name} ({destino.stat().st_size:,} bytes)")
            omitidos += 1
            continue
        tamano = await sintetizar_mp3(relato, voz, destino)
        print(f"  [OK]      {destino.name} ({tamano:,} bytes) · {voz}")
        generados += 1
    return generados, omitidos


def parsear_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Genera los 7 audios .mp3 de Lo Gallardo con edge-tts leyendo web/rutas_datos.js."
    )
    parser.add_argument(
        "--voz",
        default=VOZ_DEFECTO,
        choices=VOCES_PERMITIDAS,
        help=f"Voz neuronal chilena de Edge TTS (por defecto: {VOZ_DEFECTO}).",
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Regenera todos los .mp3 aunque ya existan en disco.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parsear_args(argv)
    if not RUTAS_JS_PATH.exists():
        print(f"ERROR: No existe {RUTAS_JS_PATH}", file=sys.stderr)
        return 1

    encabezado, rutas = leer_rutas_js(RUTAS_JS_PATH)
    respaldo_otras = [copy.deepcopy(r) for r in rutas if r.get("id") != "lo_gallardo"]

    _, piezas, cambios_audio = recolectar_piezas_lo_gallardo(rutas)

    print(f"Generando audios de Lo Gallardo con voz {args.voz} (forzar={args.forzar})...")
    generados, omitidos = asyncio.run(ejecutar_generacion(piezas, args.voz, args.forzar))

    # Garantizar inmutabilidad absoluta de las otras 4 rutas antes de escribir si hubo cambio en 'audio'
    otras_despues = [r for r in rutas if r.get("id") != "lo_gallardo"]
    assert respaldo_otras == otras_despues, "Error de integridad: se altero una ruta distinta a lo_gallardo"

    if cambios_audio:
        escribir_rutas_js(RUTAS_JS_PATH, encabezado, rutas)
        print("OK: Campo 'audio' actualizado en web/rutas_datos.js para lo_gallardo.")

    print(
        f"Resumen Lo Gallardo: {generados} generados, {omitidos} omitidos (total {len(piezas)} audios verificados)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
