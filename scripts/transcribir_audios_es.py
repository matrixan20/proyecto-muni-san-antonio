"""Transcribe los 19 .mp3 sin libreto escrito a datos/guiones_base_es.json usando faster-whisper.

Uso:
    python scripts/transcribir_audios_es.py

Caracteristicas:
- Transcribe unicamente los 19 .mp3 de `borde_costero`, `desembocadura` y `llolleo`
  con `faster-whisper` (modelo `small`, CPU, `compute_type="int8"`, idioma `es`).
- Para `lo_gallardo` copia directamente el libreto oficial limpio de `web/rutas_datos.js`
  (6 paradas + desvio opcional 3b), sin transcribir.
- Para `parque_pineo` registra las 3 paradas con `fuente: "triptico_pendiente_audio"`.
- Idempotente: si una parada ya existe en `datos/guiones_base_es.json` con `"revisado": true`,
  se conserva intacta sin sobreescribirla.
- Detecta posibles nombres propios o errores foneticos tipicos de San Antonio en `revisar_nombres`.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import unicodedata

import numpy as np

try:
    from faster_whisper import WhisperModel
except ImportError:
    print(
        "ERROR: Falta la libreria 'faster-whisper'. Instalala con: pip install faster-whisper",
        file=sys.stderr,
    )
    raise SystemExit(1)

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
RUTAS_JS_PATH = WEB_DIR / "rutas_datos.js"
SALIDA_JSON = ROOT / "datos" / "guiones_base_es.json"

RUTAS_A_TRANSCRIBIR = ("borde_costero", "desembocadura", "llolleo")
MODELO_WHISPER = "small"

# Patrones de errores foneticos comunes de ASR en nombres propios locales de San Antonio
PATRONES_SOSPECHOSOS = [
    (re.compile(r"\b(yolleo|lloyeo|llo\s+lleo|yoyeo|loleo|lloleo)\b", re.I), "posible error en 'Llolleo'"),
    (re.compile(r"\b(panel|pan[uú]l|pa[nñ]ul)\b", re.I), "verificar 'Panul'"),
    (re.compile(r"\b(bella\s+mar|villamar|bellam[aá]r)\b", re.I), "verificar 'Bellamar'"),
    (re.compile(r"\b(maip[uú]|maypo|maypu)\b", re.I), "verificar 'Maipo'"),
    (re.compile(r"\b(doble|dobl[eé]|duble|dubl[eé]|urrutia|urr[uú]tia)\b", re.I), "verificar 'Diego Dublé Urrutia'"),
    (re.compile(r"\b(de[nñ]ia|denya|denia|d[eé]nia)\b", re.I), "verificar 'Calzados Denia'"),
    (re.compile(r"\b(pacheco|altamirano)\b", re.I), "verificar 'Pacheco Altamirano'"),
    (re.compile(r"\b(musa|m\.?u\.?s\.?a\.?)\b", re.I), "verificar sigla 'MUSA'"),
    (re.compile(r"\b(dir|d\.?y\.?r\.?|deir|dear)\b", re.I), "verificar 'Parque DYR'"),
    (re.compile(r"\b(ester|negra\s+esther|negra\s+ester)\b", re.I), "verificar 'Negra Ester'"),
    (re.compile(r"\b(guachaca|huachaca|wachaca|cueca\s+chora)\b", re.I), "verificar termino local ('cueca chora' / 'guachaca')"),
    (re.compile(r"\b(tal[uú]d|tal[uú])\b", re.I), "verificar 'Talud 21 de Mayo'"),
    (re.compile(r"\b(expedito|espedito)\b", re.I), "verificar 'San Expedito'"),
    (re.compile(r"\b(iba|i\.?b\.?a\.?|h[ií]ba)\b", re.I), "verificar sigla 'IBA'"),
    (re.compile(r"\b(barros?\s+luco|lucos?)\b", re.I), "verificar 'Barros Luco'"),
    (re.compile(r"\b(molina|bombero)\b", re.I), "verificar 'Bombero Molina'"),
    (re.compile(r"\b(tejas?\s+verdes?)\b", re.I), "verificar 'Tejas Verdes'"),
    (re.compile(r"\b(sauce|el\s+sause)\b", re.I), "verificar 'Estero El Sauce'"),
    (re.compile(r"\b(ojos?\s+de\s+mar)\b", re.I), "verificar 'Ojos de Mar'"),
]

STOPWORDS_NOMBRE = {
    "de", "del", "la", "las", "los", "el", "en", "y", "a", "al", "ex", "plaza",
    "parque", "paseo", "borde", "costero", "norte", "sur", "playa", "casa",
}


def normalizar_ascii(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


def leer_rutas_js(path: pathlib.Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"window\.RUTAS_SAN_ANTONIO\s*=\s*(\[.*\]);", raw, re.S)
    if not m:
        raise ValueError(f"No se pudo parsear window.RUTAS_SAN_ANTONIO en {path}")
    return json.loads(m.group(1))


def cargar_guiones_previos(path: pathlib.Path) -> dict[tuple[str, str], dict]:
    """Devuelve mapa (id_ruta, str(orden)) -> registro previo."""
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}
    previos: dict[tuple[str, str], dict] = {}
    for item in data.get("paradas", []):
        clave = (str(item.get("id_ruta", "")), str(item.get("orden", "")))
        previos[clave] = item
    return previos


def detectar_revisar_nombres(nombre_parada: str, texto: str) -> list[str]:
    """Identifica nombres propios locales y palabras dudosas a revisar antes de traducir."""
    hallazgos: list[str] = []
    vistos: set[str] = set()

    def agregar(etiqueta: str) -> None:
        if etiqueta not in vistos:
            vistos.add(etiqueta)
            hallazgos.append(etiqueta)

    # 1. Coincidencias con toponimos/nombres sensibles de San Antonio
    for patron, nota in PATRONES_SOSPECHOSOS:
        encontrados = sorted({m.group(0) for m in patron.finditer(texto)})
        if encontrados:
            agregar(f"{', '.join(encontrados)} ({nota})")

    # 2. Palabras clave del nombre oficial de la parada que no aparecen en la transcripcion
    txt_norm = normalizar_ascii(texto)
    for palabra in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúÑñ]{4,}", nombre_parada):
        p_norm = normalizar_ascii(palabra)
        if p_norm in STOPWORDS_NOMBRE:
            continue
        if p_norm not in txt_norm:
            agregar(f"ausente en audio: '{palabra}'")

    # 3. Nombres propios capitalizados en mitad de oracion (no al inicio tras punto)
    for m in re.finditer(r"(?<=[a-z,áéíóúñ]\s)([A-ZÁÉÍÓÚÑ][a-záéíóúñ]{3,}(?:\s+[A-ZÁÉÍÓÚÑ][a-záéíóúñ]{2,})*)", texto):
        cand = m.group(1).strip()
        if normalizar_ascii(cand) in {"san antonio", "chile"}:
            continue
        agregar(f"nombre propio: '{cand}'")

    return hallazgos


def localizar_ffmpeg() -> str:
    en_path = shutil.which("ffmpeg")
    if en_path:
        return en_path
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        raise RuntimeError("No se encontro ffmpeg en PATH ni imageio-ffmpeg instalado.")


def cargar_audio_16k_mono(ffmpeg_exe: str, ruta_mp3: pathlib.Path) -> np.ndarray:
    """Decodifica MP3 a PCM float32 mono 16 kHz via ffmpeg (inmune a cambios de PyAV)."""
    proc = subprocess.run(
        [
            ffmpeg_exe,
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(ruta_mp3),
            "-f",
            "f32le",
            "-acodec",
            "pcm_f32le",
            "-ac",
            "1",
            "-ar",
            "16000",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    return np.frombuffer(proc.stdout, dtype=np.float32).copy()


def transcribir_mp3(modelo: WhisperModel, ffmpeg_exe: str, ruta_mp3: pathlib.Path) -> tuple[str, float]:
    t0 = time.perf_counter()
    audio_f32 = cargar_audio_16k_mono(ffmpeg_exe, ruta_mp3)
    segmentos, _info = modelo.transcribe(
        audio_f32,
        language="es",
        beam_size=2,
        vad_filter=True,
        condition_on_previous_text=True,
    )
    partes = [seg.text.strip() for seg in segmentos if seg.text and seg.text.strip()]
    texto = re.sub(r"\s+", " ", " ".join(partes)).strip()
    return texto, time.perf_counter() - t0


def guardar_json_atomico(path: pathlib.Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.json")
    try:
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def main() -> int:
    if not RUTAS_JS_PATH.exists():
        print(f"ERROR: No existe {RUTAS_JS_PATH}", file=sys.stderr)
        return 1

    rutas = leer_rutas_js(RUTAS_JS_PATH)
    previos = cargar_guiones_previos(SALIDA_JSON)

    # Cargar modelo Whisper solo si hay al menos una parada pendiente de transcribir
    necesita_whisper = False
    for r in rutas:
        if r["id"] not in RUTAS_A_TRANSCRIBIR:
            continue
        for p in r["paradas"]:
            prev = previos.get((r["id"], str(p["orden"])))
            if not (prev and prev.get("revisado") is True):
                necesita_whisper = True
                break

    modelo = None
    ffmpeg_exe = None
    t_inicio_total = time.perf_counter()
    if necesita_whisper:
        ffmpeg_exe = localizar_ffmpeg()
        hilos = max(4, os.cpu_count() or 4)
        print(
            f"Cargando faster-whisper (modelo='{MODELO_WHISPER}', device='cpu', compute_type='int8', threads={hilos})...",
            flush=True,
        )
        try:
            modelo = WhisperModel(
                MODELO_WHISPER,
                device="cpu",
                compute_type="int8",
                cpu_threads=hilos,
                local_files_only=True,
            )
        except Exception:
            modelo = WhisperModel(
                MODELO_WHISPER,
                device="cpu",
                compute_type="int8",
                cpu_threads=hilos,
            )
        print("Modelo faster-whisper listo.", flush=True)

    registros: list[dict] = []
    transcritas_count = 0
    omitidas_revisadas = 0
    tiempos_transcripcion: list[tuple[str, float]] = []

    for ruta in rutas:
        rid = ruta["id"]

        if rid in RUTAS_A_TRANSCRIBIR:
            for p in ruta["paradas"]:
                clave = (rid, str(p["orden"]))
                prev = previos.get(clave)
                if prev and prev.get("revisado") is True:
                    print(f"  [OMITIDA revisado=true] {rid} #{p['orden']} {p['nombre']}")
                    registros.append(prev)
                    omitidas_revisadas += 1
                    continue

                audio_rel = p.get("audio")
                if not audio_rel:
                    raise ValueError(f"Se esperaba archivo audio en {rid} #{p['orden']}")
                archivo_abs = (WEB_DIR / audio_rel).resolve()
                if not archivo_abs.is_relative_to((WEB_DIR / "audios").resolve()) or not archivo_abs.exists():
                    raise FileNotFoundError(f"No existe audio oficial: {archivo_abs}")

                assert modelo is not None and ffmpeg_exe is not None
                texto_es, segs = transcribir_mp3(modelo, ffmpeg_exe, archivo_abs)
                revisar = detectar_revisar_nombres(p["nombre"], texto_es)
                transcritas_count += 1
                tiempos_transcripcion.append((f"{rid} #{p['orden']} {p['nombre']}", segs))
                print(
                    f"  [OK {transcritas_count:2d}/19] {rid:13s} #{p['orden']} {p['nombre']:<34s} "
                    f"({segs:5.1f}s | {len(texto_es):4d} chars | revisar={len(revisar)})",
                    flush=True,
                )
                registros.append(
                    {
                        "id_ruta": rid,
                        "orden": p["orden"],
                        "nombre": p["nombre"],
                        "archivo_audio": audio_rel,
                        "fuente": "transcripcion_faster_whisper_small",
                        "revisado": False,
                        "texto_es": texto_es,
                        "revisar_nombres": revisar,
                    }
                )
                guardar_json_atomico(
                    SALIDA_JSON,
                    {
                        "version": "2026-2027",
                        "modelo_asr": f"faster-whisper/{MODELO_WHISPER} (cpu, int8, es)",
                        "total_registros": len(registros),
                        "paradas": registros,
                    },
                )

        elif rid == "lo_gallardo":
            for p in ruta["paradas"]:
                clave = (rid, str(p["orden"]))
                prev = previos.get(clave)
                if prev and prev.get("revisado") is True:
                    registros.append(prev)
                    omitidas_revisadas += 1
                    continue
                registros.append(
                    {
                        "id_ruta": rid,
                        "orden": p["orden"],
                        "nombre": p["nombre"],
                        "archivo_audio": p.get("audio"),
                        "fuente": "libreto_oficial_rutas_datos",
                        "revisado": True,
                        "texto_es": str(p.get("relato", "")).strip(),
                        "revisar_nombres": [],
                    }
                )
            desvio = ruta.get("desvio_opcional")
            if isinstance(desvio, dict):
                clave_d = (rid, "3b")
                prev_d = previos.get(clave_d)
                if prev_d and prev_d.get("revisado") is True:
                    registros.append(prev_d)
                    omitidas_revisadas += 1
                else:
                    registros.append(
                        {
                            "id_ruta": rid,
                            "orden": "3b",
                            "nombre": desvio["nombre"],
                            "archivo_audio": desvio.get("audio"),
                            "fuente": "libreto_oficial_rutas_datos",
                            "revisado": True,
                            "texto_es": str(desvio.get("relato", "")).strip(),
                            "revisar_nombres": [],
                        }
                    )

        elif rid == "parque_pineo":
            for p in ruta["paradas"]:
                clave = (rid, str(p["orden"]))
                prev = previos.get(clave)
                if prev and prev.get("revisado") is True:
                    registros.append(prev)
                    omitidas_revisadas += 1
                    continue
                registros.append(
                    {
                        "id_ruta": rid,
                        "orden": p["orden"],
                        "nombre": p["nombre"],
                        "archivo_audio": None,
                        "fuente": "triptico_pendiente_audio",
                        "revisado": False,
                        "texto_es": str(p.get("relato", "")).strip(),
                        "revisar_nombres": [],
                    }
                )

    duracion_total = time.perf_counter() - t_inicio_total
    payload = {
        "version": "2026-2027",
        "modelo_asr": f"faster-whisper/{MODELO_WHISPER} (cpu, int8, es)",
        "total_registros": len(registros),
        "resumen_fuentes": {
            "transcritas_mp3": sum(1 for x in registros if x["fuente"] == "transcripcion_faster_whisper_small"),
            "libreto_oficial": sum(1 for x in registros if x["fuente"] == "libreto_oficial_rutas_datos"),
            "triptico_pendiente_audio": sum(1 for x in registros if x["fuente"] == "triptico_pendiente_audio"),
        },
        "paradas": registros,
    }
    guardar_json_atomico(SALIDA_JSON, payload)

    print(
        f"\nOK: {SALIDA_JSON.relative_to(ROOT).as_posix()} guardado "
        f"({transcritas_count} transcritas ahora, {omitidas_revisadas} preservadas con revisado=true, "
        f"total {len(registros)} registros) en {duracion_total:.1f}s."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
