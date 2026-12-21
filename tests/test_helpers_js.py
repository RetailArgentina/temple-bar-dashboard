"""
helpers_js: lo común de los tests que corren JavaScript de las plantillas con Node
(extraer una función o un bloque por nombre, ejecutar, devolver el resultado como Python).
"""
import pytest

from tests.helpers_js import bloque, correr_node, ejecutar_node, funcion, plantilla, requiere_node

HTML = """<script>
/* CORE:START — comentario del bloque */
const A = 1;
function sumar(a, b){
  return a + b;
}
/* CORE:END */
function otra(){
  return 7;
}
</script>"""


def test_funcion_extrae_solo_esa_funcion_completa():
    f = funcion(HTML, "sumar")
    assert f.startswith("function sumar(a, b){") and f.rstrip().endswith("}")
    assert "otra" not in f


def test_funcion_inexistente_falla_nombrandola():
    with pytest.raises(AssertionError, match="noExiste"):
        funcion(HTML, "noExiste")


def test_bloque_sin_marcas_devuelve_solo_el_contenido():
    b = bloque(HTML, "CORE")
    assert "const A = 1;" in b and "CORE:START" not in b and "CORE:END" not in b


def test_bloque_con_marcas_las_incluye():
    b = bloque(HTML, "CORE", con_marcas=True)
    assert b.startswith("/* CORE:START") and b.rstrip().endswith("CORE:END */")


def test_bloque_inexistente_falla_nombrandolo():
    with pytest.raises(AssertionError, match="NADA"):
        bloque(HTML, "NADA")


def test_plantilla_lee_las_plantillas_conocidas():
    for nombre, marca in [("dashboard", "FINANZAS_CORE"), ("destileria", "function"), ("producto", "function")]:
        assert marca in plantilla(nombre)


def test_plantilla_desconocida_falla():
    with pytest.raises(KeyError):
        plantilla("no_existe")


@requiere_node
def test_correr_node_devuelve_el_json_como_python(tmp_path):
    js = funcion(HTML, "sumar") + "\nconsole.log(JSON.stringify(sumar(2, 3)));"
    assert correr_node(js, tmp_path) == 5


@requiere_node
def test_un_error_de_javascript_muestra_el_mensaje_de_node(tmp_path):
    with pytest.raises(AssertionError, match="ReferenceError.*noDefinida"):
        correr_node("console.log(noDefinida);", tmp_path)


@requiere_node
def test_ejecutar_node_devuelve_el_proceso_para_quien_lo_necesite(tmp_path):
    script = tmp_path / "x.js"
    script.write_text("console.log(JSON.stringify([1,2]));", encoding="utf-8")
    assert ejecutar_node(script).stdout.strip() == "[1,2]"
