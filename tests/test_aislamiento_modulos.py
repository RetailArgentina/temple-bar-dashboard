"""
Ningún test puede dejar módulos falsos instalados para los demás: la suite tiene que dar lo
mismo corrida entera que archivo por archivo. test_contabilium_reconciliacion.py reemplazaba
google.cloud.bigquery por un falso al importarse (durante la recolección) y no lo devolvía.
"""


def test_google_cloud_bigquery_es_el_real():
    from google.cloud import bigquery
    assert hasattr(bigquery, "SchemaField"), "bigquery quedó reemplazado por un módulo falso"


def test_sys_modules_y_el_atributo_de_google_cloud_coinciden():
    import sys
    import google.cloud
    assert sys.modules["google.cloud.bigquery"] is google.cloud.bigquery


def test_las_variables_minimas_de_la_app_estan_definidas_para_los_tests():
    # config.py exige estas cuatro al importar app; sin ellas test_cache y test_wtc_admin no arrancan.
    import os
    for nombre in ("FLASK_SECRET_KEY", "OAUTH_CLIENT_ID", "OAUTH_CLIENT_SECRET", "CACHE_BUCKET"):
        assert os.environ.get(nombre), f"falta {nombre}: lo define tests/conftest.py"


def test_crear_un_cliente_de_google_cloud_no_necesita_credenciales_reales():
    # app.py crea bigquery.Client al importarse; en GitHub no hay credenciales y los tests de
    # test_dashboard / test_pipeline fallaban con DefaultCredentialsError.
    from google.cloud import bigquery
    bigquery.Client(project="test-project")
