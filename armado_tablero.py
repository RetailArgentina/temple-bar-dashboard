#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
armado_tablero.py — rellena los marcadores __X__ de templates/dashboard.html.

Una sola tabla (_PRODUCTORES) dice qué dato va en cada marcador. Agregar un dato al tablero
= una fila acá + el marcador en la plantilla; test_armado_tablero.py falla si los dos lados
no coinciden. No toca BigQuery ni archivos: recibe la plantilla y el paquete de datos, y la
hora como parámetro (mismo paquete y misma hora = mismo HTML).

Reglas:
  - Un marcador en la plantilla que acá no existe  → ValueError (nunca se publica a medias).
  - Un marcador de esta tabla que la plantilla no usa → se saltea (plantillas parciales, tests).
  - Un dato que falta (None / vacío) usa su valor de respaldo, igual que antes.
  - __TEMPLE_LOGO__ lo resuelve temple_theme.apply_theme, no este módulo.
"""
import json
import re
from datetime import datetime

MARCADORES_DEL_TEMA = frozenset({"__TEMPLE_LOGO__"})

_RE_MARCADOR = re.compile(r"__[A-Z][A-Z0-9_]*__")
_MESES_ES = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
             7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"}


def _json(valor):
    return json.dumps(valor, separators=(',', ':'))


# ── Productores: (marcador, función(datos, ahora) → texto) ───────────────────

def _con_respaldo(clave, respaldo):
    """JSON del dato; si falta o está vacío, el respaldo (como el `x or respaldo` de antes)."""
    return lambda datos, ahora: _json(datos.get(clave) or respaldo)


def _tal_cual(clave):
    """JSON del dato sin respaldo: None se publica como null (la regla del tablero no se evalúa)."""
    return lambda datos, ahora: _json(datos.get(clave))


def _mensual(datos):
    mensual = datos.get("mensual")
    if mensual is None:
        raise ValueError("armado_tablero: falta el dato 'mensual' (la serie mensual es obligatoria)")
    return mensual


def _meses(datos):
    return sorted({r["mes"] for r in _mensual(datos)})


def _frescura(datos, ahora):
    """(fecha legible, etiqueta, clase CSS) del badge de frescura del encabezado."""
    ventas = datos.get("ventas") or []
    if ventas:
        ultima = max(datetime.strptime(r["d"], "%Y-%m-%d").date() for r in ventas)
    else:
        ultima = ahora.date()
    dias = (ahora.date() - ultima).days
    fecha = f"{ultima.day} {_MESES_ES[ultima.month]} {ultima.year}"
    if dias <= 1:
        return fecha, "actualizado hoy", "data-badge-fresh"
    if dias <= 3:
        return fecha, f"hace {dias} días", "data-badge-fresh"
    if dias <= 7:
        return fecha, f"hace {dias} días", "data-badge-warn"
    return fecha, f"hace {dias} días", "data-badge-stale"


# El orden es el de reemplazo (el mismo que tenía generate_html_from_file).
_PRODUCTORES = [
    ("__INSIGHTS_HTML__",         lambda d, a: d.get("insights_html", "")),
    ("__INSIGHTS_DATE__",         lambda d, a: d.get("insights_date", "")),
    ("__LAST_DATA_DATE__",        lambda d, a: _frescura(d, a)[0]),
    ("__DAYS_STALE_LABEL__",      lambda d, a: _frescura(d, a)[1]),
    ("__BADGE_CLASS__",           lambda d, a: _frescura(d, a)[2]),
    ("__MENSUAL_JSON__",          lambda d, a: _json(_mensual(d))),
    ("__TURNOS_JSON__",           _con_respaldo("turnos", [])),
    ("__CANAL_JSON__",            _con_respaldo("canal", [])),
    ("__TOP10_JSON__",            _con_respaldo("top10", [])),
    ("__PD_JSON__",               _con_respaldo("pd", {})),
    ("__STATE_FROM_MES__",        lambda d, a: (_meses(d) or [""])[0]),
    ("__STATE_TO_MES__",          lambda d, a: (_meses(d) or [""])[-1]),
    ("__PRESET_MESES_JSON__",     _con_respaldo("preset_meses", {})),
    ("__LATEST_MES__",            lambda d, a: (_meses(d) or [""])[-1]),
    ("__SNAPSHOT_DATE__",         lambda d, a: a.strftime("%Y-%m-%d")),
    ("__LOCAL_MENSUAL_JSON__",    _con_respaldo("local_mensual", [])),
    ("__OBJETIVOS_JSON__",        _con_respaldo("objetivos", {})),
    ("__IPC_JSON__",              _tal_cual("ipc")),
    ("__ULTIMA_VENTA_JSON__",     _tal_cual("ultima_venta")),
    ("__MTD_JSON__",              _tal_cual("mtd")),
    ("__WTC_INFO_JSON__",         _tal_cual("wtc_info")),
    ("__CERRADOS_JSON__",         _con_respaldo("cerrados", {"marcas": {}, "locales": {}})),
    ("__ROYALTY_JSON__",          _con_respaldo("royalty", {"monthly": {}, "avgPct": {}})),
    ("__LOCALES_OBJ_JSON__",      _con_respaldo("locales_obj", [])),
    ("__DIAS_JSON__",             _con_respaldo("dias", {})),
    ("__LOC_COUNT_BY_MES_JSON__", _con_respaldo("loc_count", {})),
    ("__FALTANTES_JSON__",        _con_respaldo("faltantes", [])),   # calidad_retail.para_tablero
]

MARCADORES = tuple(m for m, _ in _PRODUCTORES)

# Marcadores que dejan una línea "✓ X inyectado" en el log del pipeline (clave del dato, etiqueta).
_LOG = {
    "__MENSUAL_JSON__": ("mensual", "MENSUAL"), "__OBJETIVOS_JSON__": ("objetivos", "OBJETIVOS"),
    "__IPC_JSON__": ("ipc", "IPC"), "__ULTIMA_VENTA_JSON__": ("ultima_venta", "ULTIMA_VENTA"),
    "__MTD_JSON__": ("mtd", "MTD"), "__ROYALTY_JSON__": ("royalty", "ROYALTY"),
    "__LOCALES_OBJ_JSON__": ("locales_obj", "LOCALES_OBJ"), "__DIAS_JSON__": ("dias", "DIAS"),
    "__LOC_COUNT_BY_MES_JSON__": ("loc_count", "LOC_COUNT_BY_MES"),
    "__LOCAL_MENSUAL_JSON__": ("local_mensual", "LOCAL_MENSUAL"),
}


def _linea_log(marcador, datos):
    clave, etiqueta = _LOG[marcador]
    valor = datos.get(clave)
    if valor is None:
        return f"  ✓ {etiqueta} inyectado (sin datos)"
    if clave == "ipc":
        return f"  ✓ {etiqueta} inyectado (base {valor.get('base')})"
    if hasattr(valor, "__len__"):
        return f"  ✓ {etiqueta} inyectado ({len(valor)})"
    return f"  ✓ {etiqueta} inyectado"


def armar_html(plantilla, datos, ahora, log=print):
    """Devuelve la plantilla con todos sus marcadores reemplazados. Ver reglas arriba."""
    desconocidos = sorted(set(_RE_MARCADOR.findall(plantilla)) - set(MARCADORES) - MARCADORES_DEL_TEMA)
    if desconocidos:
        raise ValueError(
            "armado_tablero: la plantilla tiene marcadores sin dato: " + ", ".join(desconocidos)
            + " — agregarlos a _PRODUCTORES (o corregir la plantilla)")
    html = plantilla
    for marcador, producir in _PRODUCTORES:
        if marcador not in html:
            continue
        html = html.replace(marcador, producir(datos, ahora))
        if marcador in _LOG:
            log(_linea_log(marcador, datos))
    return html
