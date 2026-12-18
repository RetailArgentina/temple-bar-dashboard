"""
Tests de caracterización del paso WTC del tablero retail (Uruguay, carga manual):
incorporar_wtc suma WTC a Patagonia y descontar_obj_wtc_sin_carga saca su objetivo
cuando no se sumó. Datos sintéticos; las funciones son puras (no mutan sus entradas).
"""
import copy
from datetime import date

HOY = date(2026, 12, 18)


def _funcs():
    # Se importan de donde vivan hoy; el paso de refactor las mueve y ajusta este import.
    import actualizar_retail as ar
    return ar.incorporar_wtc, ar.descontar_obj_wtc_sin_carga


def _base():
    mensual = [{"mes": "2026-10", "m": "Patagonia", "fac": 1000, "ord": 100, "tick": 10000},
               {"mes": "2026-10", "m": "Temple", "fac": 500, "ord": 50, "tick": 10000}]
    local_mensual = [{"mes": "2026-10", "m": "Patagonia", "l": "ARISTIDES", "fac": 10.0, "ord": 5}]
    locales_obj = [{"b": "P", "l": "WTC", "d": {"2026-10": [0, 80.0, 0, 40]}}]
    loc_count = {"2026-10": {"P": 10, "T": 5}}
    return mensual, local_mensual, locales_obj, loc_count


WTC_OK = {"filas": [{"mes": "2026-10", "facturacion_uyu": 2000000, "ordenes": 50}],
          "cotizaciones": {"2026-10": 25.0}}


def test_incorporar_wtc_suma_el_mes_cargado_a_patagonia():
    incorporar, _ = _funcs()
    mensual, lm, lo, lc = _base()
    m, lm2, lo2, lc2, info = incorporar(WTC_OK, mensual, lm, lo, lc, HOY)
    pat = next(r for r in m if r["m"] == "Patagonia")
    assert pat["fac"] == 1050          # 1000 + 50 M (2.000.000 UYU x 25 / 1e6)
    assert pat["ord"] == 150
    assert pat["tick"] == 340000       # (10000*100 + 50e6) / 150
    assert next(r for r in m if r["m"] == "Temple")["fac"] == 500
    assert {"mes": "2026-10", "m": "Patagonia", "l": "WTC", "fac": 50.0, "ord": 50} in lm2
    assert lo2[0]["d"]["2026-10"][0] == 50.0 and lo2[0]["d"]["2026-10"][2] == 50
    assert lc2["2026-10"]["P"] == 11
    assert info["meses"] == ["2026-10"] and info["error"] is False
    assert info["sin_cotizacion"] == []
    assert info["mes_actual"] == "2026-12" and info["ultimo_cerrado"] == "2026-11"
    assert info["falta_ultimo_cerrado"] is True and info["falta_mes_actual"] is True


def test_incorporar_wtc_no_muta_las_entradas():
    incorporar, _ = _funcs()
    entradas = _base()
    copia = copy.deepcopy(entradas)
    incorporar(WTC_OK, *entradas, HOY)
    assert entradas == copia


def test_incorporar_wtc_sin_datos_devuelve_copias_y_marca_error():
    incorporar, _ = _funcs()
    mensual, lm, lo, lc = _base()
    m, lm2, lo2, lc2, info = incorporar(None, mensual, lm, lo, lc, HOY)
    assert (m, lm2, lo2, lc2) == (mensual, lm, lo, lc)
    assert m is not mensual
    assert info["error"] is True and info["meses"] == []
    assert info["falta_ultimo_cerrado"] is True


def test_incorporar_wtc_mes_sin_cotizacion_no_se_suma():
    incorporar, _ = _funcs()
    mensual, lm, lo, lc = _base()
    wtc = {"filas": WTC_OK["filas"], "cotizaciones": {}}
    m, _, _, _, info = incorporar(wtc, mensual, lm, lo, lc, HOY)
    assert next(r for r in m if r["m"] == "Patagonia")["fac"] == 1000
    assert info["meses"] == [] and info["sin_cotizacion"] == ["2026-10"]


def test_incorporar_wtc_ignora_meses_que_no_estan_en_mensual():
    incorporar, _ = _funcs()
    mensual, lm, lo, lc = _base()
    wtc = {"filas": [{"mes": "2026-09", "facturacion_uyu": 1, "ordenes": 1}],
           "cotizaciones": {"2026-09": 25.0}}
    m, _, _, _, info = incorporar(wtc, mensual, lm, lo, lc, HOY)
    assert len(m) == 2 and info["meses"] == []


def test_incorporar_wtc_marca_cargado_el_ultimo_mes_cerrado():
    incorporar, _ = _funcs()
    mensual, lm, lo, lc = _base()
    wtc = {"filas": [{"mes": "2026-11", "facturacion_uyu": 1, "ordenes": 1}], "cotizaciones": {}}
    _, _, _, _, info = incorporar(wtc, mensual, lm, lo, lc, HOY)
    assert info["falta_ultimo_cerrado"] is False


def _objetivos():
    return {"Patagonia": {"2026-11": {"obj_fac": 500, "obj_ord": 900},
                          "2026-12": {"obj_fac": 600, "obj_ord": 950},
                          "2027-01": {"obj_fac": 700, "obj_ord": 990}}}


def _locales_obj_wtc():
    return [{"b": "P", "l": "WTC", "d": {"2026-11": [0, 100.5, 0, 200],
                                         "2026-12": [0, 90.0, 0, 150],
                                         "2027-01": [0, 80.0, 0, 100]}}]


def test_descontar_saca_el_objetivo_wtc_de_los_meses_sin_carga_hasta_el_actual():
    _, descontar = _funcs()
    info = {"meses": [], "mes_actual": "2026-12"}
    objs, descontado = descontar(_objetivos(), _locales_obj_wtc(), info)
    assert objs["Patagonia"]["2026-11"] == {"obj_fac": 400, "obj_ord": 700}   # round(100.5)=100
    assert objs["Patagonia"]["2026-12"] == {"obj_fac": 510, "obj_ord": 800}
    assert objs["Patagonia"]["2027-01"] == {"obj_fac": 700, "obj_ord": 990}   # futuro: no se toca
    assert descontado == {"2026-11": 100.5, "2026-12": 90.0}


def test_descontar_no_toca_los_meses_donde_wtc_si_se_sumo():
    _, descontar = _funcs()
    info = {"meses": ["2026-11"], "mes_actual": "2026-12"}
    objs, descontado = descontar(_objetivos(), _locales_obj_wtc(), info)
    assert objs["Patagonia"]["2026-11"] == {"obj_fac": 500, "obj_ord": 900}
    assert list(descontado) == ["2026-12"]


def test_descontar_sin_fila_wtc_devuelve_lo_mismo_y_no_muta():
    _, descontar = _funcs()
    entrada = _objetivos()
    copia = copy.deepcopy(entrada)
    objs, descontado = descontar(entrada, [], {"meses": [], "mes_actual": "2026-12"})
    assert objs == copia and descontado == {} and entrada == copia


def test_descontar_nunca_deja_el_objetivo_negativo():
    _, descontar = _funcs()
    objs_in = {"Patagonia": {"2026-11": {"obj_fac": 50, "obj_ord": 10}}}
    objs, _ = descontar(objs_in, _locales_obj_wtc(), {"meses": [], "mes_actual": "2026-12"})
    assert objs["Patagonia"]["2026-11"] == {"obj_fac": 0, "obj_ord": 0}
