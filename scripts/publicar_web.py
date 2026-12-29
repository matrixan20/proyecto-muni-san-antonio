"""Publicador seguro de la Oficina de Turismo (I. Municipalidad de San Antonio).

Permite publicar cambios aprobados en la web oficial mediante doble clic en
PUBLICAR_WEB.bat sin entrar a GitHub web, con:
- Deteccion y validacion automatica de rutas_datos*.js descargados.
- Bloqueo atomico local contra doble clic y recuperacion de locks huerfanos.
- Proteccion remota contra choques entre 2 PCs (nunca usa push --force).
- Lista blanca estricta y compuerta anti-PII (Ley 21.719).

Usa exclusivamente la libreria estandar de Python (0 dependencias externas).
"""

import argparse
import ctypes
import datetime as dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

# ================= CONFIGURACION Y CONSTANTES =================
LOCK_TTL_SEGUNDOS = 15 * 60  # 15 minutos para detectar locks huerfanos
MAX_BYTES_RUTAS_JS = 5 * 1024 * 1024  # 5 MB maximo razonable
MIN_BYTES_RUTAS_JS = 80
TIMEOUT_GIT_REMOTO = 45

SITIO_PUBLICO_CATALOGO = "https://matrixan20.github.io/proyecto-muni-san-antonio/"
SITIO_PUBLICO_RUTAS = "https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html"

RUTAS_EXACTAS_PERMITIDAS = {
    "web/index.html",
    "web/rutas_datos.js",
    "salidas/Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf",
}

EXTENSIONES_PROHIBIDAS = (".xlsx", ".xls", ".csv", ".mp4", ".lock")

CLAVES_PRIVADAS_PROHIBIDAS = (
    "Razon_Social",
    "Patente",
    "Nombre_Dueno",
    "Telefono_Encargado",
    "Correo_Encargado",
    "Autoriza_Difusion_Municipal",
)

# RUT con puntos y guion (ej. 12.345.678-9)
REGEX_RUT_FORMATEADO = re.compile(r"\b\d{1,2}\.\d{3}\.\d{3}-[0-9Kk]\b")
# RUT sin puntos con guion (ej. 12345678-9) -> se verifica con Modulo 11 para evitar falsos positivos
REGEX_RUT_SIMPLE = re.compile(r"(?<![0-9.])(\d{7,8})-([0-9Kk])\b")
# Clave JSON/JS explicita llamada rut
REGEX_CLAVE_RUT = re.compile(r'["\']?\brut\b["\']?\s*:', re.IGNORECASE)


# ================= UTILIDADES DE CONSOLA =================
def imprimir_linea(ch="=", largo=64):
    print(ch * largo)


def imprimir_encabezado(simular: bool):
    imprimir_linea("=")
    print("  PUBLICAR EN LA WEB OFICIAL - OFICINA DE TURISMO SAN ANTONIO")
    print("  Temporada 2026-2027")
    if simular:
        print("  [MODO SIMULACION: no se guardaran ni subiran cambios]")
    imprimir_linea("=")
    print()


def leer_respuesta(mensaje: str) -> str:
    try:
        return input(mensaje).strip()
    except EOFError:
        return ""


def sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


# ================= LISTA BLANCA Y ANTI-PII (LEY 21.719) =================
def normalizar_rel_posix(ruta_rel: str) -> str:
    return ruta_rel.replace("\\", "/").lstrip("./")


def es_ruta_prohibida(ruta_rel: str) -> bool:
    p = normalizar_rel_posix(ruta_rel)
    p_low = p.lower()
    if p_low == "datos" or p_low.startswith("datos/"):
        return True
    nombre = p_low.rsplit("/", 1)[-1]
    if nombre == ".env" or nombre.startswith(".env."):
        return True
    if any(p_low.endswith(ext) for ext in EXTENSIONES_PROHIBIDAS):
        return True
    return False


def es_ruta_permitida(ruta_rel: str) -> bool:
    p = normalizar_rel_posix(ruta_rel)
    if not p or ".." in p.split("/") or p.startswith("/"):
        return False
    if es_ruta_prohibida(p):
        return False
    if p in RUTAS_EXACTAS_PERMITIDAS:
        return True
    if p.startswith("web/audios/") and p.lower().endswith(".mp3"):
        return True
    if p.startswith("web/i18n/"):
        resto = p[len("web/i18n/"):]
        if "/" not in resto and resto.lower().endswith(".json"):
            return True
    return False


def rut_modulo_11_valido(cuerpo: str, dv: str) -> bool:
    if not cuerpo.isdigit() or not (7 <= len(cuerpo) <= 8):
        return False
    if int(cuerpo) < 1_000_000:
        return False
    suma, factor = 0, 2
    for d in reversed(cuerpo):
        suma += int(d) * factor
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - (suma % 11)
    esperado = "0" if resto == 11 else ("K" if resto == 10 else str(resto))
    return dv.upper() == esperado


def detectar_pii_en_texto(texto: str) -> list[str]:
    hallazgos = []
    if REGEX_RUT_FORMATEADO.search(texto):
        hallazgos.append("se detectó un patrón de RUT con formato XX.XXX.XXX-X")

    for m in REGEX_RUT_SIMPLE.finditer(texto):
        if rut_modulo_11_valido(m.group(1), m.group(2)):
            hallazgos.append("se detectó un posible RUT chileno válido (Módulo 11)")
            break

    if REGEX_CLAVE_RUT.search(texto):
        hallazgos.append("se detectó una clave de campo 'rut'")

    for clave in CLAVES_PRIVADAS_PROHIBIDAS:
        if re.search(rf'["\']{re.escape(clave)}["\']\s*:', texto):
            hallazgos.append(f"se detectó el campo interno protegido '{clave}'")

    return hallazgos


# ================= VALIDACION ESTRICTA DE rutas_datos.js =================
def extraer_json_rutas_js(texto: str):
    """Intenta parsear el arreglo JSON asignado a window.RUTAS_SAN_ANTONIO."""
    m = re.search(r"\b(?:window\.)?RUTAS_SAN_ANTONIO\s*=\s*(\[)", texto)
    if not m:
        return False, "no define window.RUTAS_SAN_ANTONIO = [...]"
    inicio = m.start(1)
    cola = texto[inicio:].strip()
    if cola.endswith(";"):
        cola = cola[:-1].strip()
    try:
        datos = json.loads(cola)
    except json.JSONDecodeError as exc:
        return False, f"estructura JSON inválida en línea {exc.lineno}"
    if not isinstance(datos, list) or len(datos) == 0:
        return False, "el listado de rutas está vacío o no es un arreglo válido"
    for idx, ruta in enumerate(datos, start=1):
        if not isinstance(ruta, dict):
            return False, f"la ruta #{idx} no tiene formato de objeto válido"
        if not ruta.get("id") or not ruta.get("nombre") or not isinstance(ruta.get("paradas"), list):
            return False, f"la ruta #{idx} no contiene campos obligatorios (id, nombre, paradas)"
    return True, f"{len(datos)} rutas válidas"


def validar_archivo_rutas_js(ruta_archivo: Path) -> tuple[bool, str]:
    if not ruta_archivo.exists() or not ruta_archivo.is_file():
        return False, "el archivo no existe"

    tam = ruta_archivo.stat().st_size
    if tam < MIN_BYTES_RUTAS_JS:
        return False, "el archivo está vacío o incompleto"
    if tam > MAX_BYTES_RUTAS_JS:
        return False, f"el archivo excede el tamaño máximo seguro ({MAX_BYTES_RUTAS_JS // (1024 * 1024)} MB)"

    try:
        texto = ruta_archivo.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return False, "no tiene codificación UTF-8 válida"

    if "RUTAS_SAN_ANTONIO" not in texto:
        return False, "no define la variable RUTAS_SAN_ANTONIO"

    hallazgos_pii = detectar_pii_en_texto(texto)
    if hallazgos_pii:
        return False, "posibles datos personales/privados (" + "; ".join(hallazgos_pii) + ")"

    # Validacion de sintaxis JS sin ejecutar codigo
    node_bin = shutil.which("node")
    if node_bin:
        try:
            res = subprocess.run(
                [node_bin, "--check", str(ruta_archivo)],
                capture_output=True,
                text=True,
                timeout=15,
            )
            if res.returncode != 0:
                return False, "contiene errores de sintaxis JavaScript"
        except (OSError, subprocess.SubprocessError):
            pass

    # Validacion estructural estricta en Python
    ok_struct, detalle = extraer_json_rutas_js(texto)
    if not ok_struct:
        return False, detalle

    return True, detalle


# ================= BLOQUEO ATOMICO LOCAL (ANTI DOBLE CLIC) =================
def pid_existe(pid: int) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
        STILL_ACTIVE = 259
        ERROR_ACCESS_DENIED = 5
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not handle:
            return ctypes.get_last_error() == ERROR_ACCESS_DENIED
        try:
            exit_code = ctypes.c_ulong()
            if kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return exit_code.value == STILL_ACTIVE
            return False
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def es_lock_huerfano(lock_path: Path) -> bool:
    ahora = time.time()
    try:
        contenido = lock_path.read_text(encoding="utf-8")
        info = json.loads(contenido)
        pid = int(info.get("pid", 0))
        ts = float(info.get("timestamp", 0))
    except Exception:
        try:
            antiguedad = ahora - lock_path.stat().st_mtime
            return antiguedad > 5  # lock corrupto o vacio
        except OSError:
            return True

    if (ahora - ts) > LOCK_TTL_SEGUNDOS:
        return True
    if not pid_existe(pid):
        return True
    return False


def adquirir_lock(lock_path: Path) -> bool:
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(
        {
            "pid": os.getpid(),
            "timestamp": time.time(),
            "fecha": dt.datetime.now().isoformat(timespec="seconds"),
        },
        ensure_ascii=False,
    )

    for intento in range(2):
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            try:
                os.write(fd, payload.encode("utf-8"))
            finally:
                os.close(fd)
            return True
        except FileExistsError:
            if intento == 0 and es_lock_huerfano(lock_path):
                print("[AVISO] Se detectó un bloqueo antiguo de una sesión interrumpida. Se limpió automáticamente.")
                try:
                    lock_path.unlink(missing_ok=True)
                except OSError:
                    return False
                continue
            return False
    return False


def liberar_lock(lock_path: Path):
    try:
        lock_path.unlink(missing_ok=True)
    except OSError:
        pass


# ================= UTILIDADES GIT SEGURAS =================
def ejecutar_git(repo_dir: Path, args: list[str], timeout: int = 30) -> subprocess.CompletedProcess:
    cmd = ["git", "-C", str(repo_dir), "-c", "core.quotepath=false"] + args
    env = os.environ.copy()
    env.setdefault("LC_ALL", "C")
    return subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        env=env,
    )


def parsear_porcelain_z(salida: str) -> tuple[list[str], list[str]]:
    """Retorna (todos_los_cambios_working_tree, archivos_ya_en_staging)."""
    tokens = salida.split("\0")
    cambios = []
    en_staging = []
    i = 0
    while i < len(tokens):
        entry = tokens[i]
        i += 1
        if not entry or len(entry) < 4:
            continue
        x, y = entry[0], entry[1]
        ruta = normalizar_rel_posix(entry[3:])
        if x in ("R", "C") or y in ("R", "C"):
            # En porcelain -z el siguiente token es la ruta origen
            if i < len(tokens):
                origen = normalizar_rel_posix(tokens[i])
                i += 1
                if origen:
                    cambios.append(origen)
        if ruta:
            cambios.append(ruta)
            if x not in (" ", "?", "!"):
                en_staging.append(ruta)
    return list(dict.fromkeys(cambios)), list(dict.fromkeys(en_staging))


def split_nul_paths(salida: str) -> list[str]:
    return [normalizar_rel_posix(t) for t in salida.split("\0") if t]


def describir_archivo_humano(ruta_rel: str) -> str:
    p = normalizar_rel_posix(ruta_rel)
    if p == "web/index.html":
        return "Catálogo web de prestadores (web/index.html)"
    if p == "web/rutas_datos.js":
        return "Rutas audioguiadas (web/rutas_datos.js)"
    if p == "salidas/Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf":
        return "Catálogo PDF interactivo (salidas/Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf)"
    if p.startswith("web/audios/"):
        return f"Audio de ruta ({p})"
    if p.startswith("web/i18n/"):
        return f"Traducción ({p})"
    return p


def resumir_cambios_humanos(archivos: list[str]) -> list[str]:
    lineas = []
    audios = [a for a in archivos if a.startswith("web/audios/")]
    i18n = [a for a in archivos if a.startswith("web/i18n/")]
    for fijo in (
        "web/index.html",
        "web/rutas_datos.js",
        "salidas/Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf",
    ):
        if fijo in archivos:
            lineas.append(f"  - {describir_archivo_humano(fijo)}")
    if i18n:
        lineas.append(f"  - Traducciones del sitio ({len(i18n)} archivo(s) en web/i18n/)")
    if audios:
        lineas.append(f"  - Audios de rutas ({len(audios)} archivo(s) .mp3 en web/audios/)")
    return lineas


def resumir_cambios_commit(archivos: list[str]) -> str:
    partes = []
    if "web/index.html" in archivos:
        partes.append("catalogo")
    if "web/rutas_datos.js" in archivos:
        partes.append("rutas")
    if "salidas/Catalogo_Servicios_Turisticos_San_Antonio_2026_2027.pdf" in archivos:
        partes.append("pdf")
    n_i18n = sum(1 for a in archivos if a.startswith("web/i18n/"))
    if n_i18n:
        partes.append(f"{n_i18n} traducciones")
    n_aud = sum(1 for a in archivos if a.startswith("web/audios/"))
    if n_aud:
        partes.append(f"{n_aud} audios")
    return ", ".join(partes) if partes else "web"


# ================= DETECCION DE rutas_datos*.js EN DESCARGAS =================
def buscar_rutas_descargadas(carpeta_descargas: Path, rutas_destino: Path) -> Path | None:
    if not carpeta_descargas.exists() or not carpeta_descargas.is_dir():
        return None

    mtime_dest = rutas_destino.stat().st_mtime if rutas_destino.exists() else 0.0
    hash_dest = sha256_archivo(rutas_destino) if rutas_destino.exists() else None

    candidatos = []
    patron = re.compile(r"^rutas_datos.*\.js$", re.IGNORECASE)
    for item in carpeta_descargas.iterdir():
        if not item.is_file() or not patron.match(item.name):
            continue
        try:
            st = item.stat()
        except OSError:
            continue
        if st.st_mtime <= mtime_dest:
            continue
        try:
            if hash_dest and sha256_archivo(item) == hash_dest:
                continue
        except OSError:
            continue
        candidatos.append((st.st_mtime, item))

    if not candidatos:
        return None
    candidatos.sort(key=lambda par: par[0], reverse=True)
    return candidatos[0][1]


def gestionar_rutas_descargadas(
    repo_dir: Path, carpeta_descargas: Path, simular: bool
) -> tuple[bool, bool]:
    """Busca, valida y opcionalmente carga rutas_datos*.js desde Descargas.

    Retorna (continuar_ok: bool, cargo_rutas: bool).
    """
    rutas_destino = repo_dir / "web" / "rutas_datos.js"
    candidato = buscar_rutas_descargadas(carpeta_descargas, rutas_destino)
    if not candidato:
        return True, False

    hora_str = dt.datetime.fromtimestamp(candidato.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
    print(f"[INFO] Se encontró un archivo de rutas más reciente en Descargas:")
    print(f"       Archivo : {candidato.name}")
    print(f"       Fecha   : {hora_str}")

    ok, detalle = validar_archivo_rutas_js(candidato)
    if not ok:
        print()
        print("[ERROR] El archivo de rutas encontrado en Descargas fue RECHAZADO por seguridad:")
        print(f"        Motivo: {detalle}.")
        print("        No se modificó web/rutas_datos.js ni se publicó nada.")
        print("        Revisa el archivo en el Editor de Rutas y vuelve a descargarlo.")
        return False, False

    print(f"       Estado  : Validación correcta ({detalle}, sin datos privados).")
    resp = leer_respuesta("¿Deseas cargar estas rutas antes de publicar? [S/N]: ").upper()
    if resp not in ("S", "SI", "SÍ"):
        print("[INFO] Se mantuvo el archivo actual del proyecto sin cambios.\n")
        return True, False

    if simular:
        print("[SIMULACION] Se habría guardado un respaldo en datos/respaldos_rutas/ y cargado en web/rutas_datos.js.\n")
        return True, True

    carpeta_respaldos = repo_dir / "datos" / "respaldos_rutas"
    carpeta_respaldos.mkdir(parents=True, exist_ok=True)
    if rutas_destino.exists():
        sello = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        respaldo = carpeta_respaldos / f"rutas_datos_{sello}.js"
        shutil.copy2(rutas_destino, respaldo)
        print(f"[OK] Respaldo previo guardado en: datos/respaldos_rutas/{respaldo.name}")

    rutas_destino.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(candidato, rutas_destino)
    print("[OK] Archivo cargado correctamente en web/rutas_datos.js.\n")
    return True, True


# ================= COMPUERTA ANTI-PII EN ARCHIVOS A PUBLICAR =================
def verificar_archivos_publicos(repo_dir: Path, archivos: list[str]) -> tuple[bool, str]:
    for rel in archivos:
        if not es_ruta_permitida(rel):
            return False, f"el archivo '{rel}' no pertenece a la lista blanca de publicación"

        ruta_abs = repo_dir / rel
        if not ruta_abs.exists():
            continue

        if rel == "web/rutas_datos.js":
            ok, detalle = validar_archivo_rutas_js(ruta_abs)
            if not ok:
                return False, f"web/rutas_datos.js no pasó la validación: {detalle}"
        elif rel == "web/index.html":
            try:
                texto = ruta_abs.read_bytes().decode("utf-8")
            except UnicodeDecodeError:
                return False, "web/index.html no tiene codificación UTF-8 válida"
            hallazgos = detectar_pii_en_texto(texto)
            if hallazgos:
                return False, "web/index.html contiene posibles datos privados (" + "; ".join(hallazgos) + ")"
    return True, "OK"


# ================= HISTORIAL LOCAL (GITIGNORED) =================
def registrar_historial(repo_dir: Path, estado: str, detalle: str):
    log_path = repo_dir / "datos" / "historial_publicaciones.log"
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        marca = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with log_path.open("a", encoding="utf-8") as f:
            f.write(f"[{marca}] {estado} | {detalle}\n")
    except OSError:
        pass


# ================= FLUJO PRINCIPAL =================
def ejecutar_publicacion(repo_dir: Path, carpeta_descargas: Path, simular: bool) -> int:
    imprimir_encabezado(simular)

    # 1. Bloqueo local anti doble clic
    lock_path = repo_dir / "datos" / ".publicar_web.lock"
    if not adquirir_lock(lock_path):
        print("[AVISO] Ya hay otra ventana de PUBLICAR_WEB en ejecución en este equipo.")
        print("        Espera a que termine antes de volver a abrirla.")
        return 1

    try:
        # 2. Verificar Git y repositorio
        if not shutil.which("git"):
            print("[ERROR] No se encontró Git instalado en este equipo.")
            print("        Solicita a Informática instalar Git para Windows y configurar tu acceso una sola vez.")
            return 1

        chk_repo = ejecutar_git(repo_dir, ["rev-parse", "--is-inside-work-tree"])
        if chk_repo.returncode != 0 or chk_repo.stdout.strip().lower() != "true":
            print("[ERROR] Esta carpeta no corresponde a un repositorio configurado para publicar.")
            return 1

        chk_origin = ejecutar_git(repo_dir, ["remote", "get-url", "origin"])
        if chk_origin.returncode != 0 or not chk_origin.stdout.strip():
            print("[ERROR] No se encontró la conexión remota ('origin') configurada en este equipo.")
            print("        Solicita apoyo técnico para vincular la carpeta con el sitio oficial.")
            return 1

        rama = ejecutar_git(repo_dir, ["rev-parse", "--abbrev-ref", "HEAD"]).stdout.strip()
        if rama != "main":
            print(f"[ERROR] El repositorio está en una rama distinta ('{rama}') en lugar de 'main'.")
            print("        No se publicó por seguridad. Solicita revisión técnica antes de continuar.")
            return 1

        # 3. Verificar conexion remota y traer estado actualizado (sin tocar archivos locales)
        print("[1/4] Revisando conexión y novedades en la web oficial...")
        try:
            res_fetch = ejecutar_git(repo_dir, ["fetch", "origin", "main"], timeout=TIMEOUT_GIT_REMOTO)
        except subprocess.TimeoutExpired:
            print("[ERROR] La conexión con el servidor tardó demasiado tiempo.")
            print("        Revisa tu conexión a internet e intenta nuevamente en unos minutos.")
            return 1

        if res_fetch.returncode != 0:
            print("[ERROR] No se pudo conectar con el servidor de publicación.")
            print("        Verifica tu conexión a internet y que la sesión de Git de este PC esté activa.")
            registrar_historial(repo_dir, "ERROR_CONEXION", "Fallo al ejecutar git fetch origin main")
            return 1

        # 4. Deteccion automatica de rutas_datos*.js en Descargas
        print("[2/4] Revisando si descargaste rutas nuevas del editor...")
        ok_rutas, cargo_rutas_sim = gestionar_rutas_descargadas(repo_dir, carpeta_descargas, simular)
        if not ok_rutas:
            registrar_historial(repo_dir, "RECHAZADO_RUTAS", "Archivo rutas_datos.js en Descargas fallo validacion")
            return 1

        # 5. Revisar cambios locales SOLO dentro de la lista blanca
        print("[3/4] Revisando archivos permitidos y controles de privacidad (Ley 21.719)...")
        st = ejecutar_git(repo_dir, ["status", "--porcelain=v1", "-z", "-uall"])
        if st.returncode != 0:
            print("[ERROR] No se pudo leer el estado local de los archivos.")
            return 1

        todos_cambios, ya_en_staging = parsear_porcelain_z(st.stdout)

        # Bloquear si ya habia algun archivo prohibido en el area de staging previo
        prohibidos_pre = [p for p in ya_en_staging if es_ruta_prohibida(p)]
        if prohibidos_pre:
            print("[ERROR] Se detectaron archivos privados o prohibidos preparados para subir:")
            for p in prohibidos_pre:
                print(f"        - {p}")
            print("        Publicación detenida por privacidad (Ley 21.719).")
            registrar_historial(repo_dir, "BLOQUEADO_PII", f"Staging previo prohibido: {', '.join(prohibidos_pre)}")
            return 1

        # Si habia archivos fuera de la lista blanca ya en staging, detener para no mezclarlos
        fuera_pre = [p for p in ya_en_staging if not es_ruta_permitida(p)]
        if fuera_pre:
            print("[ERROR] Hay archivos técnicos preparados manualmente fuera de la lista de publicación web.")
            print("        Para evitar subir cambios no previstos, publicación detenida.")
            print("        Solicita revisión técnica o limpia la preparación pendiente.")
            return 1

        archivos_publicar = [p for p in todos_cambios if es_ruta_permitida(p)]
        if simular and cargo_rutas_sim and "web/rutas_datos.js" not in archivos_publicar:
            archivos_publicar.append("web/rutas_datos.js")

        # Verificar commits remotos nuevos (choques entre 2 PCs)
        cnt_rem_res = ejecutar_git(repo_dir, ["rev-list", "--count", "HEAD..origin/main"])
        commits_remotos = int(cnt_rem_res.stdout.strip() or "0") if cnt_rem_res.returncode == 0 else 0

        cnt_loc_res = ejecutar_git(repo_dir, ["rev-list", "--count", "origin/main..HEAD"])
        commits_locales_pend = int(cnt_loc_res.stdout.strip() or "0") if cnt_loc_res.returncode == 0 else 0

        if not archivos_publicar and commits_locales_pend == 0:
            print()
            print("La web oficial ya está al día. No hay cambios nuevos para publicar.")
            return 0

        # Compuerta anti-PII y validacion sobre todos los archivos a publicar
        ok_pub, motivo_pub = verificar_archivos_publicos(repo_dir, archivos_publicar)
        if not ok_pub:
            print()
            print("[ERROR] Publicación bloqueada por control de seguridad y privacidad (Ley 21.719):")
            print(f"        Motivo: {motivo_pub}.")
            print("        No se subió ningún archivo a la web oficial.")
            registrar_historial(repo_dir, "BLOQUEADO_SEGURIDAD", motivo_pub)
            return 1

        # Verificar si otro PC modifico archivos mientras trabajabamos
        if commits_remotos > 0:
            mb = ejecutar_git(repo_dir, ["merge-base", "HEAD", "origin/main"])
            base_hash = mb.stdout.strip() if mb.returncode == 0 else "HEAD"
            diff_rem = ejecutar_git(repo_dir, ["diff", "--name-only", "-z", base_hash, "origin/main"])
            archivos_remotos = set(split_nul_paths(diff_rem.stdout)) if diff_rem.returncode == 0 else set()

            archivos_locales_totales = set(archivos_publicar)
            if commits_locales_pend > 0:
                diff_loc = ejecutar_git(repo_dir, ["diff", "--name-only", "-z", base_hash, "HEAD"])
                if diff_loc.returncode == 0:
                    archivos_locales_totales.update(split_nul_paths(diff_loc.stdout))

            choques = sorted(archivos_remotos & archivos_locales_totales)
            if choques:
                print()
                imprimir_linea("!")
                print("  PUBLICACION DETENIDA: OTRO EQUIPO EDITO EL MISMO ARCHIVO")
                imprimir_linea("!")
                print()
                print("Mientras trabajabas, otra persona publicó cambios nuevos en el mismo archivo:")
                for ch in choques:
                    print(f"  - {describir_archivo_humano(ch)}")
                print()
                print("Tu archivo local fue conservado intacto y NO se sobrescribió la web oficial.")
                print("Qué hacer ahora:")
                print("  1. Coordina con tu colega qué cambios deben quedar vigentes.")
                print("  2. Si editaste rutas, guarda una copia de tu archivo y revisa la versión publicada.")
                print("  3. Si necesitas unir ambos cambios, solicita apoyo técnico antes de volver a publicar.")
                registrar_historial(repo_dir, "CONFLICTO_REMOTO", f"Choque en: {', '.join(choques)}")
                return 2

            print("[INFO] Otro equipo publicó cambios en archivos distintos; se integrarán automáticamente sin sobrescribir nada.")

        # 6. Resumen humano y confirmacion anti-error
        print()
        print("[4/4] Resumen de cambios listos para publicar en la web oficial:")
        if archivos_publicar:
            for ln in resumir_cambios_humanos(archivos_publicar):
                print(ln)
        if commits_locales_pend > 0 and not archivos_publicar:
            print(f"  - {commits_locales_pend} actualización(es) previa(s) lista(s) para enviar.")
        print()

        if simular:
            print("[SIMULACION] Todas las validaciones pasaron correctamente (0 archivos privados, sin choques).")
            print("[SIMULACION] No se realizó commit ni subida al servidor.")
            return 0

        confirmacion = leer_respuesta(
            "Escribe SI y presiona Enter para publicar en la web oficial (o presiona solo Enter para cancelar): "
        ).upper()
        if confirmacion not in ("SI", "SÍ"):
            print("\nPublicación cancelada. No se subió ningún cambio.")
            return 0

        # 7. Staging estricto (NUNCA git add . ni git add -A)
        commit_creado = False
        if archivos_publicar:
            for rel in archivos_publicar:
                r_add = ejecutar_git(repo_dir, ["add", "--", rel])
                if r_add.returncode != 0:
                    print(f"[ERROR] No se pudo preparar el archivo '{rel}' para publicar.")
                    ejecutar_git(repo_dir, ["reset", "HEAD", "--"] + archivos_publicar)
                    return 1

            # Auditoria final obligatoria del area de staging antes de commitear
            st_check = ejecutar_git(repo_dir, ["diff", "--cached", "--name-only", "-z"])
            en_staging_final = split_nul_paths(st_check.stdout)
            invalidos = [p for p in en_staging_final if not es_ruta_permitida(p)]
            if invalidos:
                ejecutar_git(repo_dir, ["reset", "HEAD"])
                print("[ERROR] Se detuvo la publicación porque aparecieron archivos fuera de la lista blanca:")
                for inv in invalidos:
                    print(f"        - {inv}")
                registrar_historial(repo_dir, "BLOQUEADO_STAGING", ", ".join(invalidos))
                return 1

            if en_staging_final:
                ahora_fmt = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
                etiqueta = resumir_cambios_commit(en_staging_final)
                msg_commit = f"chore(turismo): actualizacion desde oficina ({ahora_fmt}) [{etiqueta}]"
                r_commit = ejecutar_git(repo_dir, ["commit", "-m", msg_commit])
                if r_commit.returncode != 0:
                    ejecutar_git(repo_dir, ["reset", "HEAD", "--"] + en_staging_final)
                    print("[ERROR] No se pudo registrar el paquete de publicación en Git.")
                    print("        Verifica que tu nombre y correo de Git estén configurados en este PC.")
                    return 1
                commit_creado = True

        # 8. Integracion limpia por rebase si el remoto tenia cambios en otros archivos
        if commits_remotos > 0:
            r_rebase = ejecutar_git(repo_dir, ["rebase", "--autostash", "origin/main"])
            if r_rebase.returncode != 0:
                ejecutar_git(repo_dir, ["rebase", "--abort"])
                if commit_creado:
                    ejecutar_git(repo_dir, ["reset", "--mixed", "HEAD~1"])
                print()
                print("[ERROR] No fue posible integrar automáticamente los cambios recientes de otro equipo.")
                print("        Tus archivos locales quedaron intactos y NO se modificó la web oficial.")
                print("        Coordina con el equipo o solicita apoyo técnico antes de reintentar.")
                registrar_historial(repo_dir, "ERROR_REBASE", "Rebase abortado limpiamente sin perdida local")
                return 2

        # 9. Subida segura (JAMAS --force)
        print("\nSubiendo cambios a la web oficial...")
        try:
            r_push = ejecutar_git(repo_dir, ["push", "origin", "main"], timeout=TIMEOUT_GIT_REMOTO)
        except subprocess.TimeoutExpired:
            if commit_creado:
                ejecutar_git(repo_dir, ["reset", "--mixed", "HEAD~1"])
            print("[ERROR] Se agotó el tiempo de espera al subir los cambios.")
            print("        Tus archivos locales siguen intactos. Revisa tu conexión y vuelve a intentar.")
            return 1

        if r_push.returncode != 0:
            salida_err = (r_push.stderr or "") + "\n" + (r_push.stdout or "")
            if commit_creado:
                # Dejar cambios intactos en el arbol local para reintento limpio
                ejecutar_git(repo_dir, ["reset", "--mixed", "HEAD~1"])
            if any(k in salida_err.lower() for k in ("non-fast-forward", "fetch first", "[rejected]")):
                print()
                print("[AVISO] Otro equipo publicó un cambio justo en el último segundo.")
                print("        Tus cambios locales siguen guardados y sin pérdida.")
                print("        Espera unos segundos y vuelve a ejecutar PUBLICAR_WEB.bat.")
                registrar_historial(repo_dir, "REINTENTAR_RACE", "Push rechazado por non-fast-forward")
                return 1
            print()
            print("[ERROR] No se pudieron subir los cambios al servidor de publicación.")
            print("        Revisa tu conexión a internet o las credenciales de Git en este PC y reintenta.")
            registrar_historial(repo_dir, "ERROR_PUSH", "Fallo git push origin main")
            return 1

        hash_corto = ejecutar_git(repo_dir, ["rev-parse", "--short", "HEAD"]).stdout.strip()
        resumen_log = resumir_cambios_commit(archivos_publicar)
        registrar_historial(repo_dir, "OK", f"commit={hash_corto} | cambios={resumen_log}")

        print()
        imprimir_linea("=")
        print("  PUBLICACION ENVIADA CON EXITO")
        imprimir_linea("=")
        print()
        print("Los cambios aparecerán visibles en la web oficial en 1 a 2 minutos:")
        print(f"  - Catálogo público : {SITIO_PUBLICO_CATALOGO}")
        print(f"  - Rutas guiadas    : {SITIO_PUBLICO_RUTAS}")
        print()
        return 0

    finally:
        liberar_lock(lock_path)


def parsear_argumentos(argv=None):
    descargas_def = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Downloads"
    parser = argparse.ArgumentParser(
        description="Publicador seguro de la web oficial de Turismo San Antonio."
    )
    parser.add_argument(
        "--carpeta-descargas",
        type=Path,
        default=descargas_def,
        help="Carpeta donde buscar archivos rutas_datos*.js descargados.",
    )
    parser.add_argument(
        "--simular",
        action="store_true",
        help="Ejecuta todas las validaciones y chequeo remoto sin hacer commit ni push.",
    )
    parser.add_argument(
        "--repo",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Ruta del repositorio local de Turismo (uso interno/pruebas).",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    try:
        args = parsear_argumentos(argv)
        return ejecutar_publicacion(args.repo.resolve(), args.carpeta_descargas, args.simular)
    except KeyboardInterrupt:
        print("\nPublicación cancelada por el usuario.")
        return 1
    except Exception:
        print("\n[ERROR] Ocurrió un problema inesperado al preparar la publicación.")
        print("        No se subió ningún dato privado. Cierra archivos abiertos e intenta nuevamente.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
