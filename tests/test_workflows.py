"""
Los tests corren solos en GitHub (tests.yml) y NUNCA son parte del pipeline de producción:
un test roto no puede frenar la actualización diaria de los tableros.
"""
import os

_WF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".github", "workflows")


def _leer(nombre):
    with open(os.path.join(_WF, nombre), encoding="utf-8") as f:
        return f.read()


def test_tests_yml_corre_pytest_en_push_y_pull_request():
    t = _leer("tests.yml")
    assert "pytest" in t
    assert "push:" in t and "pull_request:" in t


def test_tests_yml_no_se_dispara_por_horario_ni_a_mano():
    t = _leer("tests.yml")
    assert "schedule" not in t and "workflow_dispatch" not in t


def test_tests_yml_tiene_node_para_los_tests_de_javascript():
    assert "setup-node" in _leer("tests.yml")


def test_el_pipeline_de_produccion_no_corre_tests():
    assert "pytest" not in _leer("actualizar-pipeline.yml")
