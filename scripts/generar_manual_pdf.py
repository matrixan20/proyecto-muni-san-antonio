import json
import math
import os
import re
import threading
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

# ================= CONFIGURACION DE RUTAS =================
BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"
CAPTURAS_DIR = BASE_DIR / "salidas" / "manual_capturas"
META_CAPTURAS_JSON = CAPTURAS_DIR / "capturas_meta.json"
ARCHIVO_PDF_SALIDA = BASE_DIR / "salidas" / "Manual_Equipo_Turismo_San_Antonio_2026_2027.pdf"

# ================= IDENTIDAD VISUAL OFICIAL (2026-2027) =================
# Paleta institucional y RRSS Turismo San Antonio (sin verde descartado, sin degradados).
PALETA = {
    "azul_inst": "#4C67A7",
    "azul_oscuro": "#384F86",
    "amarillo_inst": "#FEEE00",
    "blanco": "#FEFEFE",
    "naranja": "#F49935",
    "cian": "#16B7CB",
    "rosa": "#EC6B83",
    "oliva": "#ADCC54",
    "fondo": "#F5F7FA",
    "superficie": "#EEF2F7",
    "texto": "#111827",
    "texto_sec": "#4B5565",
    "borde": "#D4DCE8",
    "alerta_bg": "#FFFBEB",
    "alerta_txt": "#92400E",
}

# ================= FUENTE UNICA DE DATOS (PDF + VIDEO TUTORIAL) =================
GUIA_METADATA = {
    "titulo": "Manual Visual de Operación",
    "subtitulo": "Guía práctica para actualizar y publicar el catálogo y las rutas con doble clic, sin usar VS Code",
    "kicker": "OFICINA DE TURISMO · ILUSTRE MUNICIPALIDAD DE SAN ANTONIO · 2026-2027",
    "concepto": "Herencia costera y memoria del litoral",
    "guion_intro": (
        "Hola equipo de Turismo San Antonio. "
        "En dos minutos veremos cómo actualizar y publicar el catálogo y las rutas audioguiadas dos mil veintiséis, dos mil veintisiete, "
        "con doble clic y sin entrar a GitHub."
    ),
    "enlaces": [
        ("Catálogo público de prestadores", "https://matrixan20.github.io/proyecto-muni-san-antonio/"),
        ("Rutas audioguiadas públicas", "https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html"),
        ("Modo demostración (reuniones)", "https://matrixan20.github.io/proyecto-muni-san-antonio/rutas.html?demo=1"),
        ("Editor interno de rutas (oficina)", "https://matrixan20.github.io/proyecto-muni-san-antonio/editor_rutas.html"),
    ],
}

FLUJO_CATALOGO_EXCEL = {
    "titulo": "Flujo 1 · Cómo actualizar el Catálogo de Prestadores",
    "subtitulo": "Sigue estos cuatro pasos cada vez que ingreses o modifiques prestadores en el catastro.",
    "guion_video": (
        "Para actualizar el catálogo: edita el Excel local, guárdalo y ciérralo. "
        "Haz doble clic en ACTUALIZAR_CATALOGO.bat, revisa en VER_WEB_LOCAL.bat y publica con doble clic en PUBLICAR_WEB.bat."
    ),
    "pasos": [
        {
            "num": "1",
            "color": "#4C67A7",
            "color_txt": "#FEFEFE",
            "titulo": "Editar Excel local",
            "detalle": "Abre datos\\entrada\\CATASTRO PST 2026.xlsx y actualiza horarios, redes o difusión.",
        },
        {
            "num": "2",
            "color": "#F49935",
            "color_txt": "#111827",
            "titulo": "Guardar y cerrar Excel",
            "detalle": "Guarda los cambios y cierra Excel (y el PDF previo) para evitar bloqueo de archivos.",
        },
        {
            "num": "3",
            "color": "#16B7CB",
            "color_txt": "#111827",
            "titulo": "Doble clic al actualizador",
            "detalle": "Abre ACTUALIZAR_CATALOGO.bat y espera el aviso de cierre sin errores.",
        },
        {
            "num": "4",
            "color": "#ADCC54",
            "color_txt": "#111827",
            "titulo": "Revisar y publicar (1 clic)",
            "detalle": "Revisa en VER_WEB_LOCAL.bat y publica con doble clic en PUBLICAR_WEB.bat.",
        },
    ],
}

FLUJO_PUBLICAR_WEB = {
    "titulo": "Flujo 2 · Publicar en la Web Oficial con PUBLICAR_WEB.bat",
    "subtitulo": "Procedimiento único de doble clic para publicar catálogo, rutas o audios con protección automática.",
    "guion_video": (
        "Publicar es un solo doble clic en PUBLICAR_WEB.bat: detecta y valida tus rutas descargadas, "
        "verifica que no existan choques con otro equipo ni datos privados, y al escribir SÍ actualiza el sitio en uno a dos minutos."
    ),
    "pasos": [
        {
            "num": "1",
            "color": "#4C67A7",
            "color_txt": "#FEFEFE",
            "titulo": "Doble clic al publicador",
            "detalle": "Abre PUBLICAR_WEB.bat en la carpeta del proyecto (o responde S al finalizar el actualizador).",
        },
        {
            "num": "2",
            "color": "#16B7CB",
            "color_txt": "#111827",
            "titulo": "Carga y validación",
            "detalle": "Detecta rutas_datos.js en Descargas, respalda la versión previa y bloquea datos privados.",
        },
        {
            "num": "3",
            "color": "#F49935",
            "color_txt": "#111827",
            "titulo": "Control anti-choques",
            "detalle": "Si otro PC editó otro archivo los une solos; si editó el mismo, detiene sin sobrescribir.",
        },
        {
            "num": "4",
            "color": "#ADCC54",
            "color_txt": "#111827",
            "titulo": "Escribir SI y listo",
            "detalle": "Revisa el resumen en pantalla, escribe SI y presiona Enter. En 1 a 2 minutos se ve en línea.",
        },
    ],
}

LAMINAS_CAPTURAS = [
    {
        "id": "01_catalogo",
        "pagina_kicker": "SECCIÓN 1 · CATÁLOGO DIGITAL DE PRESTADORES",
        "titulo": "Revisión visual del Catálogo Público (web/index.html)",
        "titulo_video": "Revisión del Catálogo Público (web/index.html)",
        "intro": "Al abrir VER_WEB_LOCAL.bat (http://localhost:8000/index.html), verifica estos tres elementos antes de publicar con PUBLICAR_WEB.bat.",
        "guion_video": (
            "Al revisar el catálogo público, verifica tres cosas: el selector de idioma arriba a la derecha, "
            "el buscador y filtros por rubro o sector, y el acceso directo a las rutas audioguiadas."
        ),
        "archivo_anotado": "anotada_01_catalogo.png",
        "anotaciones": [
            {
                "num": "1",
                "color": "#FEEE00",
                "color_txt": "#111827",
                "titulo": "Selector de idioma",
                "detalle": "Permite alternar el catálogo entre español y los idiomas habilitados sin perder filtros activos.",
                "boxes": ["selector_idioma"],
                "circle": (918, 134),
                "targets": [("selector_idioma", "bottom_left")],
            },
            {
                "num": "2",
                "color": "#F49935",
                "color_txt": "#111827",
                "titulo": "Buscador y filtros por rubro y sector",
                "detalle": "Revisa que las pestañas de rubro, el buscador y el selector de sector muestren solo prestadores autorizados.",
                "boxes": ["union:tabs_bloques+controles_grid"],
                "circle": (632, 314),
                "targets": [("union:tabs_bloques+controles_grid", "top_center")],
            },
            {
                "num": "3",
                "color": "#16B7CB",
                "color_txt": "#111827",
                "titulo": "Acceso a Rutas Audioguiadas",
                "detalle": "Enlace directo desde el catálogo hacia el mapa interactivo de las rutas turísticas (rutas.html).",
                "boxes": ["link_rutas"],
                "circle": (1174, 154),
                "targets": [("link_rutas", "bottom_center")],
            },
        ],
    },
    {
        "id": "02_editor",
        "pagina_kicker": "SECCIÓN 2 · EDITOR INTERNO DE RUTAS (NAVEGADOR)",
        "titulo": "Cómo ajustar circuitos y trazados (editor_rutas.html)",
        "titulo_video": "Editar circuitos y trazados (editor_rutas.html)",
        "intro": "El editor guarda cambios como borrador en tu navegador y no altera el sitio público hasta que publiques con PUBLICAR_WEB.bat.",
        "guion_video": (
            "En el editor de rutas elige un circuito, arrastra los pines o activa Trazo libre para ajustar puntos amarillos. "
            "Al terminar pulsa Descargar rutas_datos punto js; el borrador vive solo en tu navegador."
        ),
        "archivo_anotado": "anotada_02_editor.png",
        "anotaciones": [
            {
                "num": "1",
                "color": "#4C67A7",
                "color_txt": "#FEFEFE",
                "titulo": "Selector de ruta",
                "detalle": "Elige el circuito oficial o una ruta creada para mover sus pines numerados sobre el mapa.",
                "boxes": ["selector_ruta"],
                "circle": (412, 150),
                "targets": [("selector_ruta", "right_center")],
            },
            {
                "num": "2",
                "color": "#F49935",
                "color_txt": "#111827",
                "titulo": "Botón Trazo libre (puntos amarillos editables)",
                "detalle": "Conserva el trazado existente y genera puntos amarillos: clic izquierdo agrega punto, clic derecho lo elimina.",
                "boxes": ["btn_modo_libre"],
                "circle": (412, 398),
                "targets": [("btn_modo_libre", "right_center")],
            },
            {
                "num": "3",
                "color": "#16B7CB",
                "color_txt": "#111827",
                "titulo": "Botón + Nueva ruta",
                "detalle": "Abre el formulario para incorporar un nuevo circuito oficial y ubicar sus paradas en el mapa.",
                "boxes": ["btn_nueva_ruta"],
                "circle": (993, 186),
                "targets": [("btn_nueva_ruta", "bottom_center")],
            },
            {
                "num": "4",
                "color": "#FEEE00",
                "color_txt": "#111827",
                "titulo": "Descargar rutas_datos.js",
                "detalle": "Exporta el archivo final preservando audios, relatos y el desvío opcional 3b; luego ejecuta PUBLICAR_WEB.bat.",
                "boxes": ["btn_descargar"],
                "circle": (1162, 186),
                "targets": [("btn_descargar", "bottom_center")],
            },
        ],
    },
    {
        "id": "03a_iniciar_nueva_ruta",
        "pagina_kicker": "SECCIÓN 2 · CREAR UNA NUEVA RUTA (PASO 1)",
        "titulo": "Paso 1: Haz clic en + Nueva ruta para iniciar",
        "titulo_video": "Paso 1: Iniciar una nueva ruta y consultar Ayuda",
        "intro": "Antes de completar datos del recorrido, inicia la creación desde la barra superior del editor. Si tienes dudas en cualquier momento, usa el botón Ayuda.",
        "guion_video": (
            "Para sumar un recorrido nuevo, haz clic en el botón Nueva ruta en la barra superior. "
            "A su izquierda siempre tienes el botón Ayuda con el resumen rápido en cuatro pasos."
        ),
        "archivo_anotado": "anotada_03a_iniciar_nueva_ruta.png",
        "anotaciones": [
            {
                "num": "1",
                "color": "#F49935",
                "color_txt": "#111827",
                "titulo": "Paso 1: haz clic en + Nueva ruta para iniciar",
                "detalle": "Abre el formulario guiado para registrar un nuevo circuito turístico sin alterar las cinco rutas oficiales existentes.",
                "boxes": ["btn_nueva_ruta"],
                "circle": (993, 196),
                "targets": [("btn_nueva_ruta", "bottom_center")],
            },
            {
                "num": "2",
                "color": "#16B7CB",
                "color_txt": "#111827",
                "titulo": "Botón Ayuda rápida en la barra superior",
                "detalle": "Muestra en cuatro pasos simples cómo editar pines, usar Trazo libre, descargar rutas_datos.js y publicar con PUBLICAR_WEB.bat.",
                "boxes": ["btn_ayuda"],
                "circle": (882, 196),
                "targets": [("btn_ayuda", "bottom_center")],
            },
        ],
    },
    {
        "id": "03b_nueva_ruta_modal",
        "pagina_kicker": "SECCIÓN 2 · CREAR UNA NUEVA RUTA (PASO 2)",
        "titulo": "Paso 2: Completar formulario y publicar con PUBLICAR_WEB.bat",
        "titulo_video": "Paso 2: Completar datos de la nueva ruta",
        "intro": "Al guardar el formulario se genera automáticamente el identificador de la ruta y se abre en Trazo libre para sumar y arrastrar paradas.",
        "guion_video": (
            "En el formulario ingresa el nombre, elige un color oficial aprobado, define sector y resumen, "
            "y pulsa Crear ruta para ubicar y editar las paradas directo en el mapa."
        ),
        "archivo_anotado": "anotada_03b_nueva_ruta_modal.png",
        "anotaciones": [
            {
                "num": "1",
                "color": "#4C67A7",
                "color_txt": "#FEFEFE",
                "titulo": "Nombre y color oficial",
                "detalle": "Ingresa un nombre obligatorio y elige únicamente uno de los 5 colores oficiales aprobados.",
                "boxes": ["campo_nombre", "campo_color"],
                "circle": (290, 224),
                "targets": [("campo_nombre", "left_center"), ("campo_color", "left_center")],
            },
            {
                "num": "2",
                "color": "#16B7CB",
                "color_txt": "#111827",
                "titulo": "Sector y resumen",
                "detalle": "Define el sector del catálogo y una descripción breve; luego completa sello, aviso y cómo llegar.",
                "boxes": ["campo_sector", "campo_resumen"],
                "circle": (986, 344),
                "targets": [("campo_sector", "right_center"), ("campo_resumen", "right_center")],
            },
            {
                "num": "3",
                "color": "#F49935",
                "color_txt": "#111827",
                "titulo": "Guardar para ubicar paradas",
                "detalle": "Presiona Crear ruta para pasar al mapa y usar + Agregar parada (clic en mapa o en centro).",
                "boxes": ["btn_guardar"],
                "circle": (986, 646),
                "targets": [("btn_guardar", "right_center")],
            },
        ],
    },
    {
        "id": "04_rutas_demo",
        "pagina_kicker": "SECCIÓN 3 · MODO DEMOSTRACIÓN, NAVEGACIÓN PC Y AUDIOS",
        "titulo": "Presentaciones en oficina (?demo=1) y audios .mp3",
        "titulo_video": "Modo demostración (?demo=1), navegación PC y audios",
        "intro": "En reuniones abre rutas.html?demo=1: verás las 5 rutas clicables con mouse en PC, el botón Ayuda demo y la simulación paso a paso.",
        "guion_video": (
            "Para reuniones abre rutas punto html con demo igual uno: tienes las cinco rutas clicables en PC, "
            "el botón Ayuda demo, el desvío tres b en Lo Gallardo y Simular caminata. "
            "Los audios mp3 nuevos van en web barra audios."
        ),
        "archivo_anotado": "anotada_04_rutas_demo.png",
        "anotaciones": [
            {
                "num": "1",
                "color": "#FEEE00",
                "color_txt": "#111827",
                "titulo": "Modo demo, Ayuda demo e idioma",
                "detalle": "Ayuda demo aparece solo con ?demo=1 (nunca en la vista pública de turistas) junto al selector de 9 idiomas.",
                "boxes": ["badge_demo", "union:btn_ayuda_demo+selector_idioma"],
                "circle": (1068, 166),
                "targets": [("union:btn_ayuda_demo+selector_idioma", "bottom_center")],
            },
            {
                "num": "2",
                "color": "#4C67A7",
                "color_txt": "#FEFEFE",
                "titulo": "Barra de 5 rutas con mouse en PC",
                "detalle": "Todas las rutas se seleccionan con un clic en PC; en ventanas angostas aparecen flechas laterales y rueda horizontal.",
                "boxes": ["tabs_rutas"],
                "circle": (260, 166),
                "targets": [("tabs_rutas", "bottom_at_x")],
            },
            {
                "num": "3",
                "color": "#16B7CB",
                "color_txt": "#111827",
                "titulo": "Mapa con paradas y desvío 3b",
                "detalle": "Muestra pines numerados, flechas de sentido y el desvío opcional 3b en Pueblo Típico Lo Gallardo.",
                "boxes": ["pin_desvio"],
                "circle": (1176, 528),
                "targets": [("pin_desvio", "right_center")],
            },
            {
                "num": "4",
                "color": "#F49935",
                "color_txt": "#111827",
                "titulo": "Botón Simular caminata",
                "detalle": "Recorre las paradas con pausa automática sin autoplay y continúa al pulsar Seguir caminata o terminar el audio.",
                "boxes": ["btn_simular"],
                "circle": (950, 566),
                "targets": [("btn_simular", "top_center")],
            },
        ],
    },
]

REGLAS_PRIVACIDAD = [
    "PUBLICAR_WEB.bat aplica lista blanca estricta: bloquea automáticamente .xlsx, .csv, datos/, archivos con RUT y teléfonos o correos internos.",
    "El Excel maestro del catastro se guarda y comparte únicamente por Google Drive interno o correo institucional de la oficina.",
    "Publicar en el sitio web solo prestadores con autorización vigente (Autoriza_Difusion_Municipal = SI) y alojamientos con SERNATUR vigente.",
]

GUION_PRIVACIDAD_CIERRE = (
    "Por último, recuerda la Ley veintiún mil setecientos diecinueve: "
    "PUBLICAR_WEB.bat bloquea automáticamente Excel, csv y datos privados. "
    "El catastro se comparte solo por Drive interno o correo municipal. Gracias equipo."
)


# ================= FUENTES LOCALES (MONTSERRAT) =================
def localizar_fuentes():
    carpetas = [
        BASE_DIR / "fuentes",
        Path("C:/Windows/Fonts"),
        Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts",
    ]
    candidatos = {
        "black": ["Montserrat-Black.ttf", "Montserrat-Bold.ttf"],
        "bold": ["Montserrat-Bold.ttf", "Montserrat-SemiBold.ttf"],
        "regular": ["Montserrat-Regular.ttf"],
        "light": ["Montserrat-Light.ttf", "Montserrat-Regular.ttf"],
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
            raise FileNotFoundError(f"No se encontró la fuente Montserrat ({peso}) en {BASE_DIR / 'fuentes'}.")
        rutas[peso] = encontrado
    return rutas


def registrar_fuentes_pdf(rutas):
    mapa_pdf = {}
    for clave, nombre_pdf in [
        ("black", "Mont-Black"),
        ("bold", "Mont-Bold"),
        ("regular", "Mont-Reg"),
        ("light", "Mont-Light"),
    ]:
        if nombre_pdf not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(nombre_pdf, rutas[clave]))
        mapa_pdf[clave] = nombre_pdf
    return mapa_pdf


# ================= CAPTURA OPCIONAL CON PLAYWRIGHT PYTHON =================
def capturar_si_falta():
    """Usa capturas reales en salidas/manual_capturas/ o las regenera si playwright Python esta instalado."""
    esperadas = {lam["id"] for lam in LAMINAS_CAPTURAS}
    if META_CAPTURAS_JSON.exists():
        meta = json.loads(META_CAPTURAS_JSON.read_text(encoding="utf-8"))
        caps = meta.get("capturas", {})
        if esperadas.issubset(caps.keys()) and all((CAPTURAS_DIR / caps[k]["archivo"]).exists() for k in esperadas):
            return meta

    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError(
            "Faltan capturas reales en salidas/manual_capturas/ y playwright para Python no está instalado. "
            "Ejecuta la captura con Playwright MCP o instala playwright (`pip install playwright && playwright install chromium`)."
        ) from exc

    CAPTURAS_DIR.mkdir(parents=True, exist_ok=True)
    handler = partial(SimpleHTTPRequestHandler, directory=str(WEB_DIR))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    puerto = server.server_address[1]
    hilo = threading.Thread(target=server.serve_forever, daemon=True)
    hilo.start()

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()

            def box_of(sel):
                loc = page.locator(sel).first
                if not loc.is_visible():
                    return None
                b = loc.bounding_box()
                if not b:
                    return None
                return {k: round(b[k]) for k in ("x", "y", "width", "height")}

            meta = {"capturas": {}}
            page.set_viewport_size({"width": 1280, "height": 720})

            page.goto(f"http://127.0.0.1:{puerto}/index.html", wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(400)
            page.screenshot(path=str(CAPTURAS_DIR / "raw_01_catalogo.png"))
            meta["capturas"]["01_catalogo"] = {
                "archivo": "raw_01_catalogo.png",
                "viewport": {"width": 1280, "height": 720},
                "boxes": {
                    "selector_idioma": box_of("#selector-idioma"),
                    "tabs_bloques": box_of("#tabs-bloques"),
                    "controles_grid": box_of(".controles-grid"),
                    "link_rutas": box_of("#link-nav-rutas"),
                },
            }

            page.goto(f"http://127.0.0.1:{puerto}/editor_rutas.html", wait_until="networkidle")
            page.evaluate("localStorage.clear();")
            page.reload(wait_until="networkidle")
            page.wait_for_timeout(900)
            page.screenshot(path=str(CAPTURAS_DIR / "raw_03a_iniciar_nueva_ruta.png"))
            meta["capturas"]["03a_iniciar_nueva_ruta"] = {
                "archivo": "raw_03a_iniciar_nueva_ruta.png",
                "viewport": {"width": 1280, "height": 720},
                "boxes": {
                    "btn_ayuda": box_of("#btn-ayuda-editor"),
                    "btn_nueva_ruta": box_of("#btn-nueva-ruta"),
                    "btn_descargar": box_of("#btn-descargar"),
                },
            }

            page.locator("#btn-modo-libre").click()
            page.wait_for_timeout(700)
            page.screenshot(path=str(CAPTURAS_DIR / "raw_02_editor.png"))
            meta["capturas"]["02_editor"] = {
                "archivo": "raw_02_editor.png",
                "viewport": {"width": 1280, "height": 720},
                "boxes": {
                    "selector_ruta": box_of("#selector-ruta"),
                    "btn_modo_libre": box_of("#btn-modo-libre"),
                    "btn_ayuda": box_of("#btn-ayuda-editor"),
                    "btn_nueva_ruta": box_of("#btn-nueva-ruta"),
                    "btn_descargar": box_of("#btn-descargar"),
                },
            }

            page.locator("#btn-nueva-ruta").click()
            page.wait_for_timeout(300)
            page.screenshot(path=str(CAPTURAS_DIR / "raw_03b_nueva_ruta_modal.png"))
            meta["capturas"]["03b_nueva_ruta_modal"] = {
                "archivo": "raw_03b_nueva_ruta_modal.png",
                "viewport": {"width": 1280, "height": 720},
                "boxes": {
                    "campo_nombre": box_of("#campo-ruta-nombre"),
                    "campo_color": box_of("#campo-ruta-color"),
                    "campo_sector": box_of("#campo-ruta-sector"),
                    "campo_resumen": box_of("#campo-ruta-resumen"),
                    "btn_guardar": box_of("#btn-guardar-dlg-ruta"),
                },
            }

            page.goto(f"http://127.0.0.1:{puerto}/rutas.html?ruta=lo_gallardo&demo=1", wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(1100)
            page.screenshot(path=str(CAPTURAS_DIR / "raw_04_rutas_demo.png"))
            meta["capturas"]["04_rutas_demo"] = {
                "archivo": "raw_04_rutas_demo.png",
                "viewport": {"width": 1280, "height": 720},
                "boxes": {
                    "badge_demo": box_of("#badge-modo-demo"),
                    "btn_ayuda_demo": box_of("#btn-ayuda-demo"),
                    "selector_idioma": box_of("#selector-idioma"),
                    "tabs_rutas": box_of("#tabs-rutas"),
                    "pin_desvio": box_of(".pin-desvio, [class*='desvio']"),
                    "btn_simular": box_of("#btn-simular"),
                },
            }
            browser.close()

        META_CAPTURAS_JSON.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
        return meta
    finally:
        server.shutdown()


# ================= ANOTACION DE CAPTURAS CON PILLOW =================
def hex_a_rgba(hx, alpha=255):
    hx = hx.lstrip("#")
    return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), alpha)


def resolver_box(boxes, key):
    if key.startswith("union:"):
        partes = [boxes[p] for p in key.split(":", 1)[1].split("+") if boxes.get(p)]
        if not partes:
            raise ValueError(f"No se encontraron boundingBoxes para {key}")
        x1 = min(b["x"] for b in partes)
        y1 = min(b["y"] for b in partes)
        x2 = max(b["x"] + b["width"] for b in partes)
        y2 = max(b["y"] + b["height"] for b in partes)
        return {"x": x1, "y": y1, "width": x2 - x1, "height": y2 - y1}
    b = boxes.get(key)
    if not b:
        raise ValueError(f"No se encontró boundingBox real para '{key}'")
    return b


def punto_ancla_box(b, lado, origen=None, pad=5):
    x1, y1 = b["x"] - pad, b["y"] - pad
    x2, y2 = b["x"] + b["width"] + pad, b["y"] + b["height"] + pad
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    ox = origen[0] if origen else cx
    ox_clamp = max(x1 + 16, min(x2 - 16, ox))
    mapa = {
        "top_center": (cx, y1),
        "bottom_center": (cx, y2),
        "bottom_at_x": (ox_clamp, y2),
        "top_at_x": (ox_clamp, y1),
        "left_center": (x1, cy),
        "right_center": (x2, cy),
        "bottom_left": (x1 + 14, y2),
        "bottom_right": (x2 - 14, y2),
        "top_right": (x2 - 14, y1),
        "top_left": (x1 + 14, y1),
    }
    return mapa[lado]


def dibujar_flecha(draw, p1, p2, color_hex, escala=2):
    x1, y1 = p1[0] * escala, p1[1] * escala
    x2, y2 = p2[0] * escala, p2[1] * escala
    dx, dy = x2 - x1, y2 - y1
    dist = math.hypot(dx, dy)
    if dist < 12:
        return
    ux, uy = dx / dist, dy / dist

    r_origen = 20 * escala
    largo_punta = 15 * escala
    ancho_punta = 7.5 * escala
    sx, sy = x1 + ux * r_origen, y1 + uy * r_origen
    bx, by = x2 - ux * (largo_punta * 0.85), y2 - uy * (largo_punta * 0.85)

    draw.line([(sx, sy), (bx, by)], fill=hex_a_rgba("#FEFEFE", 235), width=int(7.5 * escala))
    draw.line([(sx, sy), (bx, by)], fill=hex_a_rgba(color_hex, 255), width=int(4.2 * escala))

    px, py = -uy, ux
    punta = [
        (x2, y2),
        (x2 - ux * largo_punta + px * ancho_punta, y2 - uy * largo_punta + py * ancho_punta),
        (x2 - ux * largo_punta - px * ancho_punta, y2 - uy * largo_punta - py * ancho_punta),
    ]
    punta_halo = [
        (x2 + ux * (2 * escala), y2 + uy * (2 * escala)),
        (x2 - ux * (largo_punta + 2 * escala) + px * (ancho_punta + 2.5 * escala), y2 - uy * (largo_punta + 2 * escala) + py * (ancho_punta + 2.5 * escala)),
        (x2 - ux * (largo_punta + 2 * escala) - px * (ancho_punta + 2.5 * escala), y2 - uy * (largo_punta + 2 * escala) - py * (ancho_punta + 2.5 * escala)),
    ]
    draw.polygon(punta_halo, fill=hex_a_rgba("#FEFEFE", 235))
    draw.polygon(punta, fill=hex_a_rgba(color_hex, 255))


def anotar_captura(lamina, meta_cap, rutas_fuentes):
    escala = 2
    src_path = CAPTURAS_DIR / meta_cap["archivo"]
    img = Image.open(src_path).convert("RGBA")
    img_hi = img.resize((img.width * escala, img.height * escala), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", img_hi.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    boxes = meta_cap["boxes"]

    font_num = ImageFont.truetype(rutas_fuentes["black"], int(22 * escala))
    pad = 5

    for an in lamina["anotaciones"]:
        color_hex = an["color"]
        for box_key in an["boxes"]:
            b = resolver_box(boxes, box_key)
            r = [
                (b["x"] - pad) * escala,
                (b["y"] - pad) * escala,
                (b["x"] + b["width"] + pad) * escala,
                (b["y"] + b["height"] + pad) * escala,
            ]
            draw.rounded_rectangle(
                [r[0] - 2 * escala, r[1] - 2 * escala, r[2] + 2 * escala, r[3] + 2 * escala],
                radius=10 * escala,
                outline=hex_a_rgba("#FEFEFE", 235),
                width=int(6 * escala),
            )
            draw.rounded_rectangle(
                r,
                radius=8 * escala,
                outline=hex_a_rgba(color_hex, 255),
                width=int(3.6 * escala),
            )

    for an in lamina["anotaciones"]:
        cx, cy = an["circle"]
        for box_key, lado in an["targets"]:
            b = resolver_box(boxes, box_key)
            tx, ty = punto_ancla_box(b, lado, origen=(cx, cy), pad=pad + 2)
            dibujar_flecha(draw, (cx, cy), (tx, ty), an["color"], escala=escala)

    for an in lamina["anotaciones"]:
        cx, cy = an["circle"]
        r = 21 * escala
        x0, y0, x1, y1 = cx * escala - r, cy * escala - r, cx * escala + r, cy * escala + r
        draw.ellipse([x0 - 3 * escala, y0 - 3 * escala, x1 + 3 * escala, y1 + 3 * escala], fill=hex_a_rgba("#FEFEFE", 245))
        draw.ellipse([x0, y0, x1, y1], fill=hex_a_rgba(an["color"], 255), outline=hex_a_rgba("#111827", 230), width=int(2 * escala))
        bbox = draw.textbbox((0, 0), an["num"], font=font_num)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        tx = cx * escala - tw / 2 - bbox[0]
        ty = cy * escala - th / 2 - bbox[1]
        draw.text((tx, ty), an["num"], font=font_num, fill=hex_a_rgba(an["color_txt"], 255))

    final = Image.alpha_composite(img_hi, overlay).convert("RGB")
    out_path = CAPTURAS_DIR / lamina["archivo_anotado"]
    final.save(out_path, "PNG", optimize=True)
    return out_path


# ================= UTILIDADES DE DIBUJO REPORTLAB =================
def c_hex(hx):
    return colors.HexColor(hx)


def envolver_texto(texto, fuente, tam, max_w):
    palabras = str(texto).split()
    lineas, actual = [], ""
    for p in palabras:
        cand = f"{actual} {p}".strip() if actual else p
        if stringWidth(cand, fuente, tam) <= max_w:
            actual = cand
        else:
            if actual:
                lineas.append(actual)
            if stringWidth(p, fuente, tam) > max_w:
                trozo = ""
                for ch in p:
                    if stringWidth(trozo + ch, fuente, tam) <= max_w:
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


def dibujar_franja_territorio(c, x, y, w, h=1.8 * mm):
    colores_franja = [PALETA["naranja"], PALETA["cian"], PALETA["rosa"], PALETA["oliva"]]
    tramo = w / 4.0
    for idx, col in enumerate(colores_franja):
        c.setFillColor(c_hex(col))
        c.rect(x + idx * tramo, y, tramo + 0.2, h, stroke=0, fill=1)


def dibujar_cabecera_pagina(c, fuentes, pagina_num, total_pags, kicker):
    w_pag, h_pag = A4
    m = 16 * mm
    c.setFillColor(c_hex(PALETA["azul_inst"]))
    c.rect(0, h_pag - 9 * mm, w_pag, 9 * mm, stroke=0, fill=1)
    dibujar_franja_territorio(c, 0, h_pag - 10.4 * mm, w_pag, 1.4 * mm)

    c.setFillColor(c_hex(PALETA["blanco"]))
    c.setFont(fuentes["bold"], 7.5)
    c.drawString(m, h_pag - 6.2 * mm, "OFICINA DE TURISMO · SAN ANTONIO 2026-2027")
    c.setFont(fuentes["light"], 7.5)
    c.drawRightString(w_pag - m, h_pag - 6.2 * mm, f"Manual Visual de Operación  |  Página {pagina_num} de {total_pags}")

    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(0.5)
    c.line(m, 12 * mm, w_pag - m, 12 * mm)
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 7.2)
    c.drawString(m, 8 * mm, "Ilustre Municipalidad de San Antonio · Herencia costera y memoria del litoral · Uso interno oficina")
    c.drawRightString(w_pag - m, 8 * mm, f"{pagina_num} / {total_pags}")

    y_top = h_pag - 18 * mm
    c.setFillColor(c_hex(PALETA["azul_inst"]))
    c.setFont(fuentes["bold"], 8)
    c.drawString(m, y_top, kicker)
    return y_top - 6.5 * mm


def dibujar_diagrama_flujo(c, fuentes, flujo, x, y_top, w):
    """Dibuja un diagrama vectorial limpio de 4 cajas con flechas."""
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 11.5)
    c.drawString(x, y_top, flujo["titulo"])
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 8.6)
    c.drawString(x, y_top - 4.8 * mm, flujo["subtitulo"])

    box_top = y_top - 9.5 * mm
    box_h = 42 * mm
    gap = 5.5 * mm
    n = len(flujo["pasos"])
    box_w = (w - gap * (n - 1)) / n

    for idx, paso in enumerate(flujo["pasos"]):
        bx = x + idx * (box_w + gap)
        by = box_top - box_h

        c.setFillColor(c_hex(PALETA["blanco"]))
        c.setStrokeColor(c_hex(PALETA["borde"]))
        c.setLineWidth(0.8)
        c.roundRect(bx, by, box_w, box_h, 3 * mm, stroke=1, fill=1)

        c.setFillColor(c_hex(paso["color"]))
        c.roundRect(bx, by + box_h - 3.2 * mm, box_w, 3.2 * mm, 1.5 * mm, stroke=0, fill=1)
        c.rect(bx, by + box_h - 3.2 * mm, box_w, 1.6 * mm, stroke=0, fill=1)

        r_c = 3.6 * mm
        cx, cy = bx + 6.5 * mm, by + box_h - 9.2 * mm
        c.setFillColor(c_hex(paso["color"]))
        c.circle(cx, cy, r_c, stroke=0, fill=1)
        c.setFillColor(c_hex(paso["color_txt"]))
        c.setFont(fuentes["black"], 8.5)
        c.drawCentredString(cx, cy - 2.9, paso["num"])

        c.setFillColor(c_hex(PALETA["texto"]))
        c.setFont(fuentes["bold"], 8.2)
        lineas_t = envolver_texto(paso["titulo"], fuentes["bold"], 8.2, box_w - 6 * mm)
        ty = by + box_h - 17 * mm
        for ln in lineas_t[:2]:
            c.drawString(bx + 3 * mm, ty, ln)
            ty -= 3.6 * mm

        c.setFillColor(c_hex(PALETA["texto_sec"]))
        c.setFont(fuentes["regular"], 6.8)
        lineas_d = envolver_texto(paso["detalle"], fuentes["regular"], 6.8, box_w - 5.2 * mm)
        dy = ty - 1.2 * mm
        for ln in lineas_d[:5]:
            c.drawString(bx + 2.6 * mm, dy, ln)
            dy -= 3.3 * mm

        if idx < n - 1:
            ax1 = bx + box_w + 0.9 * mm
            ax2 = bx + box_w + gap - 1.1 * mm
            ay = by + box_h * 0.5
            c.setStrokeColor(c_hex(PALETA["azul_inst"]))
            c.setFillColor(c_hex(PALETA["azul_inst"]))
            c.setLineWidth(1.4)
            c.line(ax1, ay, ax2 - 1.4 * mm, ay)
            p = c.beginPath()
            p.moveTo(ax2, ay)
            p.lineTo(ax2 - 2.2 * mm, ay + 1.4 * mm)
            p.lineTo(ax2 - 2.2 * mm, ay - 1.4 * mm)
            p.close()
            c.drawPath(p, stroke=0, fill=1)

    return box_top - box_h


def dibujar_leyenda_numerada(c, fuentes, anotaciones, x, y_top, w, columnas=1, compacto=False):
    """Dibuja tarjetas sobrias de leyenda con circulo numerado 1..N sin desbordes."""
    gap_x = 3.6 * mm if compacto else 4 * mm
    gap_y = 2.6 * mm if compacto else 3.2 * mm
    col_w = (w - gap_x * (columnas - 1)) / columnas
    filas = math.ceil(len(anotaciones) / columnas)
    tam_t = 8.0 if compacto else (8.4 if columnas >= 3 else 8.8)
    tam_d = 7.4 if compacto else (7.7 if columnas >= 3 else 8.0)
    txt_w = col_w - 13.5 * mm

    prep = []
    for an in anotaciones:
        lt = envolver_texto(an["titulo"], fuentes["bold"], tam_t, txt_w)
        ld = envolver_texto(an["detalle"], fuentes["regular"], tam_d, txt_w)
        lh_t = 3.5 * mm if compacto else 3.8 * mm
        lh_d = 3.2 * mm if compacto else 3.5 * mm
        h_item = max(12.5 * mm if compacto else 14 * mm, 5.4 * mm + len(lt) * lh_t + len(ld) * lh_d + 2.2 * mm)
        prep.append((an, lt, ld, h_item, lh_t, lh_d))

    y_cursor = y_top
    for f in range(filas):
        grupo = prep[f * columnas:(f + 1) * columnas]
        h_fila = max(item[3] for item in grupo)
        for col_idx, (an, lt, ld, _, lh_t, lh_d) in enumerate(grupo):
            ix = x + col_idx * (col_w + gap_x)
            iy = y_cursor - h_fila
            c.setFillColor(c_hex(PALETA["fondo"]))
            c.setStrokeColor(c_hex(PALETA["borde"]))
            c.setLineWidth(0.7)
            c.roundRect(ix, iy, col_w, h_fila, 2.5 * mm, stroke=1, fill=1)

            r_c = 3.3 * mm if compacto else 3.6 * mm
            cx, cy = ix + 5.8 * mm, iy + h_fila - 6.2 * mm
            c.setFillColor(c_hex(an["color"]))
            c.setStrokeColor(c_hex(PALETA["texto"]))
            c.setLineWidth(0.6)
            c.circle(cx, cy, r_c, stroke=1, fill=1)
            c.setFillColor(c_hex(an["color_txt"]))
            c.setFont(fuentes["black"], 8.0 if compacto else 8.4)
            c.drawCentredString(cx, cy - 2.6, an["num"])

            c.setFillColor(c_hex(PALETA["texto"]))
            c.setFont(fuentes["bold"], tam_t)
            ty = iy + h_fila - 5.2 * mm
            for ln in lt:
                c.drawString(ix + 11.4 * mm, ty, ln)
                ty -= lh_t

            c.setFillColor(c_hex(PALETA["texto_sec"]))
            c.setFont(fuentes["regular"], tam_d)
            ty -= 0.3 * mm
            for ln in ld:
                c.drawString(ix + 11.4 * mm, ty, ln)
                ty -= lh_d
        y_cursor -= (h_fila + gap_y)
    return y_cursor


def dibujar_imagen_enmarcada(c, img_path, x, y_top, w, h):
    y = y_top - h
    c.setFillColor(c_hex(PALETA["blanco"]))
    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(1.0)
    c.roundRect(x - 1 * mm, y - 1 * mm, w + 2 * mm, h + 2 * mm, 3 * mm, stroke=1, fill=1)
    c.drawImage(str(img_path), x, y, width=w, height=h, preserveAspectRatio=True, mask="auto")
    return y


# ================= CONSTRUCCION DEL PDF (6 PAGINAS EQUILIBRADAS) =================
def generar_pdf(rutas_anotadas, fuentes):
    ARCHIVO_PDF_SALIDA.parent.mkdir(parents=True, exist_ok=True)
    c = canvas.Canvas(str(ARCHIVO_PDF_SALIDA), pagesize=A4, invariant=1)
    c.setTitle("Manual Visual de Operación · Oficina de Turismo San Antonio 2026-2027")
    c.setAuthor("Oficina de Turismo · Ilustre Municipalidad de San Antonio")
    c.setSubject("Guía operativa para actualizar catálogo de prestadores y rutas audioguiadas sin VS Code")

    w_pag, h_pag = A4
    m = 16 * mm
    usable_w = w_pag - 2 * m
    total_pags = 6
    img_h_std = usable_w * (720.0 / 1280.0)

    # ---------------- PAGINA 1: PORTADA + ACCESOS + FLUJO EXCEL ----------------
    hero_h = 56 * mm
    c.setFillColor(c_hex(PALETA["azul_inst"]))
    c.rect(0, h_pag - hero_h, w_pag, hero_h, stroke=0, fill=1)
    dibujar_franja_territorio(c, 0, h_pag - hero_h - 2.4 * mm, w_pag, 2.4 * mm)

    c.setFillColor(c_hex(PALETA["amarillo_inst"]))
    c.setFont(fuentes["bold"], 8.5)
    c.drawString(m, h_pag - 14 * mm, GUIA_METADATA["kicker"])

    c.setFillColor(c_hex(PALETA["blanco"]))
    c.setFont(fuentes["black"], 24)
    c.drawString(m, h_pag - 27 * mm, GUIA_METADATA["titulo"])

    c.setFont(fuentes["light"], 10.5)
    for idx, ln in enumerate(envolver_texto(GUIA_METADATA["subtitulo"], fuentes["light"], 10.5, usable_w)):
        c.drawString(m, h_pag - 36 * mm - idx * 4.8 * mm, ln)

    c.setFillColor(c_hex("#DDE6F7"))
    c.setFont(fuentes["bold"], 8.5)
    c.drawString(m, h_pag - 50 * mm, f"{GUIA_METADATA['concepto']}  ·  Temporada 2026-2027")

    y = h_pag - hero_h - 12 * mm
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 11.5)
    c.drawString(m, y, "Accesos oficiales del equipo")
    y -= 4 * mm

    fila_h = 8.4 * mm
    card_h = len(GUIA_METADATA["enlaces"]) * fila_h + 6 * mm
    c.setFillColor(c_hex(PALETA["fondo"]))
    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(0.8)
    c.roundRect(m, y - card_h, usable_w, card_h, 3 * mm, stroke=1, fill=1)

    ey = y - 8 * mm
    for idx, (etiqueta, url) in enumerate(GUIA_METADATA["enlaces"]):
        c.setFillColor(c_hex(PALETA["texto"]))
        c.setFont(fuentes["bold"], 8.4)
        c.drawString(m + 4 * mm, ey, etiqueta)

        c.setFillColor(c_hex(PALETA["azul_inst"]))
        c.setFont(fuentes["regular"], 8.0)
        url_x = m + 64 * mm
        c.drawString(url_x, ey, url)
        uw = stringWidth(url, fuentes["regular"], 8.0)
        c.linkURL(url, (url_x, ey - 2, url_x + uw, ey + 8), relative=0)

        if idx < len(GUIA_METADATA["enlaces"]) - 1:
            c.setStrokeColor(c_hex(PALETA["borde"]))
            c.setLineWidth(0.4)
            c.line(m + 4 * mm, ey - 2.6 * mm, m + usable_w - 4 * mm, ey - 2.6 * mm)
        ey -= fila_h

    y_flujo = y - card_h - 12 * mm
    y_fin_flujo = dibujar_diagrama_flujo(c, fuentes, FLUJO_CATALOGO_EXCEL, m, y_flujo, usable_w)

    y_notas = y_fin_flujo - 9 * mm
    notas_h = 50 * mm
    c.setFillColor(c_hex(PALETA["blanco"]))
    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(0.8)
    c.roundRect(m, y_notas - notas_h, usable_w, notas_h, 3 * mm, stroke=1, fill=1)
    c.setFillColor(c_hex(PALETA["azul_inst"]))
    c.rect(m, y_notas - notas_h, 2.5 * mm, notas_h, stroke=0, fill=1)

    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 10)
    c.drawString(m + 6 * mm, y_notas - 7.5 * mm, "Qué actualiza ACTUALIZAR_CATALOGO.bat automáticamente")

    bullets_p1 = [
        ("Catálogo web público (web\\index.html):", "se publica en línea con doble clic en PUBLICAR_WEB.bat (sin entrar a GitHub web)."),
        ("PDF interactivo y carruseles (salidas\\):", "listos para enviar por WhatsApp, correo o publicar en Instagram (1080x1350 px)."),
        ("Filtro de privacidad automático:", "solo salen prestadores con Autoriza_Difusion_Municipal = SI y alojamientos con SERNATUR vigente."),
        ("Si aparece un error al ejecutar:", "cierra Excel y el PDF anterior antes de volver a hacer doble clic en ACTUALIZAR_CATALOGO.bat."),
    ]
    by = y_notas - 14.2 * mm
    for tit, desc in bullets_p1:
        c.setFillColor(c_hex(PALETA["naranja"]))
        c.circle(m + 7.5 * mm, by + 1.1 * mm, 1.2 * mm, stroke=0, fill=1)
        c.setFillColor(c_hex(PALETA["texto"]))
        c.setFont(fuentes["bold"], 8.1)
        c.drawString(m + 10.5 * mm, by, tit)
        tw = stringWidth(tit + " ", fuentes["bold"], 8.1)
        c.setFillColor(c_hex(PALETA["texto_sec"]))
        c.setFont(fuentes["regular"], 7.9)
        if stringWidth(desc, fuentes["regular"], 7.9) <= usable_w - 14 * mm - tw:
            c.drawString(m + 10.5 * mm + tw, by, desc)
            by -= 8.0 * mm
        else:
            lineas = envolver_texto(desc, fuentes["regular"], 7.9, usable_w - 14 * mm)
            by -= 3.7 * mm
            for ln in lineas:
                c.drawString(m + 10.5 * mm, by, ln)
                by -= 3.6 * mm
            by -= 1.6 * mm

    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(0.5)
    c.line(m, 12 * mm, w_pag - m, 12 * mm)
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 7.2)
    c.drawString(m, 8 * mm, "Ilustre Municipalidad de San Antonio · Herencia costera y memoria del litoral · Uso interno oficina")
    c.drawRightString(w_pag - m, 8 * mm, f"1 / {total_pags}")
    c.showPage()

    # ---------------- PAGINA 2: LAMINA 1 (CATALOGO PUBLICO) ----------------
    lam1 = LAMINAS_CAPTURAS[0]
    y = dibujar_cabecera_pagina(c, fuentes, 2, total_pags, lam1["pagina_kicker"])
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 15)
    c.drawString(m, y, lam1["titulo"])
    y -= 5.8 * mm
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 9.2)
    for ln in envolver_texto(lam1["intro"], fuentes["light"], 9.2, usable_w):
        c.drawString(m, y, ln)
        y -= 4.2 * mm

    y -= 3 * mm
    y = dibujar_imagen_enmarcada(c, rutas_anotadas[lam1["id"]], m, y, usable_w, img_h_std) - 8 * mm
    y = dibujar_leyenda_numerada(c, fuentes, lam1["anotaciones"], m, y, usable_w, columnas=1)

    y -= 3 * mm
    c.setFillColor(c_hex(PALETA["superficie"]))
    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(0.7)
    c.roundRect(m, y - 22 * mm, usable_w, 22 * mm, 2.5 * mm, stroke=1, fill=1)
    c.setFillColor(c_hex(PALETA["azul_inst"]))
    c.setFont(fuentes["bold"], 8.6)
    c.drawString(m + 4 * mm, y - 6.5 * mm, "Checklist rápido antes de publicar con PUBLICAR_WEB.bat:")
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["regular"], 8.0)
    c.drawString(m + 4 * mm, y - 12 * mm, "- Abre VER_WEB_LOCAL.bat y confirma que los nuevos prestadores aparecen al buscarlos por nombre o sector.")
    c.drawString(m + 4 * mm, y - 17 * mm, "- Comprueba que no aparezca ningún dato interno y ejecuta PUBLICAR_WEB.bat (escribe SI para confirmar).")
    c.showPage()

    # ---------------- PAGINA 3: LAMINA 2 (EDITOR VISUAL DE RUTAS) ----------------
    lam2 = LAMINAS_CAPTURAS[1]
    y = dibujar_cabecera_pagina(c, fuentes, 3, total_pags, lam2["pagina_kicker"])
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 15)
    c.drawString(m, y, lam2["titulo"])
    y -= 5.8 * mm
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 9.2)
    for ln in envolver_texto(lam2["intro"], fuentes["light"], 9.2, usable_w):
        c.drawString(m, y, ln)
        y -= 4.2 * mm

    y -= 3 * mm
    y = dibujar_imagen_enmarcada(c, rutas_anotadas[lam2["id"]], m, y, usable_w, img_h_std) - 8 * mm
    y = dibujar_leyenda_numerada(c, fuentes, lam2["anotaciones"], m, y, usable_w, columnas=2)

    y -= 4 * mm
    c.setFillColor(c_hex(PALETA["alerta_bg"]))
    c.setStrokeColor(c_hex(PALETA["naranja"]))
    c.setLineWidth(0.9)
    c.roundRect(m, y - 24 * mm, usable_w, 24 * mm, 2.5 * mm, stroke=1, fill=1)
    c.setFillColor(c_hex(PALETA["alerta_txt"]))
    c.setFont(fuentes["bold"], 8.6)
    c.drawString(m + 4 * mm, y - 6.5 * mm, "Memoria automática del editor en tu navegador")
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["regular"], 8.0)
    for idx, ln in enumerate(envolver_texto(
        "Cada cambio se guarda automáticamente como borrador en el navegador aunque cierres la pestaña. "
        "Si deseas descartar pruebas y volver al archivo oficial, usa el botón Restaurar desde rutas_datos.js en el panel izquierdo.",
        fuentes["regular"], 8.0, usable_w - 8 * mm
    )):
        c.drawString(m + 4 * mm, y - 12 * mm - idx * 4.0 * mm, ln)
    c.showPage()

    # ---------------- PAGINA 4: LAMINA 3A (PASO 1: INICIAR + NUEVA RUTA Y AYUDA) ----------------
    lam3a = LAMINAS_CAPTURAS[2]
    y = dibujar_cabecera_pagina(c, fuentes, 4, total_pags, lam3a["pagina_kicker"])
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 15)
    c.drawString(m, y, lam3a["titulo"])
    y -= 5.8 * mm
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 9.2)
    for ln in envolver_texto(lam3a["intro"], fuentes["light"], 9.2, usable_w):
        c.drawString(m, y, ln)
        y -= 4.2 * mm

    y -= 3 * mm
    y = dibujar_imagen_enmarcada(c, rutas_anotadas[lam3a["id"]], m, y, usable_w, img_h_std) - 8 * mm
    y = dibujar_leyenda_numerada(c, fuentes, lam3a["anotaciones"], m, y, usable_w, columnas=1)

    y -= 4 * mm
    c.setFillColor(c_hex(PALETA["superficie"]))
    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(0.7)
    c.roundRect(m, y - 28 * mm, usable_w, 28 * mm, 2.5 * mm, stroke=1, fill=1)
    c.setFillColor(c_hex(PALETA["azul_inst"]))
    c.setFont(fuentes["bold"], 8.8)
    c.drawString(m + 4.5 * mm, y - 6.8 * mm, "Qué ocurre después de hacer clic en + Nueva ruta")
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["regular"], 8.0)
    notas_3a = [
        "1. Se abre el formulario mostrado en la página siguiente para definir nombre, color oficial, sector y resumen.",
        "2. Al guardar, la ruta queda seleccionada en modo Trazo libre con dos paradas iniciales editables y botón + Agregar parada.",
        "3. Las cinco rutas oficiales originales (26 audios en español, 3 paradas sin audio y desvío 3b) permanecen intactas.",
    ]
    ny = y - 12.2 * mm
    for ln in notas_3a:
        c.drawString(m + 4.5 * mm, ny, ln)
        ny -= 5.0 * mm
    c.showPage()

    # ---------------- PAGINA 5: LAMINA 3B (MODAL + NUEVA RUTA) + FLUJO PUBLICAR WEB ----------------
    lam3b = LAMINAS_CAPTURAS[3]
    y = dibujar_cabecera_pagina(c, fuentes, 5, total_pags, lam3b["pagina_kicker"])
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 15)
    c.drawString(m, y, lam3b["titulo"])
    y -= 5.6 * mm
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 9.0)
    for ln in envolver_texto(lam3b["intro"], fuentes["light"], 9.0, usable_w):
        c.drawString(m, y, ln)
        y -= 4.0 * mm

    y -= 2.5 * mm
    img_h_p5 = 94 * mm
    img_w_p5 = img_h_p5 * (1280.0 / 720.0)
    img_x_p5 = m + (usable_w - img_w_p5) / 2.0
    y = dibujar_imagen_enmarcada(c, rutas_anotadas[lam3b["id"]], img_x_p5, y, img_w_p5, img_h_p5) - 6.5 * mm
    y = dibujar_leyenda_numerada(c, fuentes, lam3b["anotaciones"], m, y, usable_w, columnas=3)

    y -= 4 * mm
    dibujar_diagrama_flujo(c, fuentes, FLUJO_PUBLICAR_WEB, m, y, usable_w)
    c.showPage()

    # ---------------- PAGINA 6: LAMINA 4 (DEMO PC + 5 RUTAS) + AUDIOS + PRIVACIDAD ----------------
    lam4 = LAMINAS_CAPTURAS[4]
    y = dibujar_cabecera_pagina(c, fuentes, 6, total_pags, lam4["pagina_kicker"])
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 14.5)
    c.drawString(m, y, lam4["titulo"])
    y -= 5.4 * mm
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["light"], 8.8)
    for ln in envolver_texto(lam4["intro"], fuentes["light"], 8.8, usable_w):
        c.drawString(m, y, ln)
        y -= 3.9 * mm

    y -= 2.0 * mm
    img_h_p6 = 86 * mm
    img_w_p6 = img_h_p6 * (1280.0 / 720.0)
    img_x_p6 = m + (usable_w - img_w_p6) / 2.0
    y = dibujar_imagen_enmarcada(c, rutas_anotadas[lam4["id"]], img_x_p6, y, img_w_p6, img_h_p6) - 5.5 * mm
    y = dibujar_leyenda_numerada(c, fuentes, lam4["anotaciones"], m, y, usable_w, columnas=2, compacto=True)

    # Bloque compacto de audios nuevos
    y -= 2.0 * mm
    aud_h = 26 * mm
    c.setFillColor(c_hex(PALETA["blanco"]))
    c.setStrokeColor(c_hex(PALETA["borde"]))
    c.setLineWidth(0.8)
    c.roundRect(m, y - aud_h, usable_w, aud_h, 2.5 * mm, stroke=1, fill=1)
    c.setFillColor(c_hex(PALETA["cian"]))
    c.rect(m, y - aud_h, 2.5 * mm, aud_h, stroke=0, fill=1)
    c.setFillColor(c_hex(PALETA["texto"]))
    c.setFont(fuentes["black"], 9.2)
    c.drawString(m + 6 * mm, y - 6.5 * mm, "Dónde guardar audios nuevos (.mp3)")
    c.setFillColor(c_hex(PALETA["texto_sec"]))
    c.setFont(fuentes["regular"], 7.9)
    c.drawString(m + 6 * mm, y - 12.0 * mm, "- Guarda los audios .mp3 en web/audios/<ruta>/ (ej. web/audios/san_antonio/) y publica con PUBLICAR_WEB.bat.")
    c.drawString(m + 6 * mm, y - 16.8 * mm, "- Escribe esa misma ruta relativa en el campo Audio de la parada en editor_rutas.html.")
    c.drawString(m + 6 * mm, y - 21.6 * mm, "- Si una parada aún no tiene grabación, deja el campo vacío (null): se mostrará el relato escrito sin errores.")

    # Recuadro destacado: Privacidad obligatoria (Ley 21.719)
    priv_top = y - aud_h - 4.5 * mm
    priv_h = 44 * mm
    c.setFillColor(c_hex(PALETA["alerta_bg"]))
    c.setStrokeColor(c_hex(PALETA["naranja"]))
    c.setLineWidth(1.4)
    c.roundRect(m, priv_top - priv_h, usable_w, priv_h, 3 * mm, stroke=1, fill=1)
    c.setFillColor(c_hex(PALETA["azul_inst"]))
    c.rect(m, priv_top - priv_h, 3.2 * mm, priv_h, stroke=0, fill=1)

    c.setFillColor(c_hex(PALETA["alerta_txt"]))
    c.setFont(fuentes["black"], 10.2)
    c.drawString(m + 6.5 * mm, priv_top - 7.2 * mm, "SECCIÓN 4 · PRIVACIDAD OBLIGATORIA (LEY 21.719)")

    py = priv_top - 13.8 * mm
    for regla in REGLAS_PRIVACIDAD:
        c.setFillColor(c_hex(PALETA["azul_inst"]))
        c.circle(m + 7.8 * mm, py + 1.1 * mm, 1.2 * mm, stroke=0, fill=1)
        c.setFillColor(c_hex(PALETA["texto"]))
        c.setFont(fuentes["regular"], 8.0)
        for ln in envolver_texto(regla, fuentes["regular"], 8.0, usable_w - 14 * mm):
            c.drawString(m + 10.8 * mm, py, ln)
            py -= 3.6 * mm
        py -= 1.8 * mm

    c.showPage()
    c.save()
    return total_pags


# ================= VERIFICACION AUTOMATICA (PRIVACIDAD Y REGLAS) =================
def verificar_pdf_manual(total_pags):
    assert "#87BC70" not in " ".join(PALETA.values()).upper(), "Error: color prohibido #87BC70 en paleta."
    from pypdf import PdfReader

    reader = PdfReader(str(ARCHIVO_PDF_SALIDA))
    assert len(reader.pages) == total_pags, f"Páginas esperadas {total_pags}, encontradas {len(reader.pages)}."
    texto_total = "\n".join((p.extract_text() or "") for p in reader.pages)
    assert not re.findall(r"\b\d{1,2}\.\d{3}\.\d{3}-[0-9Kk]\b", texto_total), "Error crítico: posible RUT en el manual PDF."
    emojis = re.findall(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", texto_total)
    assert len(emojis) == 0, f"Error unslop: emojis encontrados en PDF: {set(emojis)}"
    n_links = sum(
        1 for p in reader.pages for a in (p.get("/Annots") or [])
        if a.get_object().get("/Subtype") == "/Link"
    )
    assert n_links >= 4, f"Error: se esperaban enlaces clicables en portada, encontrados {n_links}."
    for obsoleto in ("add file", "upload files", "commit changes"):
        assert obsoleto not in texto_total.lower(), f"Error: referencia obsoleta de GitHub web ('{obsoleto}') encontrada en PDF."
    print(f"[VERIFICADO] Manual PDF auditado: {len(reader.pages)} páginas, 0 fugas de RUT, 0 emojis, {n_links} enlaces activos.")


def main():
    rutas_fuentes = localizar_fuentes()
    fuentes_pdf = registrar_fuentes_pdf(rutas_fuentes)
    meta = capturar_si_falta()

    rutas_anotadas = {}
    for lamina in LAMINAS_CAPTURAS:
        meta_cap = meta["capturas"][lamina["id"]]
        rutas_anotadas[lamina["id"]] = anotar_captura(lamina, meta_cap, rutas_fuentes)

    total_pags = generar_pdf(rutas_anotadas, fuentes_pdf)
    verificar_pdf_manual(total_pags)
    print(f"Manual visual PDF generado -> {ARCHIVO_PDF_SALIDA}")
    return rutas_anotadas


if __name__ == "__main__":
    main()
