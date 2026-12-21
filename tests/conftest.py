"""
Preparación común de los tests (pytest la carga sola, antes de recolectar los archivos).

config.py exige estas variables al importar app; test_cache.py y test_wtc_admin.py no las
fijaban y fallaban en cualquier máquina que no las tuviera ya en el entorno (por ejemplo una
instalación limpia de GitHub Actions). setdefault: si el entorno ya las trae, se respetan.
Los tests que prueban "variable faltante" o valores propios usan patch.dict / monkeypatch.
"""
import os

os.environ.setdefault("FLASK_SECRET_KEY", "test-secret-key-for-testing-only-x")
os.environ.setdefault("OAUTH_CLIENT_ID", "test-client-id.apps.googleusercontent.com")
os.environ.setdefault("OAUTH_CLIENT_SECRET", "test-client-secret")
os.environ.setdefault("CACHE_BUCKET", "test-bucket")


# app.py crea bigquery.Client al importarse. En una máquina sin credenciales de Google (GitHub
# Actions) eso fallaba con DefaultCredentialsError en test_dashboard y test_pipeline. Credenciales
# anónimas falsas: los clientes se crean igual y ningún test sale a la red con ellas.
import google.auth
import google.auth.credentials


def _default_de_prueba(*args, **kwargs):
    return google.auth.credentials.AnonymousCredentials(), "test-project"


google.auth.default = _default_de_prueba
