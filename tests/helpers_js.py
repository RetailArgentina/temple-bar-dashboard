"""
Ayudantes compartidos de los tests que corren el JavaScript de las plantillas con Node.

Un test arma su script con piezas de la plantilla (una función por nombre, un bloque
/* X:START ... X:END */), lo ejecuta con Node y lee el resultado como JSON. Si el JS falla,
el AssertionError trae el mensaje de Node (con check=True solo se veía CalledProcessError).
"""
import json
import os
import re
import shutil
import subprocess

import pytest

requiere_node = pytest.mark.skipif(shutil.which("node") is None, reason="requiere Node")

_RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
_PLANTILLAS = {
    "dashboard": os.path.join(_RAIZ, "templates", "dashboard.html"),
    "destileria": os.path.join(_RAIZ, "templates", "destileria.html"),
    "producto": os.path.join(_RAIZ, "templates", "producto_preview.html"),
}


def plantilla(nombre="dashboard"):
    """Texto de la plantilla ('dashboard', 'destileria' o 'producto')."""
    with open(_PLANTILLAS[nombre], encoding="utf-8") as f:
        return f.read()


def funcion(html, nombre):
    """Código de `function nombre(...) {...}` (definida en la columna 0) tal cual está en `html`."""
    m = re.search(r"^function " + re.escape(nombre) + r"\(.*?^\}\n", html, re.S | re.M)
    assert m, f"no se encontró la función {nombre} en la plantilla"
    return m.group(0)


def bloque(html, nombre, con_marcas=False):
    """Contenido del bloque `/* NOMBRE:START ... */ ... /* NOMBRE:END */`; con_marcas=True lo
    devuelve completo (incluidos los comentarios de inicio y fin) más un salto de línea."""
    if con_marcas:
        m = re.search(r"/\* " + re.escape(nombre) + r":START.*?" + re.escape(nombre) + r":END \*/", html, re.S)
        assert m, f"no se encontró el bloque {nombre} en la plantilla"
        return m.group(0) + "\n"
    m = re.search(r"/\* " + re.escape(nombre) + r":START.*?\*/(.*?)/\* " + re.escape(nombre) + r":END \*/",
                  html, re.S)
    assert m, f"no se encontró el bloque {nombre} en la plantilla"
    return m.group(1)


def ejecutar_node(script):
    """Corre un script con Node y devuelve el proceso; si falla, AssertionError con lo que dijo Node."""
    r = subprocess.run(["node", str(script)], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, f"Node falló (código {r.returncode}):\n{r.stderr.strip()[:1500]}"
    return r


def correr_node(js, tmp_path, archivo="t.js"):
    """Escribe `js`, lo corre y devuelve lo que imprimió como JSON ya convertido a Python."""
    script = tmp_path / archivo
    script.write_text(js, encoding="utf-8")
    return json.loads(ejecutar_node(script).stdout)
