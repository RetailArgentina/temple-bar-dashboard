"""Guardia de los datos Sell In/Out del tablero de destilería.

Cada dato __SELLINOUT_*_JSON__ que inyecta generar_destileria_dashboard.py tiene que
existir en la plantilla, y la constante JS que lo recibe tiene que usarse en algún
lado: un dato que nadie lee es trabajo (y consultas a BigQuery) que no ve nadie.
"""
import os
import re

_RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def _leer(*partes):
    with open(os.path.join(_RAIZ, *partes), encoding="utf-8") as f:
        return f.read()


def _marcadores(texto):
    return set(re.findall(r"__SELLINOUT[A-Z_]*_JSON__", texto))


def test_cada_marcador_de_la_plantilla_lo_inyecta_el_script_y_viceversa():
    plantilla = _marcadores(_leer("templates", "destileria.html"))
    # el script arma la lista de datos como tabla ("SELLINOUT_X", receta) y reemplaza __X_JSON__
    script = {f"__{n}_JSON__" for n in re.findall(r'\(\s*"(SELLINOUT[A-Z_]*)"\s*,',
                                                 _leer("generar_destileria_dashboard.py"))}
    assert plantilla, "no se encontraron marcadores Sell In/Out en la plantilla"
    assert plantilla - script == set(), "marcadores sin dato inyectado"
    assert script - plantilla == set(), "datos inyectados sin marcador en la plantilla"


def test_cada_dato_sellinout_se_usa_en_el_js():
    html = _leer("templates", "destileria.html")
    sin_uso = []
    for nombre in re.findall(r"const (SELLINOUT[A-Z_]*)\s*=\s*__SELLINOUT", html):
        usos = len(re.findall(r"\b" + nombre + r"\b", html))
        if usos < 2:  # la única aparición es la propia declaración
            sin_uso.append(nombre)
    assert sin_uso == [], f"datos que el tablero no usa: {sin_uso}"
