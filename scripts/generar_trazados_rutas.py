"""Genera trazados peatonales reales por calles para web/rutas_datos.js usando OSRM.

Uso:
    python scripts/generar_trazados_rutas.py

Caracteristicas:
- Solo libreria estandar de Python (urllib, json, math, pathlib, re, time).
- Idempotente: conserva encabezados y todos los campos existentes (audio, nombre, relato, etc.).
- Simplifica geometrias con Douglas-Peucker (~8 m) para mantener liviano rutas_datos.js.
- Fallback seguro por tramo o ruta completa si OSRM falla o un sendero no tiene calle mapeada.
"""

from __future__ import annotations

import copy
import json
import math
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
RUTAS_JS_PATH = ROOT / "web" / "rutas_datos.js"
# FOSSGIS routed-foot usa grafo peatonal real (incluye Paseo Bellamar y evita giros en U vehiculares);
# router.project-osrm.org queda como respaldo automatico.
OSRM_ENDPOINTS = (
    "https://routing.openstreetmap.de/routed-foot/route/v1/driving/",
    "https://router.project-osrm.org/route/v1/foot/",
)
USER_AGENT = "TurismoSanAntonio/2026-2027 (Ilustre Municipalidad de San Antonio)"
TIMEOUT_SEG = 15
TOLERANCIA_SIMPLIFICACION_M = 8.0
VELOCIDAD_CAMINATA_M_MIN = 70.0  # ~4,2 km/h paso turistico
FACTOR_DESVIO_MAX = 3.2
DESVIO_ABSOLUTO_EXTRA_M = 1200.0
SNAP_PARADA_MAX_M = 280.0

# Puntos de paso intermedios obligatorios para forzar giros peatonales precisos sin rodeos
# Clave: (ruta_id, indice_tramo_0_based) -> lista de (lat, lng)
PUNTOS_PASO_POR_TRAMO: dict[tuple[str, int], list[tuple[float, float]]] = {
    # borde_costero tramo 4->5 (idx 3): girar al norte en Av. Lauro Barros antes de subir hacia Ruta G-82
    ("borde_costero", 3): [(-33.57968, -71.60874)],
    # borde_costero tramo 5->6 (idx 4): bajar por Balmaceda -> Pedro Montt al cruce Arauco y seguir por Antonio Nunez de Fonseca
    ("borde_costero", 4): [(-33.57957, -71.61037), (-33.58060, -71.61334)],
}

CAMPOS_TEXTO_RUTA = (
    "id",
    "nombre",
    "subtitulo",
    "color",
    "color_texto",
    "sector_catalogo",
    "alianza",
    "duracion_est",
    "distancia_est",
    "dificultad",
    "como_llegar",
    "aviso_especial",
    "resumen",
    "url_drive_oficial",
    "sello_nombre",
)
CAMPOS_TEXTO_PARADA = ("orden", "nombre", "lat", "lng", "audio", "resumen", "relato")


def haversine_m(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Distancia geodesica en metros entre dos coordenadas."""
    r = 6371000.0
    p1 = math.radians(lat1)
    p2 = math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def distancia_trazado_m(puntos: list[list[float]]) -> float:
    total = 0.0
    for i in range(len(puntos) - 1):
        total += haversine_m(puntos[i][0], puntos[i][1], puntos[i + 1][0], puntos[i + 1][1])
    return total


def _dist_punto_segmento_m(
    p: list[float], a: list[float], b: list[float], cos_lat: float
) -> float:
    """Distancia perpendicular aproximada en metros de punto p al segmento a-b."""
    m_lat = 111320.0
    m_lng = 111320.0 * cos_lat
    px, py = (p[1] - a[1]) * m_lng, (p[0] - a[0]) * m_lat
    bx, by = (b[1] - a[1]) * m_lng, (b[0] - a[0]) * m_lat
    l2 = bx * bx + by * by
    if l2 == 0.0:
        return math.hypot(px, py)
    t = max(0.0, min(1.0, (px * bx + py * by) / l2))
    proj_x, proj_y = t * bx, t * by
    return math.hypot(px - proj_x, py - proj_y)


def simplificar_douglas_peucker(
    puntos: list[list[float]], tolerancia_m: float
) -> list[list[float]]:
    """Simplifica una polilinea preservando extremos y curvas relevantes."""
    if len(puntos) <= 2:
        return puntos
    lat_ref = sum(pt[0] for pt in puntos) / len(puntos)
    cos_lat = math.cos(math.radians(lat_ref))

    def _rec(pts: list[list[float]]) -> list[list[float]]:
        if len(pts) <= 2:
            return pts
        a, b = pts[0], pts[-1]
        max_dist = -1.0
        idx_max = 0
        for i in range(1, len(pts) - 1):
            d = _dist_punto_segmento_m(pts[i], a, b, cos_lat)
            if d > max_dist:
                max_dist = d
                idx_max = i
        if max_dist > tolerancia_m:
            izq = _rec(pts[: idx_max + 1])
            der = _rec(pts[idx_max:])
            return izq[:-1] + der
        return [a, b]

    return _rec(puntos)


def redondear_y_limpiar(puntos: list[list[float]]) -> list[list[float]]:
    limpios: list[list[float]] = []
    for lat, lng in puntos:
        par = [round(float(lat), 5), round(float(lng), 5)]
        if not limpios or limpios[-1] != par:
            limpios.append(par)
    return limpios


def interpolar_tramo_directo(
    a: list[float], b: list[float], paso_m: float = 45.0
) -> list[list[float]]:
    """Fallback limpio para senderos sin calle mapeada (playa/quebrada)."""
    dist = haversine_m(a[0], a[1], b[0], b[1])
    pasos = max(1, int(math.ceil(dist / paso_m)))
    pts = []
    for i in range(pasos + 1):
        t = i / pasos
        pts.append([a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t])
    return pts


def consultar_osrm_tramo(
    a: tuple[float, float], b: tuple[float, float]
) -> tuple[list[list[float]], float, float] | None:
    """Consulta OSRM peatonal para un tramo (lat1, lng1) -> (lat2, lng2)."""
    coords = f"{a[1]:.6f},{a[0]:.6f};{b[1]:.6f},{b[0]:.6f}"
    payload = None
    for base in OSRM_ENDPOINTS:
        url = f"{base}{coords}?overview=full&geometries=geojson&steps=false"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT_SEG) as resp:
                if resp.status != 200:
                    continue
                cand = json.loads(resp.read().decode("utf-8"))
                if cand.get("code") == "Ok" and cand.get("routes"):
                    payload = cand
                    break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
            continue

    if not payload:
        return None

    ruta_osrm = payload["routes"][0]
    geom = ruta_osrm.get("geometry", {})
    raw_coords = geom.get("coordinates", [])
    if len(raw_coords) < 2:
        return None

    # Verificar que los puntos de ajuste de OSRM no se alejen demasiado de las paradas reales
    waypoints = payload.get("waypoints", [])
    if len(waypoints) >= 2:
        wp_a = waypoints[0].get("location")
        wp_b = waypoints[-1].get("location")
        if wp_a and haversine_m(a[0], a[1], wp_a[1], wp_a[0]) > SNAP_PARADA_MAX_M:
            return None
        if wp_b and haversine_m(b[0], b[1], wp_b[1], wp_b[0]) > SNAP_PARADA_MAX_M:
            return None

    dist_directa = haversine_m(a[0], a[1], b[0], b[1])
    dist_osrm = float(ruta_osrm.get("distance") or 0.0)
    dur_osrm = float(ruta_osrm.get("duration") or 0.0)

    # Si OSRM obliga a un rodeo irreal (tipico en playa/quebrada sin sendero), usar fallback
    if dist_directa > 80 and dist_osrm > (dist_directa * FACTOR_DESVIO_MAX + DESVIO_ABSOLUTO_EXTRA_M):
        return None

    pts_latlng = [[float(lat), float(lng)] for lng, lat in raw_coords]
    # Anclar exactamente al inicio y fin de la parada si el snap fue menor al umbral
    if haversine_m(a[0], a[1], pts_latlng[0][0], pts_latlng[0][1]) > 8.0:
        pts_latlng.insert(0, [a[0], a[1]])
    if haversine_m(b[0], b[1], pts_latlng[-1][0], pts_latlng[-1][1]) > 8.0:
        pts_latlng.append([b[0], b[1]])

    pts_simpl = simplificar_douglas_peucker(pts_latlng, TOLERANCIA_SIMPLIFICACION_M)
    return pts_simpl, dist_osrm, dur_osrm


def construir_trazado_ruta(ruta: dict) -> tuple[list[list[float]], int, int, str]:
    paradas = ruta.get("paradas", [])
    if len(paradas) < 2:
        pts = [[round(float(p["lat"]), 5), round(float(p["lng"]), 5)] for p in paradas]
        return pts, 0, 0, "sin_tramos"

    trazado_total: list[list[float]] = []
    tramos_osrm = 0
    tramos_fallback = 0
    dist_acum = 0.0
    dur_osrm_acum = 0.0
    todos_con_dur_osrm = True

    for i in range(len(paradas) - 1):
        p_a = paradas[i]
        p_b = paradas[i + 1]
        a = (float(p_a["lat"]), float(p_a["lng"]))
        b = (float(p_b["lat"]), float(p_b["lng"]))
        nodos_tramo = [a, *PUNTOS_PASO_POR_TRAMO.get((ruta["id"], i), []), b]

        for j in range(len(nodos_tramo) - 1):
            na, nb = nodos_tramo[j], nodos_tramo[j + 1]
            res = consultar_osrm_tramo(na, nb)
            time.sleep(0.25)  # Cortesia con el servidor publico OSRM

            if res is not None:
                pts_tramo, dist_m, dur_s = res
                tramos_osrm += 1
                dist_acum += dist_m
                dur_osrm_acum += dur_s
            else:
                pts_tramo = interpolar_tramo_directo([na[0], na[1]], [nb[0], nb[1]])
                tramos_fallback += 1
                dist_acum += distancia_trazado_m(pts_tramo)
                todos_con_dur_osrm = False

            if trazado_total and pts_tramo:
                if haversine_m(
                    trazado_total[-1][0], trazado_total[-1][1], pts_tramo[0][0], pts_tramo[0][1]
                ) < 2.0:
                    trazado_total.extend(pts_tramo[1:])
                else:
                    trazado_total.extend(pts_tramo)
            else:
                trazado_total.extend(pts_tramo)

    trazado_limpio = redondear_y_limpiar(trazado_total)

    # Si todos los tramos fallaron (ej. sin internet) y ya existia un trazado previo valido, conservarlo
    trazado_previo = ruta.get("trazado")
    if tramos_osrm == 0 and isinstance(trazado_previo, list) and len(trazado_previo) >= len(paradas):
        dist_prev = int(ruta.get("distancia_metros") or round(distancia_trazado_m(trazado_previo)))
        dur_prev = int(ruta.get("duracion_min") or max(1, round(dist_prev / VELOCIDAD_CAMINATA_M_MIN)))
        return trazado_previo, dist_prev, dur_prev, "conservado_sin_red"

    dist_final = int(round(dist_acum)) if dist_acum > 0 else int(round(distancia_trazado_m(trazado_limpio)))

    # Verificar si duracion OSRM corresponde a velocidad peatonal razonable (2,5 a 6,5 km/h)
    dur_min_caminata = max(1, int(round(dist_final / VELOCIDAD_CAMINATA_M_MIN)))
    if todos_con_dur_osrm and dur_osrm_acum > 0 and dist_final > 0:
        vel_kmh = (dist_final / 1000.0) / (dur_osrm_acum / 3600.0)
        if 2.5 <= vel_kmh <= 6.5:
            dur_final = max(1, int(round(dur_osrm_acum / 60.0)))
        else:
            dur_final = dur_min_caminata
    else:
        dur_final = dur_min_caminata

    if tramos_fallback == 0:
        origen = f"osrm ({tramos_osrm}/{tramos_osrm} tramos)"
    elif tramos_osrm > 0:
        origen = f"mixto ({tramos_osrm} osrm, {tramos_fallback} sendero/fallback)"
    else:
        origen = f"fallback directo ({tramos_fallback} tramos)"

    return trazado_limpio, dist_final, dur_final, origen


def leer_rutas_js(path: pathlib.Path) -> tuple[str, list[dict]]:
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"^(.*?window\.RUTAS_SAN_ANTONIO\s*=\s*)(\[.*\])(\s*;\s*)$", raw, re.S)
    if not m:
        raise ValueError(f"No se pudo parsear window.RUTAS_SAN_ANTONIO en {path}")
    encabezado = m.group(1)
    datos = json.loads(m.group(2))
    return encabezado, datos


def verificar_inmutabilidad(
    originales: list[dict], actualizadas: list[dict], omitidas: set[str] | None = None
) -> None:
    """Garantiza que ningun campo existente (audio, nombre, relato, etc.) fue alterado."""
    omitidas = omitidas or set()
    assert len(originales) == len(actualizadas), "Cambio el numero de rutas"
    for r_orig, r_new in zip(originales, actualizadas):
        if r_orig["id"] in omitidas:
            assert r_orig == r_new, f"Se altero una ruta protegida con trazado_manual=true: {r_orig['id']}"
            continue
        for campo in CAMPOS_TEXTO_RUTA:
            assert r_orig.get(campo) == r_new.get(campo), f"Se altero {r_orig['id']}.{campo}"
        assert len(r_orig["paradas"]) == len(r_new["paradas"]), f"Cambio paradas en {r_orig['id']}"
        for p_orig, p_new in zip(r_orig["paradas"], r_new["paradas"]):
            for campo in CAMPOS_TEXTO_PARADA:
                assert p_orig.get(campo) == p_new.get(campo), (
                    f"Se altero parada {p_orig['orden']} de {r_orig['id']}.{campo}"
                )


def parsear_argumentos(argv: list[str]) -> tuple[str | None, bool, pathlib.Path]:
    solo_id: str | None = None
    forzar = False
    archivo = RUTAS_JS_PATH
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg == "--solo" and i + 1 < len(argv):
            solo_id = argv[i + 1]
            i += 2
        elif arg == "--forzar":
            forzar = True
            i += 1
        elif arg == "--archivo" and i + 1 < len(argv):
            archivo = pathlib.Path(argv[i + 1])
            i += 2
        else:
            i += 1
    return solo_id, forzar, archivo


def main(argv: list[str] | None = None) -> int:
    solo_id, forzar, ruta_archivo = parsear_argumentos(sys.argv[1:] if argv is None else argv)
    if not ruta_archivo.exists():
        print(f"ERROR: No existe {ruta_archivo}", file=sys.stderr)
        return 1

    encabezado, rutas = leer_rutas_js(ruta_archivo)
    respaldo_inmutable = copy.deepcopy(rutas)
    omitidas: set[str] = set()

    print("Generando trazados peatonales reales (OSRM) para Turismo San Antonio 2026-2027...")
    for ruta in rutas:
        if solo_id and ruta["id"] != solo_id:
            omitidas.add(ruta["id"])
            continue
        if ruta.get("trazado_manual") is True and not forzar:
            print(f"[OMITIDA] {ruta['id']} tiene trazado_manual=true")
            omitidas.add(ruta["id"])
            continue
        trazado, dist_m, dur_min, origen = construir_trazado_ruta(ruta)
        ruta["distancia_metros"] = dist_m
        ruta["duracion_min"] = dur_min
        ruta["trazado"] = trazado
        if forzar:
            ruta.pop("trazado_manual", None)
            ruta.pop("puntos_paso", None)
        print(
            f"  - {ruta['id']:14s}: {len(trazado):3d} puntos | {dist_m:4d} m | {dur_min:2d} min | {origen}"
        )

    verificar_inmutabilidad(respaldo_inmutable, rutas, omitidas)

    json_txt = json.dumps(rutas, ensure_ascii=False, indent=2)
    # Compactar arreglos [lat, lng] dentro de "trazado" y "puntos_paso" en una linea por punto
    json_txt = re.sub(
        r"\[\s*(-?\d+(?:\.\d+)?),\s*(-?\d+(?:\.\d+)?)\s*\]",
        r"[\1, \2]",
        json_txt,
    )
    contenido_final = f"{encabezado}{json_txt};\n"
    ruta_archivo.write_text(contenido_final, encoding="utf-8", newline="\n")
    print(f"OK: {ruta_archivo} actualizado sin alterar audios ni textos ({len(contenido_final)} bytes).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
