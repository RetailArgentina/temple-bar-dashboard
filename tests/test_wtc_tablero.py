"""
aplicar_wtc: todo el paso WTC del tablero retail en un orden fijo (primero se suma al real,
después se descuenta el objetivo de los meses sin carga). Las dos funciones que encadena
se prueban por separado en test_wtc.py; acá solo el encadenamiento. Datos sintéticos.
"""
import copy
from datetime import date

from wtc import aplicar_wtc

HOY = date(2026, 12, 18)

WTC_OK = {"filas": [{"mes": "2026-10", "facturacion_uyu": 2000000, "ordenes": 50}],
          "cotizaciones": {"2026-10": 25.0}}


def _entradas():
    mensual = [{"mes": "2026-10", "m": "Patagonia", "fac": 1000, "ord": 100, "tick": 10000},
               {"mes": "2026-10", "m": "Temple", "fac": 500, "ord": 50, "tick": 10000}]
    local_mensual = [{"mes": "2026-10", "m": "Patagonia", "l": "ARISTIDES", "fac": 10.0, "ord": 5}]
    locales_obj = [{"b": "P", "l": "WTC", "d": {"2026-10": [0, 80.0, 0, 40]}}]
    loc_count = {"2026-10": {"P": 10, "T": 5}}
    objetivos = {"Patagonia": {"2026-10": {"obj_fac": 500, "obj_ord": 900}}}
    return mensual, local_mensual, locales_obj, loc_count, objetivos


def test_aplicar_wtc_devuelve_todo_el_paso_en_un_dict():
    r = aplicar_wtc(WTC_OK, *_entradas(), HOY)
    assert set(r) == {"mensual", "local_mensual", "locales_obj", "loc_count", "objetivos", "info"}
    assert next(x for x in r["mensual"] if x["m"] == "Patagonia")["fac"] == 1050
    assert r["info"]["meses"] == ["2026-10"]


def test_aplicar_wtc_con_carga_no_descuenta_el_objetivo():
    r = aplicar_wtc(WTC_OK, *_entradas(), HOY)
    assert r["info"]["obj_descontado"] == {}
    assert r["objetivos"] == _entradas()[4]


def test_aplicar_wtc_sin_carga_descuenta_el_objetivo_de_wtc_de_patagonia():
    # 80 M y 40 órdenes de objetivo de WTC se sacan del objetivo de Patagonia (500 / 900).
    r = aplicar_wtc(None, *_entradas(), HOY)
    assert r["info"]["error"] is True
    assert r["info"]["obj_descontado"] == {"2026-10": 80.0}
    assert r["objetivos"]["Patagonia"]["2026-10"] == {"obj_fac": 420, "obj_ord": 860}


def test_aplicar_wtc_no_muta_lo_que_recibe():
    ent = _entradas()
    copia = copy.deepcopy(ent)
    aplicar_wtc(WTC_OK, *ent, HOY)
    assert ent == copia
