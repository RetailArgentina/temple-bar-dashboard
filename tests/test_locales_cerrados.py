"""
locales_cerrados: el único lugar donde se anota qué marcas/locales cerraron y cuándo.
Regla: un local cerrado deja de generar alertas desde el DÍA SIGUIENTE a su última venta.
"""
from datetime import date

import pytest

import locales_cerrados as lc

LISTA = {"marcas": {"Feriado": "2026-10-29"},
         "locales": {"Patagonia|SFE - ROSARIO LA FLORIDA": "2026-10-12",
                     "Temple|PINAMAR": "2026-04-04"}}


# ── esta_cerrado ─────────────────────────────────────────────────────────────

def test_cerrado_vale_solo_desde_el_dia_siguiente_a_la_ultima_venta():
    assert lc.esta_cerrado("Feriado", None, date(2026, 10, 29), LISTA) is False
    assert lc.esta_cerrado("Feriado", None, date(2026, 10, 30), LISTA) is True


def test_toda_la_marca_cerrada_incluye_cualquiera_de_sus_locales():
    assert lc.esta_cerrado("Feriado", "COGHLAN", date(2026, 11, 5), LISTA) is True


def test_local_cerrado_ignora_espacios_alrededor_del_nombre():
    assert lc.esta_cerrado("Patagonia", "SFE - ROSARIO LA FLORIDA ", date(2026, 11, 1), LISTA) is True


def test_otro_local_de_la_misma_marca_no_esta_cerrado():
    assert lc.esta_cerrado("Patagonia", "USHUAIA", date(2026, 11, 1), LISTA) is False


def test_mismo_nombre_en_otra_marca_no_esta_cerrado():
    assert lc.esta_cerrado("Temple", "SFE - ROSARIO LA FLORIDA", date(2026, 11, 1), LISTA) is False


def test_local_cerrado_antes_de_la_fecha_de_cierre_sigue_abierto():
    assert lc.esta_cerrado("Temple", "PINAMAR", date(2026, 4, 4), LISTA) is False
    assert lc.esta_cerrado("Temple", "PINAMAR", date(2026, 11, 12), LISTA) is True


def test_sin_lista_usa_la_lista_real():
    assert lc.esta_cerrado("Feriado", None, date(2099, 1, 1)) is True


# ── validar / ultima_venta_marca ─────────────────────────────────────────────

def test_la_lista_real_es_valida():
    lc.validar(lc.CERRADOS)


def test_la_lista_real_tiene_los_cierres_confirmados_en_bigquery():
    # Última venta verificada en BigQuery el 21/12/2026.
    assert lc.ultima_venta_marca("Feriado") == date(2026, 10, 29)
    for marca, local, ultima in [("Patagonia", "SFE - ROSARIO LA FLORIDA", date(2026, 10, 12)),
                                 ("Patagonia", "COMODORO", date(2026, 11, 29)),
                                 ("Patagonia", "RADA TILLY", date(2026, 11, 29)),
                                 ("Temple", "PINAMAR", date(2026, 4, 4))]:
        assert lc.esta_cerrado(marca, local, ultima) is False      # el día de la última venta
        assert lc.esta_cerrado(marca, local, date.fromordinal(ultima.toordinal() + 1)) is True


def test_validar_rechaza_fecha_mal_escrita():
    with pytest.raises(ValueError, match="Feriado"):
        lc.validar({"marcas": {"Feriado": "29/10/2026"}, "locales": {}})


def test_validar_rechaza_local_sin_marca():
    with pytest.raises(ValueError, match="PINAMAR"):
        lc.validar({"marcas": {}, "locales": {"PINAMAR": "2026-04-04"}})


def test_ultima_venta_de_una_marca():
    assert lc.ultima_venta_marca("Feriado", LISTA) == date(2026, 10, 29)
    assert lc.ultima_venta_marca("Temple", LISTA) is None


# ── filtrar_hallazgos (alertas semanales) ────────────────────────────────────

def _h(marca, local):
    return {"marca": marca, "local": local, "categoria": "Performance", "severidad": "Alta",
            "mensaje": f"{marca} {local}"}


def test_filtrar_hallazgos_saca_los_de_locales_y_marcas_cerradas():
    hallazgos = [_h("Feriado", None), _h("Feriado", "COGHLAN"),
                 _h("Patagonia", "SFE - ROSARIO LA FLORIDA"), _h("Patagonia", "USHUAIA"),
                 _h("Patagonia", None), _h("Temple", "PINAMAR")]
    quedan = lc.filtrar_hallazgos(hallazgos, date(2026, 12, 21), LISTA)
    assert [(h["marca"], h["local"]) for h in quedan] == [("Patagonia", "USHUAIA"), ("Patagonia", None)]


def test_filtrar_hallazgos_no_muta_la_lista_recibida():
    hallazgos = [_h("Feriado", None), _h("Temple", "SOHO")]
    lc.filtrar_hallazgos(hallazgos, date(2026, 12, 21), LISTA)
    assert len(hallazgos) == 2


# ── locales_sin_venta_no_cerrados (aviso del pipeline) ───────────────────────

def _uv(marca, local, ultima):
    return {"m": marca, "l": local, "u": ultima}


def test_avisa_los_locales_con_mas_de_7_dias_sin_venta_que_no_estan_cerrados():
    filas = [_uv("Temple", "SOHO", "2026-12-20"),            # 1 día
             _uv("Temple", "PALERMO", "2026-12-14"),         # 7 días: todavía no
             _uv("Temple", "BELGRANO", "2026-12-13"),        # 8 días
             _uv("Patagonia", "USHUAIA", "2026-12-01")]      # 20 días
    r = lc.locales_sin_venta_no_cerrados(filas, date(2026, 12, 21), 7, LISTA)
    assert r == [("Patagonia", "USHUAIA", 20), ("Temple", "BELGRANO", 8)]


def test_no_avisa_los_que_ya_estan_cerrados():
    filas = [_uv("Patagonia", "SFE - ROSARIO LA FLORIDA", "2026-10-12"), _uv("Feriado", "COGHLAN", "2026-10-29")]
    assert lc.locales_sin_venta_no_cerrados(filas, date(2026, 12, 21), 7, LISTA) == []


def test_sin_dato_de_ultima_venta_no_avisa_nada():
    assert lc.locales_sin_venta_no_cerrados(None, date(2026, 12, 21), 7, LISTA) == []
