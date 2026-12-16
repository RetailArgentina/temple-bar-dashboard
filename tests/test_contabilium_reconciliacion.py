"""Tests de la reconciliación BQ vs API del sync de Contabilium (sin red ni BQ)."""
import os, sys, types

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("CONTABILIUM_EMAIL", "x")
os.environ.setdefault("CONTABILIUM_APIKEY", "x")

# Evitar que el import cree un cliente real de BigQuery
fake_bq = types.ModuleType("google.cloud.bigquery")
fake_bq.Client = lambda **k: None
import google.cloud
sys.modules["google.cloud.bigquery"] = fake_bq
google.cloud.bigquery = fake_bq

import contabilium_sync_bq as s


def test_borrador_autorizado_se_refresca():
    lista = [{"Id": 1, "TipoFc": "FCA", "Numero": "0002-00007777", "Cae": "123"}]
    bq = {1: ("0002-00000000", None)}
    assert s.ids_a_refrescar(lista, bq) == {1}


def test_cae_ya_cargado_pero_numero_viejo_se_refresca():
    lista = [{"Id": 1, "TipoFc": "FCA", "Numero": "0002-00007142", "Cae": "86"}]
    bq = {1: ("0002-00000000", "86")}
    assert s.ids_a_refrescar(lista, bq) == {1}


def test_factura_igual_no_se_refresca():
    lista = [{"Id": 1, "TipoFc": "FCA", "Numero": "0002-00007777", "Cae": "123"}]
    bq = {1: ("0002-00007777", "123")}
    assert s.ids_a_refrescar(lista, bq) == set()


def test_nota_credito_sin_cae_en_ambos_no_se_refresca():
    lista = [{"Id": 2, "TipoFc": "NCT", "Numero": "0002-00000033", "Cae": None}]
    bq = {2: ("0002-00000033", None)}
    assert s.ids_a_refrescar(lista, bq) == set()


def test_cot_y_nuevos_no_cuentan_como_cambiados():
    lista = [{"Id": 3, "TipoFc": "COT", "Numero": "0002-1", "Cae": None},
             {"Id": 4, "TipoFc": "FCA", "Numero": "0002-2", "Cae": "9"}]
    assert s.ids_a_refrescar(lista, {3: ("0002-0", None)}) == set()


def test_candidatos_borrado():
    lista = [{"Id": 1}, {"Id": 2}]
    bq = {1: ("a", None), 2: ("b", None), 3: ("c", None)}
    assert s.candidatos_borrado(lista, bq) == {3}
