import re

try:
    import phonenumbers
    from phonenumbers import NumberParseException, PhoneNumberFormat, PhoneNumberType
    TIENE_PHONENUMBERS = True
except ImportError:
    phonenumbers = None
    NumberParseException = Exception
    PhoneNumberFormat = None
    PhoneNumberType = None
    TIENE_PHONENUMBERS = False

# atajo: fallback basico para Chile si phonenumbers no esta instalado en el entorno actual;
# en produccion instalar con: pip install phonenumbers
_REGEX_MOVIL_CL = re.compile(r"^\+569[2-9]\d{7}$")
_REGEX_FIJO_CL = re.compile(r"^\+56(?:2\d{8}|[34567]\d{8})$")


def _validar_con_lib(numero_e164: str, permitir_fijos: bool):
    """Valida contra Google libphonenumber (plan de numeracion oficial de Chile).
    Retorna (es_valido: bool, e164_normalizado: str | None, es_movil: bool)."""
    if TIENE_PHONENUMBERS:
        try:
            parsed = phonenumbers.parse(numero_e164, "CL")
            if not phonenumbers.is_valid_number(parsed):
                return False, None, False
            fmt = phonenumbers.format_number(parsed, PhoneNumberFormat.E164)
            tipo = phonenumbers.number_type(parsed)
            es_movil = fmt.startswith("+569") and tipo in (
                PhoneNumberType.MOBILE, PhoneNumberType.FIXED_LINE_OR_MOBILE
            )
            if not permitir_fijos and not es_movil:
                return False, None, False
            return True, fmt, es_movil
        except NumberParseException:
            return False, None, False

    # Fallback determinista si la libreria no esta instalada
    if _REGEX_MOVIL_CL.match(numero_e164):
        return True, numero_e164, True
    if permitir_fijos and _REGEX_FIJO_CL.match(numero_e164):
        return True, numero_e164, False
    return False, None, False


def _a_texto_crudo(val) -> str:
    if val is None:
        return ""
    if isinstance(val, float):
        if val != val:  # NaN
            return ""
        if val.is_integer():
            return str(int(val))
    return str(val).replace("\xa0", " ").replace("\u202a", "").replace("\u202c", "").strip()


def _procesar_un_telefono(raw: str, permitir_fijos: bool):
    """Procesa un candidato individual.
    Retorna (numero_normalizado_o_None, alerta_o_None)."""
    s = re.sub(r"\s+", " ", _a_texto_crudo(raw)).strip()
    if not s or s.lower() in {".", "-", "--", "–", "n/a", "na", "no", "null", "none"}:
        return None, None
    if "@" in s:
        return None, "TELEFONO_ES_CORREO"

    s_norm = s.replace("±", "+")
    if re.match(r"^\d{1,2}(?:\.?\d{3}){2}-[\dkK]$", s_norm):
        return None, f"TELEFONO_ES_RUT ({s})"

    # Detectar prefijo extranjero explicito (ej. +34...)
    s_compacto = re.sub(r"[\s\-()]+", "", s_norm)
    if s_compacto.startswith("+") and not s_compacto.startswith("+56"):
        if TIENE_PHONENUMBERS:
            try:
                p_ext = phonenumbers.parse(s_compacto, None)
                if phonenumbers.is_valid_number(p_ext):
                    return None, f"TELEFONO_EXTRANJERO_VALIDO ({phonenumbers.format_number(p_ext, PhoneNumberFormat.E164)})"
            except NumberParseException:
                pass
        return None, f"TELEFONO_EXTRANJERO ({s})"

    # Caso especial de veracidad: "9 6456097" o "9-5762806" (9 separado + solo 7 digitos)
    # No es un numero de 8 digitos sin prefijo; le falta 1 digito en el cuerpo.
    if re.match(r"^(?:\+?56\s*)?9[\s\-]+\d{7}$", s_norm):
        return None, f"TELEFONO_INCOMPLETO_7_DIGITOS_TRAS_9 ({s})"

    digitos = re.sub(r"\D", "", s_norm)
    if not digitos:
        return None, f"TELEFONO_INVALIDO ({s})"

    # 1. Numero ya con prefijo pais 56 (11 digitos en Chile)
    if len(digitos) == 11 and digitos.startswith("56"):
        ok, fmt, _ = _validar_con_lib(f"+{digitos}", permitir_fijos)
        if ok:
            return fmt, None
        return None, f"TELEFONO_INVALIDO_LIBPHONENUMBER ({s})"

    # 2. Numero nacional completo de 9 digitos (9XXXXXXXX o fijo 35XXXXXXX / 2XXXXXXXX)
    if len(digitos) == 9:
        ok, fmt, _ = _validar_con_lib(f"+56{digitos}", permitir_fijos)
        if ok:
            return fmt, None
        return None, f"TELEFONO_INVALIDO_LIBPHONENUMBER ({s})"

    # 3. Regla solicitada: exactamente 8 digitos -> anteponer +569 y validar con libphonenumber
    if len(digitos) == 8:
        candidato = f"+569{digitos}"
        ok, fmt, _ = _validar_con_lib(candidato, permitir_fijos=False)
        if ok:
            return fmt, f"TELEFONO_8_DIGITOS_COMPLETADO_569 ({s} -> {fmt})"
        return None, f"TELEFONO_8_DIGITOS_INVALIDO ({s})"

    # 4. Cualquier otra longitud (7 digitos, 10 digitos, RUT pegado, etc.)
    return None, f"TELEFONO_INVALIDO_LIBPHONENUMBER ({s})"


def validar_telefono_unico(val, permitir_fijos: bool = False):
    """Para formularios de emprendedores (espera 1 celular, soporta varios separados por '/').
    Retorna (telefono_o_None, alerta_o_None)."""
    s = _a_texto_crudo(val)
    if not s or s.upper() == "NULL":
        return None, None

    if "/" in s:
        # Si escribieron dos telefonos separados por '/', tomar el primero valido y avisar si hay otro invalido
        return validar_telefonos_multiples(s, permitir_fijos=permitir_fijos, solo_primero=True)
    return _procesar_un_telefono(s, permitir_fijos=permitir_fijos)


def validar_telefonos_multiples(val, permitir_fijos: bool = True, solo_primero: bool = False):
    """Para Catastro PST (soporta multiples telefonos en una celda separados por '/', ';', '(56)').
    Retorna (telefonos_unidos_o_None, alerta_o_None)."""
    s = _a_texto_crudo(val)
    if not s or s.upper() == "NULL":
        return None, None

    partes = re.split(r"[/,;|\n]+|(?=\(56\))|(?=\+56)", s)
    validos, alertas = [], []
    for p in partes:
        p = p.strip()
        if not p:
            continue
        num, al = _procesar_un_telefono(p, permitir_fijos=permitir_fijos)
        if num and num not in validos:
            validos.append(num)
        if al and al not in alertas:
            alertas.append(al)

    if solo_primero:
        tel_final = validos[0] if validos else None
    else:
        tel_final = " / ".join(validos) if validos else None

    alerta_final = "; ".join(alertas) if alertas else None
    return tel_final, alerta_final
