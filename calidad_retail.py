#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
calidad_retail.py — qué hace actualizar_retail.py cuando le falta un dato.

Antes, si fallaba cualquiera de las consultas, el tablero de Ventas se publicaba con ese dato
vacío y la corrida salía verde (solo quedaba un "⚠" en el log). Ahora cada dato tiene un nivel:

  obligatorio → si falta, NO se publica (queda el tablero de ayer) y la corrida sale roja.
  importante  → se publica, la corrida sale roja (mail de GitHub) y el badge del tablero avisa.
  accesorio   → se publica, la corrida sigue verde; queda en el log y en el detalle del badge.

Además de las consultas que fallan o vienen vacías, revisa tres casos de datos incompletos
(todos "importante"): filas de la planilla de Objetivos que no se pudieron leer, una marca con
venta en el último mes sin objetivo cargado, y MTD vacío con el mes todavía abierto.

No toca BigQuery: recibe lo que trajeron las consultas y sus errores.
Lo testea tests/test_calidad_retail.py.
"""
import calendar
from datetime import date

# Nivel y nombre legible de cada dato del paquete de actualizar_retail.main().
NIVELES = {
    "mensual": "obligatorio", "ventas": "obligatorio",
    "objetivos": "importante", "locales_obj": "importante", "local_mensual": "importante",
    "mtd": "importante", "loc_count": "importante",
    "turnos": "accesorio", "canal": "accesorio", "top10": "accesorio", "royalty": "accesorio",
    "ipc": "accesorio", "ultima_venta": "accesorio", "wtc": "accesorio", "historico": "accesorio",
}
ETIQUETAS = {
    "mensual": "Serie mensual", "ventas": "Ventas diarias (90 días)",
    "objetivos": "Objetivos", "locales_obj": "Objetivos por local", "local_mensual": "Ventas por local",
    "mtd": "Mismos días del mes", "loc_count": "Locales por mes",
    "turnos": "Turnos", "canal": "Canales", "top10": "Top 10", "royalty": "Royalties",
    "ipc": "IPC", "ultima_venta": "Última venta por local", "wtc": "WTC (Uruguay)",
    "historico": "Histórico de los Insights",
}
_ORDEN = {"obligatorio": 0, "importante": 1, "accesorio": 2}
# Datos en los que vacío es un resultado válido: cuentan solo si la consulta falló.
# (MTD vacío se revisa aparte: es normal con el mes completo.)
_SOLO_ERROR = {"historico", "wtc", "mtd"}
_MOTIVO_PUBLICO = {"error": "falló la consulta", "vacio": "vino vacío", "incompleto": "datos incompletos"}


def _vacio(valor):
    return valor is None or (hasattr(valor, "__len__") and len(valor) == 0)


def _mes_abierto(ventas):
    """True si el último día con ventas no es fin de mes (entonces MTD tiene que existir)."""
    if not ventas:
        return False
    ultimo = date.fromisoformat(max(r["d"] for r in ventas))
    return ultimo.day < calendar.monthrange(ultimo.year, ultimo.month)[1]


def _marcas_sin_objetivo(mensual, objetivos):
    """(mes, marcas) con venta en el último mes de la serie y sin objetivo (o en cero) ese mes.
    Una marca cerrada no tiene venta en el mes y no se le pide objetivo."""
    if not mensual:
        return None, []
    mes = max(r["mes"] for r in mensual)
    con_venta = sorted({r["m"] for r in mensual if r["mes"] == mes and (r.get("fac") or 0) > 0})
    return mes, [m for m in con_venta if not ((objetivos.get(m) or {}).get(mes) or {}).get("obj_fac")]


def evaluar(datos, errores):
    """Veredicto sobre el paquete de datos: {"publicar": bool, "rojo": bool, "faltantes": [...]}.

    datos: lo que trajeron las consultas (claves de NIVELES, más "objetivos_salteadas").
    errores: {clave: mensaje} de las consultas que lanzaron excepción.
    Cada faltante: {"dato", "etiqueta", "nivel", "motivo", "tipo"}, tipo = error | vacio | incompleto,
    ordenados de más grave a menos.
    """
    faltantes = []

    def anotar(dato, tipo, motivo):
        faltantes.append({"dato": dato, "etiqueta": ETIQUETAS[dato], "nivel": NIVELES[dato],
                          "motivo": motivo, "tipo": tipo})

    for dato in NIVELES:
        if dato in errores:
            anotar(dato, "error", f"falló la consulta: {errores[dato]}")
        elif dato not in _SOLO_ERROR and _vacio(datos.get(dato)):
            anotar(dato, "vacio", "vino vacío")

    # Con el mes abierto y sin MTD, el banner compararía N días contra el mes anterior entero
    # (daba −65% con el negocio creciendo)
    if "mtd" not in errores and datos.get("mtd") is None and _mes_abierto(datos.get("ventas")):
        anotar("mtd", "incompleto",
               "vino vacío con el mes en curso abierto: el banner no puede comparar los mismos días")

    if "objetivos" not in {f["dato"] for f in faltantes}:
        salteadas = datos.get("objetivos_salteadas") or []
        if salteadas:
            detalle = ", ".join(
                f"fila {s['fila']} ({' '.join(x for x in (s.get('marca', '?'), s.get('local'), s.get('mes', '?')) if x)}"
                f": {s.get('valor', '')})" for s in salteadas[:5])
            mas = f" y {len(salteadas) - 5} más" if len(salteadas) > 5 else ""
            anotar("objetivos", "incompleto",
                   (f"{len(salteadas)} filas de la planilla no se pudieron leer" if len(salteadas) > 1
                    else "1 fila de la planilla no se pudo leer") + f": {detalle}{mas}")
        mes, sin = _marcas_sin_objetivo(datos.get("mensual"), datos.get("objetivos") or {})
        if sin:
            anotar("objetivos", "incompleto", f"{', '.join(sin)} con venta y sin objetivo cargado para {mes}")

    faltantes.sort(key=lambda f: _ORDEN[f["nivel"]])
    niveles = {f["nivel"] for f in faltantes}
    return {"publicar": "obligatorio" not in niveles,
            "rojo": bool(niveles & {"obligatorio", "importante"}),
            "faltantes": faltantes}


def resumen(veredicto):
    """Líneas para el final del log de actualizar_retail.py."""
    if not veredicto["faltantes"]:
        return ["✓ Datos completos: se publica"]
    if not veredicto["publicar"]:
        cab = "✗ Faltan datos obligatorios: NO se publica (queda el tablero anterior) · corrida en rojo"
    elif veredicto["rojo"]:
        cab = "✗ Faltan datos importantes: se publica con aviso en el tablero · corrida en rojo"
    else:
        cab = "⚠ Faltan datos accesorios: se publica · corrida en verde"
    return [cab] + [f"  - {f['etiqueta']} ({f['nivel']}): {f['motivo']}" for f in veredicto["faltantes"]]


def para_tablero(veredicto):
    """Lo que se inyecta en el HTML (público): etiqueta, nivel y un motivo genérico, sin el
    texto del error, que puede traer datos internos."""
    return [{"etiqueta": f["etiqueta"], "nivel": f["nivel"], "motivo": _MOTIVO_PUBLICO[f["tipo"]]}
            for f in veredicto["faltantes"]]
