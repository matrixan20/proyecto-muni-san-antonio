"""Pipeline multi-idioma idempotente para Turismo San Antonio (cruceros 2026-2027).

Uso:
    python scripts/generar_multiidioma.py --idiomas en,pt
    python scripts/generar_multiidioma.py --idiomas en,pt --solo-catalogo --forzar
    python scripts/generar_multiidioma.py --idiomas todos
    python scripts/generar_multiidioma.py --idiomas en --forzar

Que genera por cada idioma `<lang>`:
1. `web/i18n/rutas_<lang>.json`: cadenas de UI de rutas.html + rutas/paradas/desvio traducidos
   y enlaces relativos a `audios/i18n/<lang>/<id_ruta>/<orden>.mp3` (`null` en `parque_pineo`).
2. `web/i18n/catalogo_<lang>.json`: cadenas de UI de index.html + diccionario de bloques,
   rubros, subtipos y atributos (sin traducir nombres propios de locales ni direcciones).
3. `web/audios/i18n/<lang>/<id_ruta>/<orden>.mp3`: 26 audios neuronales (`edge-tts`)
   comprimidos a 48 kbps mono 24 kHz con `ffmpeg` / `imageio-ffmpeg`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

try:
    import edge_tts
except ImportError:
    edge_tts = None

try:
    import requests
except ImportError:
    requests = None

try:
    from deep_translator import GoogleTranslator
except ImportError:
    GoogleTranslator = None

if requests is None and GoogleTranslator is None:
    print("ERROR: Falta 'deep-translator' o 'requests'. Instala con: pip install deep-translator", file=sys.stderr)
    raise SystemExit(1)

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB_DIR = ROOT / "web"
RUTAS_JS_PATH = WEB_DIR / "rutas_datos.js"
INDEX_HTML_PATH = WEB_DIR / "index.html"
I18N_DIR = WEB_DIR / "i18n"
AUDIOS_I18N_DIR = (WEB_DIR / "audios" / "i18n").resolve()

BITRATE_AUDIO = "48k"
SAMPLE_RATE_HZ = 24000

IDIOMAS_CONFIG = {
    "en": {"nombre": "English", "codigo_tr": "en", "voz": "en-US-AriaNeural"},
    "pt": {"nombre": "Português", "codigo_tr": "pt", "voz": "pt-BR-FranciscaNeural"},
    "fr": {"nombre": "Français", "codigo_tr": "fr", "voz": "fr-FR-DeniseNeural"},
    "it": {"nombre": "Italiano", "codigo_tr": "it", "voz": "it-IT-ElsaNeural"},
    "de": {"nombre": "Deutsch", "codigo_tr": "de", "voz": "de-DE-KatjaNeural"},
    "zh": {"nombre": "中文", "codigo_tr": "zh-CN", "voz": "zh-CN-XiaoxiaoNeural"},
    "ja": {"nombre": "日本語", "codigo_tr": "ja", "voz": "ja-JP-NanamiNeural"},
    "ru": {"nombre": "Русский", "codigo_tr": "ru", "voz": "ru-RU-SvetlanaNeural"},
}

# Glosario protegido (ordenado de mas largo a mas corto para evitar reemplazos parciales)
GLOSARIO_PROTEGIDO = sorted(
    [
        "Parque de la Naturaleza El Piñeo",
        "Enoturismo Chile",
        "Paseo Bellamar",
        "La Negra Ester",
        "Estero El Sauce",
        "Chile Cultura",
        "Querida Lima",
        "San Francisco",
        "San Antonio",
        "Punta Panul",
        "Ojos de Mar",
        "Lo Gallardo",
        "Río Maipo",
        "Barrancas",
        "Pelancura",
        "Cuncumén",
        "Bellamar",
        "SERNATUR",
        "Llolleo",
        "Ceviche",
        "Leyda",
        "MUSA",
    ],
    key=len,
    reverse=True,
)

# Cadenas base de interfaz para web/rutas.html
UI_RUTAS_ES = {
    "doc_title": "Rutas Audioguiadas · San Antonio 2026-2027",
    "skip_link": "Saltar al panel de ruta",
    "marca_titulo": "Rutas Audioguiadas · San Antonio",
    "marca_vigencia": "2026-2027 · Herencia costera",
    "modo_demo": "Modo demo",
    "nav_catalogo": "Catálogo",
    "capa_calles": "Calles",
    "capa_satelite": "Satélite",
    "btn_centrar": "Centrar",
    "ver_paradas": "Ver paradas ({n})",
    "ocultar_panel": "Ocultar panel",
    "btn_recorrer": "Recorrer",
    "btn_detener_gps": "Detener GPS",
    "btn_simular": "Simular caminata",
    "btn_pausar_caminata": "Pausar caminata",
    "btn_seguir_caminata": "Seguir caminata",
    "btn_reanudar": "Reanudar",
    "btn_detener": "Detener",
    "btn_invertir": "Invertir sentido",
    "btn_cerrar": "Cerrar",
    "btn_reproducir": "Reproducir",
    "btn_pausar": "Pausar",
    "btn_escuchar": "Escuchar",
    "btn_escuchar_parada_n": "Escuchar Parada {n}",
    "btn_leer_relato": "Leer relato",
    "btn_ocultar_relato": "Ocultar relato",
    "btn_ver_mapa": "Ver en mapa",
    "btn_reiniciar_progreso": "Reiniciar progreso",
    "como_llegar_titulo": "Cómo llegar al inicio de esta ruta",
    "btn_comer_cerca": "Dónde comer o alojar cerca",
    "btn_drive_oficial": "Carpeta oficial de audios en Drive",
    "paradas_de": "Paradas de {nombre} ({n}{sentido})",
    "sentido_inverso": " · sentido inverso",
    "paradas_sub": "Coordenadas referenciales · validación en terreno",
    "tag_visitada": "Visitada",
    "tag_desvio": "Desvío opcional · No altera las {n} paradas",
    "pasaporte_titulo": "Pasaporte del Litoral · {sello}",
    "pasaporte_cifra": "{hechas} / {total} paradas",
    "sello_desbloqueado": "Ruta completada: sello \"{sello}\" desbloqueado. Comparte tu recorrido mencionando a @desarrolloturistico.sanantonio.",
    "hud_completada": "Ruta completada · {n}/{n} paradas",
    "hud_parada": "{dist} · Parada {n}: {nombre}",
    "llegaste_parada": "Llegaste a Parada {n} ({dist} m)",
    "sim_parada": "Simulación · Parada {n} ({dist} m)",
    "gps_inactivo": "GPS inactivo. Presiona Recorrer en terreno o toca cualquier parada en el mapa.",
    "gps_demo_inactivo": "Modo demo activo. Presiona Simular caminata para avanzar parada por parada sobre el trazado.",
    "gps_detenido": "GPS detenido. Puedes seguir explorando el mapa.",
    "gps_solicitando": "Solicitando permiso de ubicación...",
    "gps_sin_permiso": "No se obtuvo permiso de ubicación (algunos navegadores requieren HTTPS). Puedes tocar cualquier parada en el mapa.",
    "rep_cargando": "Cargando audio...",
    "rep_reproduciendo": "Reproduciendo audioguía (.mp3)",
    "rep_pausa": "En pausa",
    "rep_finalizado": "Relato finalizado",
    "rep_detenido": "Reproducción detenida",
    "rep_tts_pendiente": "Audio oficial pendiente · Relato de demostración (voz del navegador)",
    "rep_tts_fallback": "Audio no disponible · Relato de demostración (voz del navegador)",
    "rep_toca_reproducir": "Toca Reproducir para iniciar el audio",
    "pie_oficina": "Oficina de Turismo · Ilustre Municipalidad de San Antonio",
    "pie_redes": "Redes Turismo San Antonio",
    "paradas_unidad": "paradas",
    "dist_a_m": "A {m} m",
    "dist_a_km": "A {km} km",
    "desvio_popup_prefijo": "Desvío opcional",
    "prefijo_voz_parada": "Parada {n}",
    "prefijo_voz_desvio": "Desvío opcional 3b",
    "sentido_inverso_activo": "Sentido inverso activo · Inicio en Parada 1: {nombre}.",
    "sentido_original_activo": "Sentido original restaurado · Inicio en Parada 1: {nombre}.",
    "gps_en_parada": "En Parada {n}: {nombre} ({dist} m).",
    "gps_siguiente_parada": "Siguiente parada: {n}. {nombre} ({dist}).",
    "gps_no_admitido": "Este navegador no admite GPS. Puedes tocar cualquier parada en el mapa para escuchar su relato.",
    "rep_sin_tts": "Audio pendiente y este navegador no soporta lectura de voz. Usa Leer relato en el panel.",
    "rep_tts_reanudar": "Relato de demostración (voz del navegador)",
    "label_idioma": "Idioma",
    "btn_instalar_app": "Instalar app",
    "btn_guardar_offline": "Guardar ruta sin señal",
    "btn_guardando_offline": "Guardando {hechos} / {total}...",
    "btn_lista_offline": "Lista sin señal · {n} audios guardados",
    "btn_lista_offline_sin_audio": "Lista sin señal · Relatos guardados",
    "btn_liberar_offline": "Liberar caché",
    "aviso_sin_conexion": "Sin conexión · Los relatos y audios guardados siguen disponibles",
    "offline_no_disponible": "Tu navegador no permite guardar audios locales (requiere HTTPS o localhost).",
    "offline_error_parcial": "Guardados {ok} de {total} audios. Reintenta con mejor señal.",
    "offline_cache_liberado": "Caché de audios de esta ruta liberado.",
}

# Cadenas base de interfaz para web/index.html
UI_CATALOGO_ES = {
    "doc_title": "Catálogo de Servicios Turísticos · San Antonio 2026-2027",
    "skip_link": "Saltar al contenido",
    "kicker": "Oficina de Turismo · Ilustre Municipalidad de San Antonio · 2026-2027",
    "nav_rutas": "Rutas audioguiadas",
    "hero_h1": "Catálogo de Servicios Turísticos",
    "hero_lema": "Herencia costera y memoria del litoral. Explora gastronomía local, alojamientos y oficios verificados de la comuna de San Antonio.",
    "alianzas": "Alianzas: Enoturismo Chile · Chile Cultura",
    "meta_total": "{n} prestadores verificados",
    "bloque_todos": "Todos",
    "bloque_sabores": "Sabores del Litoral",
    "bloque_alojar": "Dónde Alojar",
    "bloque_cultura": "Cultura, Patrimonio y Oficios",
    "bloque_experiencias": "Experiencias, Tours y Movilidad",
    "placeholder_buscar": "Buscar por nombre, sector o especialidad",
    "opt_todos_sectores": "Todos los sectores",
    "opt_todas_categorias": "Todas las categorías",
    "btn_limpiar": "Limpiar",
    "chips_label": "Filtros rápidos",
    "chip_accesible": "Accesibilidad",
    "chip_vegano": "Opción vegana o vegetariana",
    "chip_ingles": "Atención en inglés",
    "chip_whatsapp": "Con WhatsApp",
    "mostrando_res": "Mostrando {visibles} de {total} servicios turísticos",
    "actualizado_al": "Actualizado al {fecha}",
    "btn_whatsapp": "WhatsApp",
    "btn_llamar": "Llamar",
    "btn_como_llegar": "Cómo llegar",
    "btn_sitio_web": "Sitio web",
    "vacio_h3": "Sin resultados para esta búsqueda",
    "vacio_p": "Prueba quitando alguno de los filtros o seleccionando otro sector de San Antonio.",
    "btn_limpiar_filtros": "Limpiar filtros",
    "footer_titulo": "Oficina de Turismo · Departamento de Desarrollo Económico",
    "footer_sub": "Ilustre Municipalidad de San Antonio · Temporada 2026-2027",
    "footer_lema": "Herencia costera y memoria del litoral",
    "footer_cta_1": "¿Tienes un servicio turístico en San Antonio y quieres sumarte o actualizar tus datos?",
    "footer_cta_2": "Acércate a la Oficina de Turismo Municipal para integrarte al catastro oficial.",
    "label_idioma": "Idioma",
    "btn_instalar_app": "Instalar app",
    "aviso_sin_conexion": "Sin conexión · Estás viendo el catálogo guardado en este dispositivo",
    "destacado": "Destacado",
    "aria_filtros": "Filtros del catálogo",
    "aria_bloques": "Bloques temáticos",
    "aria_buscar": "Buscar prestador",
    "aria_sector": "Filtrar por sector",
    "aria_categoria": "Filtrar por categoría",
}

# Vocabulario base en espanol (claves normalizadas sin tildes y en minusculas)
# para traducir horarios y medios de pago de forma determinista sin tocar horas numericas.
HORARIOS_VOCAB_ES = {
    "dias": {
        "lunes": "Lunes",
        "martes": "Martes",
        "miercoles": "Miércoles",
        "jueves": "Jueves",
        "viernes": "Viernes",
        "sabado": "Sábado",
        "sabados": "Sábados",
        "domingo": "Domingo",
        "domingos": "Domingos",
    },
    "expresiones": {
        "todos los dias": "Todos los días",
        "previa reserva": "previa reserva",
        "segun temporada": "según temporada",
        "feriados": "feriados",
        "festivos": "festivos",
        "cerrado": "cerrado",
        "verano": "verano",
        "invierno": "invierno",
        "hasta": "hasta",
    },
    "abreviaciones": {
        "(d)": "(Dom)",
        "(l a j)": "(Lun a Jue)",
        "(j - s)": "(Jue - Sáb)",
        "(l a s)": "(Lun a Sáb)",
        "(v a s)": "(Vie a Sáb)",
        "(v y s)": "(Vie y Sáb)",
    },
    "conectores": {
        "a": "a",
        "de": "de",
        "y": "y",
    },
}

PAGOS_VOCAB_ES = {
    "frases": {
        "todo medio de pago": "Todo medio de pago",
        "tarjeta de debito": "Tarjeta de débito",
        "tarjeta de credito": "Tarjeta de crédito",
    },
    "terminos": {
        "todos": "Todo medio de pago",
        "efectivo": "Efectivo",
        "tarjetas": "Tarjetas",
        "tarjeta": "Tarjeta",
        "debito": "Débito",
        "credito": "Crédito",
        "transferencias": "Transferencias",
        "transferencia": "Transferencia",
    },
    "alias": {
        "efectiva": "efectivo",
        "ejectivo": "efectivo",
        "efectvio": "efectivo",
        "tarjestas": "tarjetas",
        "transfer": "transferencia",
    },
    "conector_y": "y",
}

# Diccionarios curados de alta precision para EN y PT (para el resto se traducen automaticamente)
HORARIOS_VOCAB_CURADO = {
    "en": {
        "dias": {
            "lunes": "Monday",
            "martes": "Tuesday",
            "miercoles": "Wednesday",
            "jueves": "Thursday",
            "viernes": "Friday",
            "sabado": "Saturday",
            "sabados": "Saturdays",
            "domingo": "Sunday",
            "domingos": "Sundays",
        },
        "expresiones": {
            "todos los dias": "Every day",
            "previa reserva": "by reservation",
            "segun temporada": "seasonal",
            "feriados": "holidays",
            "festivos": "holidays",
            "cerrado": "closed",
            "verano": "summer",
            "invierno": "winter",
            "hasta": "until",
        },
        "abreviaciones": {
            "(d)": "(Sun)",
            "(l a j)": "(Mon to Thu)",
            "(j - s)": "(Thu - Sat)",
            "(l a s)": "(Mon to Sat)",
            "(v a s)": "(Fri to Sat)",
            "(v y s)": "(Fri & Sat)",
        },
        "conectores": {
            "a": "to",
            "de": "from",
            "y": "and",
        },
    },
    "pt": {
        "dias": {
            "lunes": "Segunda",
            "martes": "Terça",
            "miercoles": "Quarta",
            "jueves": "Quinta",
            "viernes": "Sexta",
            "sabado": "Sábado",
            "sabados": "Sábados",
            "domingo": "Domingo",
            "domingos": "Domingos",
        },
        "expresiones": {
            "todos los dias": "Todos os dias",
            "previa reserva": "mediante reserva",
            "segun temporada": "conforme a temporada",
            "feriados": "feriados",
            "festivos": "feriados",
            "cerrado": "fechado",
            "verano": "verão",
            "invierno": "inverno",
            "hasta": "até",
        },
        "abreviaciones": {
            "(d)": "(Dom)",
            "(l a j)": "(Seg a Qui)",
            "(j - s)": "(Qui - Sáb)",
            "(l a s)": "(Seg a Sáb)",
            "(v a s)": "(Sex a Sáb)",
            "(v y s)": "(Sex e Sáb)",
        },
        "conectores": {
            "a": "a",
            "de": "das",
            "y": "e",
        },
    },
}

PAGOS_VOCAB_CURADO = {
    "en": {
        "frases": {
            "todo medio de pago": "All payment methods",
            "tarjeta de debito": "Debit card",
            "tarjeta de credito": "Credit card",
        },
        "terminos": {
            "todos": "All payment methods",
            "efectivo": "Cash",
            "tarjetas": "Cards",
            "tarjeta": "Card",
            "debito": "Debit",
            "credito": "Credit",
            "transferencias": "Bank transfers",
            "transferencia": "Bank transfer",
        },
        "alias": dict(PAGOS_VOCAB_ES["alias"]),
        "conector_y": "and",
    },
    "pt": {
        "frases": {
            "todo medio de pago": "Todos os meios de pagamento",
            "tarjeta de debito": "Cartão de débito",
            "tarjeta de credito": "Cartão de crédito",
        },
        "terminos": {
            "todos": "Todos os meios de pagamento",
            "efectivo": "Dinheiro",
            "tarjetas": "Cartões",
            "tarjeta": "Cartão",
            "debito": "Débito",
            "credito": "Crédito",
            "transferencias": "Transferências",
            "transferencia": "Transferência",
        },
        "alias": dict(PAGOS_VOCAB_ES["alias"]),
        "conector_y": "e",
    },
}

# Ajustes puntuales de UI/subtipos/atributos/fichas en EN y PT para evitar traducciones literales imprecisas
OVERRIDES_UI_CATALOGO = {
    "en": {
        "doc_title": "Tourist Services Catalog · San Antonio 2026-2027",
        "alianzas": "Alliances: Enoturismo Chile · Chile Cultura",
        "bloque_todos": "All",
        "btn_limpiar": "Clear",
        "btn_limpiar_filtros": "Clear filters",
        "chip_ingles": "English spoken",
        "btn_como_llegar": "Directions",
        "destacado": "Featured",
    },
    "pt": {
        "doc_title": "Catálogo de Serviços Turísticos · San Antonio 2026-2027",
        "alianzas": "Alianças: Enoturismo Chile · Chile Cultura",
        "meta_total": "{n} serviços verificados",
        "bloque_todos": "Todos",
        "mostrando_res": "Mostrando {visibles} de {total} serviços turísticos",
        "actualizado_al": "Atualizado em {fecha}",
        "btn_limpiar_filtros": "Limpar filtros",
        "btn_como_llegar": "Como chegar",
        "chip_ingles": "Atendimento em inglês",
        "aria_buscar": "Buscar serviço",
        "destacado": "Destaque",
    },
}

OVERRIDES_SUBTIPOS_CATALOGO = {
    "en": {
        "Food Truck": "Food Truck",
        "Comida al Paso": "Grab-and-Go Food",
    },
    "pt": {
        "Food Truck": "Food Truck",
        "Fuente de Soda": "Lanchonete tradicional",
        "Comida al Paso": "Comida rápida / para viagem",
    },
}

OVERRIDES_ATRIBUTOS_CATALOGO = {
    "en": {
        "Accesibilidad silla de ruedas (una habitación acondicionada)": "Wheelchair accessibility (one accessible room)",
        "Lengua de señas": "Sign language",
        "Once/Cena": "Afternoon tea / Dinner",
        "Once/Cena (bajo acuerdo)": "Afternoon tea / Dinner (by arrangement)",
    },
    "pt": {
        "Accesibilidad silla de ruedas (una habitación acondicionada)": "Acessibilidade para cadeiras de rodas (um quarto adaptado)",
        "Lengua de señas": "Língua de sinais",
        "Once/Cena": "Café da tarde / Jantar",
        "Once/Cena (bajo acuerdo)": "Café da tarde / Jantar (sob acordo)",
    },
}

OVERRIDES_TEXTOS_FICHAS = {
    "en": {
        "comida peruana": "Peruvian cuisine",
        "Comida Peruana": "Peruvian cuisine",
        "Ceviche, lomo salteado,parihuelas": "Ceviche, lomo saltado, parihuela seafood soup",
        "Filete Querida Lima": "Querida Lima Fillet",
        "Merluza y reineta": "Hake and pomfret (reineta)",
        "Merluza con agregado y Palilas Marinas": "Hake with sides and Paila Marina seafood soup",
        "Merluza y Paila marina": "Hake and Paila Marina",
        "Paila marina y congrio": "Paila Marina seafood soup and conger eel",
        "Pescado Frito y paila marina": "Fried fish and Paila Marina seafood soup",
        "completos": "Chilean hot dogs (completos)",
        "pabellon": "Pabellón criollo",
        "Recuerdos": "Souvenirs",
        "Colágeno hidrolizado y masaje champi": "Hydrolyzed collagen and Champi head massage",
        "pescado frito - carnes al jugo": "Fried fish · braised beef in gravy",
        "Pizza a la piedra": "Stone-baked pizza",
        "comida al paso": "Grab-and-go food",
        "Comida al paso": "Grab-and-go food",
        "Comida al Paso": "Grab-and-go food",
        "Tejidos": "Knitted crafts",
        "Canta Vientos": "Wind chimes",
        "Aros y cuarsos": "Earrings and quartz",
        "Comida marina": "Seafood",
        "Comida rapida": "Fast food",
        "Comida rápida": "Fast food",
        "comida rapida": "Fast food",
        "comida rápida": "Fast food",
        "Comida tradicional china": "Traditional Chinese cuisine",
        "comida asiática": "Asian cuisine",
        "comida cacera": "Homemade food",
        "comida casera": "Homemade food",
        "comida tradicional": "Traditional food",
        "Comida vegana": "Vegan food",
        "Productors marinos": "Seafood",
        "Super desafío": "Super challenge",
    },
    "pt": {
        "comida peruana": "Culinária peruana",
        "Comida Peruana": "Culinária peruana",
        "Ceviche, lomo salteado,parihuelas": "Ceviche, lomo saltado, parihuela",
        "Filete Querida Lima": "Filé Querida Lima",
        "Merluza y reineta": "Pescada e peixe-reineta",
        "Merluza con agregado y Palilas Marinas": "Pescada com acompanhamento e Paila Marina",
        "Merluza y Paila marina": "Pescada e Paila Marina",
        "Paila marina y congrio": "Paila Marina e congro",
        "Pescado Frito y paila marina": "Peixe frito e Paila Marina",
        "completos": "Cachorro-quente chileno (completos)",
        "pabellon": "Pabellón criollo",
        "Recuerdos": "Lembranças (souvenirs)",
        "Colágeno hidrolizado y masaje champi": "Colágeno hidrolisado e massagem Champi",
        "pescado frito - carnes al jugo": "Peixe frito · carne ao molho",
        "Salteados, curry y veggies": "Salteados, curry e opções vegetarianas",
        "Padthai": "Pad Thai",
        "Pizza a la piedra": "Pizza assada na pedra",
        "comida al paso": "Comida rápida / para viagem",
        "Comida al paso": "Comida rápida / para viagem",
        "Comida al Paso": "Comida rápida / para viagem",
        "Tejidos": "Tricô e artesanato têxtil",
        "Canta Vientos": "Sinos de vento",
        "Aros y cuarsos": "Brincos e quartzo",
        "Comida marina": "Frutos do mar",
        "Comida rapida": "Comida rápida",
        "Comida rápida": "Comida rápida",
        "comida rapida": "Comida rápida",
        "comida rápida": "Comida rápida",
        "Comida tradicional china": "Culinária tradicional chinesa",
        "comida asiática": "Culinária asiática",
        "comida cacera": "Comida caseira",
        "comida casera": "Comida caseira",
        "comida tradicional": "Comida tradicional",
        "Comida vegana": "Comida vegana",
        "Productors marinos": "Frutos do mar",
        "Super desafío": "Super desafio",
    },
}

# Correcciones SOLO sobre la entrada temporal enviada al traductor (jamás altera el dato ES)
CORRECCIONES_ENTRADA_TR = [
    (r"\bComida\s+[Cc]acera\b", "Comida casera"),
    (r"\bcomida\s+cacera\b", "comida casera"),
    (r"\bCad[eé]\b", "Café"),
    (r"\bHambueguesas\s+caceras\b", "Hamburguesas caseras"),
    (r"\bHamguerguesas\b", "Hamburguesas"),
    (r"\bPalilas\s+Marinas\b", "Pailas marinas"),
    (r"\bcuarsos\b", "cuarzos"),
    (r"\bProductors\s+marinos\b", "Productos marinos"),
    (r"\bProductor\s+del\s+Mar\b", "Productos del mar"),
    (r"\ba\s+las\s+brazas\b", "a las brasas"),
    (r"\bLondinence\b", "Estilo londinense"),
    (r"\blomo\s+salteado\s*,\s*parihuelas\b", "lomo saltado, parihuela"),
    (r"\bPadthai\b", "Pad Thai"),
    (r"\bCanta\s+Vientos\b", "Carillones de viento"),
    (r"\bColaciones\b", "Menús del día"),
    (r"\bcolaciones\b", "menús del día"),
    (r"\bCarta\b", "Menú a la carta"),
]


def normalizar_entrada_traduccion(texto: str) -> str:
    res = texto
    for patron, reemplazo in CORRECCIONES_ENTRADA_TR:
        res = re.sub(patron, reemplazo, res)
    return res


def dividir_descripcion_ficha(desc: str) -> list[str]:
    """Extrae los fragmentos descriptivos traducibles de una ficha separando 'Destacado:'."""
    limpio = str(desc or "").strip()
    if not limpio:
        return []
    m = re.match(r"^(.*?)\s*\|\s*Destacado:\s*(.+)$", limpio, flags=re.IGNORECASE)
    if m:
        partes = [p.strip() for p in (m.group(1), m.group(2)) if p.strip()]
        return partes
    m2 = re.match(r"^Destacado:\s*(.+)$", limpio, flags=re.IGNORECASE)
    if m2:
        val = m2.group(1).strip()
        return [val] if val else []
    return [limpio]


def construir_vocab_horarios(lang: str, tr: TraductorGoogle, cache: dict[str, str]) -> dict:
    if lang in HORARIOS_VOCAB_CURADO:
        return HORARIOS_VOCAB_CURADO[lang]
    return {
        "dias": traducir_diccionario(tr, HORARIOS_VOCAB_ES["dias"], cache),
        "expresiones": traducir_diccionario(tr, HORARIOS_VOCAB_ES["expresiones"], cache),
        "abreviaciones": traducir_diccionario(tr, HORARIOS_VOCAB_ES["abreviaciones"], cache),
        "conectores": traducir_diccionario(tr, HORARIOS_VOCAB_ES["conectores"], cache),
    }


def construir_vocab_pagos(lang: str, tr: TraductorGoogle, cache: dict[str, str]) -> dict:
    if lang in PAGOS_VOCAB_CURADO:
        return PAGOS_VOCAB_CURADO[lang]
    conector_y = traducir_diccionario(tr, {"y": "y"}, cache)["y"]
    return {
        "frases": traducir_diccionario(tr, PAGOS_VOCAB_ES["frases"], cache),
        "terminos": traducir_diccionario(tr, PAGOS_VOCAB_ES["terminos"], cache),
        "alias": dict(PAGOS_VOCAB_ES["alias"]),
        "conector_y": conector_y,
    }


def localizar_ffmpeg() -> str:
    en_path = shutil.which("ffmpeg")
    if en_path:
        return en_path
    try:
        import imageio_ffmpeg  # type: ignore

        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        print("ERROR: No se encontro ffmpeg ni imageio-ffmpeg.", file=sys.stderr)
        raise SystemExit(1)


def leer_rutas_js(path: pathlib.Path) -> list[dict]:
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"window\.RUTAS_SAN_ANTONIO\s*=\s*(\[.*\]);", raw, re.S)
    if not m:
        raise ValueError(f"No se pudo parsear window.RUTAS_SAN_ANTONIO en {path}")
    return json.loads(m.group(1))


def extraer_prestadores_publicos_desde_index(path: pathlib.Path) -> list[dict]:
    """Extrae el arreglo publico PRESTADORES ya filtrado por lista blanca en web/index.html."""
    if not path.exists():
        return []
    raw = path.read_text(encoding="utf-8")
    m = re.search(r"const PRESTADORES\s*=\s*(\[.*?\]);\s*\n", raw, re.S)
    if not m:
        return []
    return json.loads(m.group(1).replace("<\\/", "</"))


def guardar_json_atomico(path: pathlib.Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.json")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    except Exception:
        if tmp.exists():
            tmp.unlink(missing_ok=True)
        raise


def proteger_glosario(texto: str) -> tuple[str, dict[str, str]]:
    """Reemplaza nombres propios de San Antonio por tokens estables antes de traducir."""
    mapa: dict[str, str] = {}
    res = texto
    for idx, termino in enumerate(GLOSARIO_PROTEGIDO):
        patron = re.compile(re.escape(termino), re.IGNORECASE)
        if patron.search(res):
            token = f"ZXQ{idx:02d}X"
            res = patron.sub(token, res)
            mapa[token] = termino
    # Proteger placeholders {n}, {nombre}, {sello}, etc.
    for p_idx, m in enumerate(re.findall(r"\{[a-z_]+\}", res)):
        tok = f"ZPH{p_idx:02d}X"
        res = res.replace(m, tok, 1)
        mapa[tok] = m
    # Proteger correos y arrobas (@desarrolloturistico.sanantonio, Faropanul@directemar.cl)
    for e_idx, m in enumerate(re.findall(r"[\w.\-]+@[\w.\-]+|@[\w.\-]+", res)):
        tok = f"ZEM{e_idx:02d}X"
        res = res.replace(m, tok, 1)
        mapa[tok] = m
    return res, mapa


def restaurar_glosario(texto: str, mapa: dict[str, str]) -> str:
    res = texto
    for tok, original in mapa.items():
        res = re.sub(re.escape(tok), original, res, flags=re.IGNORECASE)
    return res


class TraductorGoogle:
    """Cliente liviano con endpoint gtx y respaldo deep-translator."""

    def __init__(self, target: str) -> None:
        self.target = target
        self._dt = GoogleTranslator(source="es", target=target) if GoogleTranslator else None
        self._session = requests.Session() if requests else None

    def translate(self, texto: str) -> str:
        if self._session is not None:
            resp = self._session.post(
                "https://translate.googleapis.com/translate_a/single",
                params={"client": "gtx", "sl": "es", "tl": self.target, "dt": "t"},
                data={"q": texto},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=20,
            )
            if resp.status_code == 200:
                payload = resp.json()
                if isinstance(payload, list) and payload and isinstance(payload[0], list):
                    partes = [seg[0] for seg in payload[0] if isinstance(seg, list) and seg and seg[0]]
                    if partes:
                        return "".join(partes)
            if resp.status_code == 429:
                raise RuntimeError("HTTP 429 TooManyRequests en gtx")
        if self._dt is not None:
            return self._dt.translate(texto) or texto
        raise RuntimeError("No hay backend de traduccion disponible")


def _llamar_google_translate(translator: TraductorGoogle, texto: str) -> str:
    for intento in range(5):
        try:
            time.sleep(0.25)
            return translator.translate(texto) or texto
        except Exception as exc:
            if intento == 4:
                raise
            espera = 2.0 * (intento + 1)
            if "TooManyRequests" in type(exc).__name__ or "429" in str(exc):
                espera = 4.0 * (intento + 1)
            time.sleep(espera)
    return texto


def traducir_texto(translator: TraductorGoogle, texto: str, cache: dict[str, str]) -> str:
    limpio = str(texto or "").strip()
    if not limpio:
        return ""
    if limpio in cache:
        return cache[limpio]

    parrafos = [p.strip() for p in limpio.split("\n\n") if p.strip()]
    # Traducir por bloques de hasta 3000 caracteres para reducir llamadas a Google Translate
    # y respetar estrictamente el limite de <5 req/s.
    traducidos: list[str] = []
    bloque_actual: list[tuple[str, dict[str, str]]] = []
    largo_actual = 0
    sep = "\nZSEP99X\n"

    def vaciar_bloque() -> None:
        nonlocal bloque_actual, largo_actual
        if not bloque_actual:
            return
        if len(bloque_actual) == 1:
            prot, mapa = bloque_actual[0]
            out = _llamar_google_translate(translator, prot)
            traducidos.append(restaurar_glosario(out, mapa).strip())
        else:
            unido = sep.join(item[0] for item in bloque_actual)
            out = _llamar_google_translate(translator, unido)
            partes = re.split(r"\s*ZSEP99X\s*", out, flags=re.IGNORECASE)
            if len(partes) == len(bloque_actual):
                for parte, (_, mapa) in zip(partes, bloque_actual):
                    traducidos.append(restaurar_glosario(parte, mapa).strip())
            else:
                # Fallback individual si el separador se altero en algun idioma
                for prot, mapa in bloque_actual:
                    out_ind = _llamar_google_translate(translator, prot)
                    traducidos.append(restaurar_glosario(out_ind, mapa).strip())
        bloque_actual = []
        largo_actual = 0

    for p in parrafos:
        prot, mapa = proteger_glosario(p)
        if bloque_actual and (largo_actual + len(prot) + len(sep) > 3000):
            vaciar_bloque()
        bloque_actual.append((prot, mapa))
        largo_actual += len(prot) + len(sep)
    vaciar_bloque()

    final = "\n\n".join(traducidos)
    cache[limpio] = final
    return final


def traducir_diccionario(
    translator: TraductorGoogle, base: dict[str, str], cache: dict[str, str]
) -> dict[str, str]:
    """Traduce un diccionario agrupando valores cortos en lotes de hasta 3000 chars."""
    resultado: dict[str, str] = {}
    pendientes: list[tuple[str, str, str, dict[str, str]]] = []
    for k, v in base.items():
        limpio = str(v or "").strip()
        if not limpio:
            resultado[k] = ""
        elif limpio in cache:
            resultado[k] = cache[limpio]
        else:
            prot, mapa = proteger_glosario(limpio)
            pendientes.append((k, limpio, prot, mapa))

    sep = "\nZSEP99X\n"
    lote: list[tuple[str, str, str, dict[str, str]]] = []
    largo = 0

    def procesar_lote() -> None:
        nonlocal lote, largo
        if not lote:
            return
        if len(lote) == 1:
            k, limpio, prot, mapa = lote[0]
            out = restaurar_glosario(_llamar_google_translate(translator, prot), mapa).strip()
            cache[limpio] = out
            resultado[k] = out
        else:
            unido = sep.join(item[2] for item in lote)
            out = _llamar_google_translate(translator, unido)
            partes = re.split(r"\s*ZSEP99X\s*", out, flags=re.IGNORECASE)
            if len(partes) == len(lote):
                for (k, limpio, _, mapa), parte in zip(lote, partes):
                    tr_txt = restaurar_glosario(parte, mapa).strip()
                    cache[limpio] = tr_txt
                    resultado[k] = tr_txt
            else:
                for k, limpio, prot, mapa in lote:
                    tr_txt = restaurar_glosario(_llamar_google_translate(translator, prot), mapa).strip()
                    cache[limpio] = tr_txt
                    resultado[k] = tr_txt
        lote = []
        largo = 0

    for item in pendientes:
        if lote and (largo + len(item[2]) + len(sep) > 3000):
            procesar_lote()
        lote.append(item)
        largo += len(item[2]) + len(sep)
    procesar_lote()

    return {k: resultado[k] for k in base.keys()}


def generar_json_rutas(lang: str, rutas_es: list[dict], forzar: bool) -> dict:
    destino = I18N_DIR / f"rutas_{lang}.json"
    if not forzar and destino.exists() and destino.stat().st_size > 0:
        print(f"  [OMITIDO JSON] {destino.relative_to(ROOT).as_posix()}", flush=True)
        return json.loads(destino.read_text(encoding="utf-8"))

    cfg = IDIOMAS_CONFIG[lang]
    tr = TraductorGoogle(target=cfg["codigo_tr"])
    cache: dict[str, str] = {}

    print(f"  [TRADUCIENDO]  rutas_{lang}.json ({cfg['nombre']})...", flush=True)
    ui_tr = traducir_diccionario(tr, UI_RUTAS_ES, cache)
    rutas_tr: dict[str, dict] = {}

    for r in rutas_es:
        rid = r["id"]
        paradas_tr: dict[str, dict] = {}
        for p in r["paradas"]:
            orden = str(p["orden"])
            audio_rel = None if rid == "parque_pineo" or p.get("audio") is None else f"audios/i18n/{lang}/{rid}/{orden}.mp3"
            paradas_tr[orden] = {
                "nombre": traducir_texto(tr, p["nombre"], cache),
                "resumen": traducir_texto(tr, p["resumen"], cache),
                "relato": traducir_texto(tr, p["relato"], cache),
                "audio": audio_rel,
            }

        ruta_obj: dict = {
            "nombre": traducir_texto(tr, r["nombre"], cache),
            "subtitulo": traducir_texto(tr, r["subtitulo"], cache),
            "alianza": traducir_texto(tr, r["alianza"], cache),
            "dificultad": traducir_texto(tr, r["dificultad"], cache),
            "aviso_especial": traducir_texto(tr, r["aviso_especial"], cache) if r.get("aviso_especial") else "",
            "resumen": traducir_texto(tr, r["resumen"], cache),
            "sello_nombre": traducir_texto(tr, r["sello_nombre"], cache),
            "como_llegar": [traducir_texto(tr, ln, cache) for ln in r.get("como_llegar", [])],
            "paradas": paradas_tr,
        }

        desv = r.get("desvio_opcional")
        if isinstance(desv, dict):
            ruta_obj["desvio_opcional"] = {
                "nombre": traducir_texto(tr, desv["nombre"], cache),
                "resumen": traducir_texto(tr, desv["resumen"], cache),
                "relato": traducir_texto(tr, desv["relato"], cache),
                "audio": f"audios/i18n/{lang}/{rid}/3b.mp3" if desv.get("audio") else None,
            }

        rutas_tr[rid] = ruta_obj

    payload = {
        "lang": lang,
        "nombre_idioma": cfg["nombre"],
        "voz": cfg["voz"],
        "ui": ui_tr,
        "rutas": rutas_tr,
    }
    guardar_json_atomico(destino, payload)
    print(f"  [OK JSON]      {destino.relative_to(ROOT).as_posix()} ({destino.stat().st_size:,} bytes)", flush=True)
    return payload


def generar_json_catalogo(lang: str, prestadores: list[dict], forzar: bool) -> dict:
    destino = I18N_DIR / f"catalogo_{lang}.json"
    if not forzar and destino.exists() and destino.stat().st_size > 0:
        print(f"  [OMITIDO JSON] {destino.relative_to(ROOT).as_posix()}", flush=True)
        return json.loads(destino.read_text(encoding="utf-8"))

    cfg = IDIOMAS_CONFIG[lang]
    tr = TraductorGoogle(target=cfg["codigo_tr"])
    cache: dict[str, str] = {}

    print(f"  [TRADUCIENDO]  catalogo_{lang}.json ({cfg['nombre']})...", flush=True)
    ui_tr = traducir_diccionario(tr, UI_CATALOGO_ES, cache)
    for k_ov, v_ov in OVERRIDES_UI_CATALOGO.get(lang, {}).items():
        ui_tr[k_ov] = v_ov

    bloques_unicos = sorted({p.get("bloque_nombre", "") for p in prestadores if p.get("bloque_nombre")})
    rubros_unicos = sorted({p.get("rubro", "") for p in prestadores if p.get("rubro")})
    subtipos_unicos = sorted({p.get("subtipo", "") for p in prestadores if p.get("subtipo")})
    atributos_unicos = sorted({a for p in prestadores for a in (p.get("atributos") or []) if a})

    # Extraer textos unicos de especialidad / destacados / descripcion de los prestadores publicos
    fragmentos_fichas: dict[str, str] = {}
    for p in prestadores:
        for frag in dividir_descripcion_ficha(p.get("descripcion") or ""):
            if frag not in fragmentos_fichas:
                fragmentos_fichas[frag] = normalizar_entrada_traduccion(frag)

    textos_fichas_tr = traducir_diccionario(tr, dict(sorted(fragmentos_fichas.items())), cache)
    for k_ov, v_ov in OVERRIDES_TEXTOS_FICHAS.get(lang, {}).items():
        if k_ov in textos_fichas_tr:
            textos_fichas_tr[k_ov] = v_ov

    subtipos_tr = traducir_diccionario(tr, {k: k for k in subtipos_unicos}, cache)
    for k_ov, v_ov in OVERRIDES_SUBTIPOS_CATALOGO.get(lang, {}).items():
        if k_ov in subtipos_tr:
            subtipos_tr[k_ov] = v_ov

    atributos_tr = traducir_diccionario(tr, {k: k for k in atributos_unicos}, cache)
    for k_ov, v_ov in OVERRIDES_ATRIBUTOS_CATALOGO.get(lang, {}).items():
        if k_ov in atributos_tr:
            atributos_tr[k_ov] = v_ov

    payload = {
        "lang": lang,
        "nombre_idioma": cfg["nombre"],
        "ui": ui_tr,
        "bloques": traducir_diccionario(tr, {k: k for k in bloques_unicos}, cache),
        "rubros": traducir_diccionario(tr, {k: k for k in rubros_unicos}, cache),
        "subtipos": subtipos_tr,
        "atributos": atributos_tr,
        "horarios_vocab": construir_vocab_horarios(lang, tr, cache),
        "pagos_vocab": construir_vocab_pagos(lang, tr, cache),
        "textos_fichas": textos_fichas_tr,
    }
    guardar_json_atomico(destino, payload)
    print(f"  [OK JSON]      {destino.relative_to(ROOT).as_posix()} ({destino.stat().st_size:,} bytes)", flush=True)
    return payload


def convertir_a_48k_mono(ffmpeg_exe: str, origen: pathlib.Path, destino: pathlib.Path) -> int:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp_final = destino.with_name(f"{destino.stem}.48k.tmp.mp3")
    cmd = [
        ffmpeg_exe,
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(origen),
        "-ac",
        "1",
        "-ar",
        str(SAMPLE_RATE_HZ),
        "-c:a",
        "libmp3lame",
        "-b:a",
        BITRATE_AUDIO,
        str(tmp_final),
    ]
    try:
        subprocess.run(cmd, check=True)
        tam = tmp_final.stat().st_size
        if tam <= 0:
            raise RuntimeError(f"Audio comprimido vacio: {destino}")
        os.replace(tmp_final, destino)
        return tam
    except Exception:
        if tmp_final.exists():
            tmp_final.unlink(missing_ok=True)
        raise


async def sintetizar_y_comprimir(
    texto: str, voz: str, destino: pathlib.Path, ffmpeg_exe: str
) -> int:
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp_tts = destino.with_name(f"{destino.stem}.tts.tmp.mp3")
    try:
        for intento in range(3):
            try:
                comm = edge_tts.Communicate(text=texto, voice=voz)
                await comm.save(str(tmp_tts))
                if tmp_tts.exists() and tmp_tts.stat().st_size > 0:
                    break
            except Exception:
                if intento == 2:
                    raise
                await asyncio.sleep(2.0 * (intento + 1))
        return convertir_a_48k_mono(ffmpeg_exe, tmp_tts, destino)
    finally:
        if tmp_tts.exists():
            tmp_tts.unlink(missing_ok=True)


async def generar_audios_idioma(
    lang: str, rutas_i18n: dict, ffmpeg_exe: str, forzar: bool
) -> tuple[int, int, int]:
    voz = IDIOMAS_CONFIG[lang]["voz"]
    generados = 0
    omitidos = 0
    bytes_totales = 0

    tareas: list[tuple[str, str, str]] = []
    for rid, rdata in rutas_i18n["rutas"].items():
        for orden, pdata in rdata["paradas"].items():
            if pdata.get("audio") and pdata.get("relato"):
                tareas.append((f"{rid} #{orden}", pdata["audio"], pdata["relato"]))
        desv = rdata.get("desvio_opcional")
        if isinstance(desv, dict) and desv.get("audio") and desv.get("relato"):
            tareas.append((f"{rid} #3b", desv["audio"], desv["relato"]))

    for idx, (etiqueta, audio_rel, relato) in enumerate(tareas, 1):
        destino = (WEB_DIR / audio_rel).resolve()
        if not destino.is_relative_to(AUDIOS_I18N_DIR) or destino.suffix.lower() != ".mp3":
            raise ValueError(f"Ruta fuera de web/audios/i18n/: {audio_rel}")

        if not forzar and destino.exists() and destino.stat().st_size > 0:
            tam = destino.stat().st_size
            bytes_totales += tam
            omitidos += 1
            print(f"  [OMITIDO {idx:2d}/{len(tareas)}] {lang}/{etiqueta:<18s} ({tam/1024:6.1f} KB)", flush=True)
            continue

        tam = await sintetizar_y_comprimir(relato, voz, destino, ffmpeg_exe)
        bytes_totales += tam
        generados += 1
        print(f"  [OK      {idx:2d}/{len(tareas)}] {lang}/{etiqueta:<18s} ({tam/1024:6.1f} KB) · {voz}", flush=True)

    return generados, omitidos, bytes_totales


def actualizar_manifiesto_idiomas() -> list[str]:
    """Escribe web/i18n/idiomas.json con los idiomas efectivamente generados (siempre incluye 'es')."""
    disponibles = ["es"]
    for code in IDIOMAS_CONFIG:
        if (I18N_DIR / f"rutas_{code}.json").exists() and (I18N_DIR / f"catalogo_{code}.json").exists():
            disponibles.append(code)
    guardar_json_atomico(I18N_DIR / "idiomas.json", {"disponibles": disponibles})
    return disponibles


def parsear_idiomas(raw: str) -> list[str]:
    s = raw.strip().lower()
    if s == "todos":
        return list(IDIOMAS_CONFIG.keys())
    lista = [x.strip() for x in s.split(",") if x.strip()]
    invalidos = [x for x in lista if x not in IDIOMAS_CONFIG]
    if invalidos:
        raise ValueError(
            f"Idiomas no soportados: {invalidos}. Opciones: {', '.join(IDIOMAS_CONFIG.keys())} o 'todos'."
        )
    return lista


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Genera traducciones JSON y audioguias MP3 48k mono multi-idioma para Turismo San Antonio."
    )
    parser.add_argument(
        "--idiomas",
        required=True,
        help="Lista separada por comas (ej. 'en,pt') o 'todos' (en,pt,fr,it,de,zh,ja,ru).",
    )
    parser.add_argument(
        "--forzar",
        action="store_true",
        help="Regenera JSONs y archivos .mp3 aunque ya existan.",
    )
    parser.add_argument(
        "--solo-catalogo",
        action="store_true",
        help="Actualiza unicamente web/i18n/catalogo_<lang>.json sin tocar rutas ni sintetizar .mp3.",
    )
    parser.add_argument(
        "--sin-audios",
        action="store_true",
        help="Actualiza los JSON de traduccion sin volver a sintetizar los archivos .mp3.",
    )
    args = parser.parse_args(argv)

    idiomas = parsear_idiomas(args.idiomas)
    generar_audios = not (args.solo_catalogo or args.sin_audios)
    ffmpeg_exe = None
    if generar_audios:
        if edge_tts is None:
            print("ERROR: Falta 'edge-tts'. Instala con: pip install edge-tts", file=sys.stderr)
            return 1
        ffmpeg_exe = localizar_ffmpeg()

    rutas_es = [] if args.solo_catalogo else leer_rutas_js(RUTAS_JS_PATH)
    prestadores = extraer_prestadores_publicos_desde_index(INDEX_HTML_PATH)

    t0 = time.perf_counter()
    for lang in idiomas:
        t_lang = time.perf_counter()
        print(f"\n=== Idioma: {lang.upper()} ({IDIOMAS_CONFIG[lang]['nombre']}) ===", flush=True)
        if args.solo_catalogo:
            generar_json_catalogo(lang, prestadores, args.forzar)
            dt = time.perf_counter() - t_lang
            print(f"Resumen {lang.upper()}: catalogo actualizado sin tocar audios | tiempo={dt:.1f}s", flush=True)
            continue

        rutas_i18n = generar_json_rutas(lang, rutas_es, args.forzar)
        generar_json_catalogo(lang, prestadores, args.forzar)
        if generar_audios and ffmpeg_exe:
            gen, omi, total_b = asyncio.run(generar_audios_idioma(lang, rutas_i18n, ffmpeg_exe, args.forzar))
            dt = time.perf_counter() - t_lang
            print(
                f"Resumen {lang.upper()}: {gen} audios generados, {omi} omitidos | "
                f"peso={total_b/(1024*1024):.2f} MB | tiempo={dt:.1f}s",
                flush=True,
            )
        else:
            dt = time.perf_counter() - t_lang
            print(f"Resumen {lang.upper()}: JSONs actualizados sin sintetizar audios | tiempo={dt:.1f}s", flush=True)

    disponibles = actualizar_manifiesto_idiomas()
    print(
        f"\nOK: Idiomas disponibles en web/i18n/idiomas.json -> {disponibles} "
        f"(tiempo total: {time.perf_counter() - t0:.1f}s).",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
