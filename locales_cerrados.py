#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
locales_cerrados.py — el único lugar donde se anota qué marcas y locales cerraron.

Cuando cierra un local: agregar UNA línea en CERRADOS["locales"] (o en "marcas" si cierra
toda la marca) con la fecha de su ÚLTIMA VENTA (`YYYY-MM-DD`, la que muestra BigQuery).
De ahí lo leen el tablero retail (alertas "Sin datos", cartel de atraso), el sync de Feriado
(chequeo de gap) y las alertas semanales de los lunes.

Regla: un local cerrado deja de generar alertas desde el DÍA SIGUIENTE a su última venta.
Clave de local: "Marca|LOCAL" tal cual figura en BigQuery (se ignoran espacios en los bordes).
Si un local lleva más de 7 días sin vender y no está acá, el pipeline avisa en el log.
"""
from datetime import datetime

CERRADOS = {
    "marcas": {
        "Feriado": "2026-10-29",
    },
    "locales": {
        "Patagonia|COMODORO": "2026-11-29",
        "Patagonia|RADA TILLY": "2026-11-29",
        "Patagonia|SFE - ROSARIO LA FLORIDA": "2026-10-12",
        "Temple|GUEMES": "2026-12-16",
        "Temple|PINAMAR": "2026-04-04",
        "Temple|RECOLETA JUNIN": "2025-05-25",   # sigue en la planilla de Objetivos (solo lectura)
    },
}


def _fecha(texto, donde):
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ValueError(f"locales_cerrados: fecha inválida en {donde}: {texto!r} (se espera YYYY-MM-DD)")


def validar(cerrados=None):
    """Falla con un mensaje claro si la lista está mal escrita (fecha rota, local sin marca)."""
    cerrados = CERRADOS if cerrados is None else cerrados
    for marca, f in cerrados.get("marcas", {}).items():
        _fecha(f, f"marcas/{marca}")
    for clave, f in cerrados.get("locales", {}).items():
        if "|" not in clave:
            raise ValueError(f"locales_cerrados: la clave {clave!r} debe ser 'Marca|LOCAL'")
        _fecha(f, f"locales/{clave}")


def ultima_venta_marca(marca, cerrados=None):
    """Fecha de última venta de una marca cerrada, o None si la marca no cerró."""
    cerrados = CERRADOS if cerrados is None else cerrados
    f = cerrados.get("marcas", {}).get(marca)
    return _fecha(f, f"marcas/{marca}") if f else None


def esta_cerrado(marca, local, hoy, cerrados=None):
    """True si la marca (o el local) ya cerró: `hoy` es posterior a su última venta."""
    cerrados = CERRADOS if cerrados is None else cerrados
    f = cerrados.get("marcas", {}).get(marca)
    if not f and local is not None:
        f = cerrados.get("locales", {}).get(f"{marca}|{str(local).strip()}")
    if not f:
        return False
    return hoy > _fecha(f, f"{marca}|{local}")


def filtrar_hallazgos(hallazgos, hoy, cerrados=None):
    """Alertas semanales: saca los hallazgos de marcas/locales cerrados. No muta la lista."""
    return [h for h in hallazgos if not esta_cerrado(h.get("marca"), h.get("local"), hoy, cerrados)]


def locales_sin_venta_no_cerrados(ultima_venta, hoy, dias=7, cerrados=None):
    """[(marca, local, días sin venta)] de los que llevan MÁS de `dias` días sin vender y no
    figuran como cerrados: candidatos a agregar a CERRADOS. Más atrasados primero.
    `ultima_venta` = filas {"m","l","u"} de fetch_ultima_venta_local (None si la consulta falló)."""
    if not ultima_venta:
        return []
    r = []
    for fila in ultima_venta:
        atraso = (hoy - _fecha(fila["u"], f"ultima_venta/{fila['m']}|{fila['l']}")).days
        if atraso > dias and not esta_cerrado(fila["m"], fila["l"], hoy, cerrados):
            r.append((fila["m"], fila["l"], atraso))
    return sorted(r, key=lambda x: (-x[2], x[0], x[1]))
