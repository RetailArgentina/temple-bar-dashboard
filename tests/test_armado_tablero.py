"""
Armado del tablero retail: rellena los marcadores __X__ de templates/dashboard.html.
armar_html(plantilla, datos, ahora) es puro: mismo paquete de datos y misma hora = mismo HTML.
"""
import copy
import re
from datetime import datetime
from pathlib import Path

import pytest

from armado_tablero import MARCADORES, MARCADORES_DEL_TEMA, armar_html

PLANTILLA = Path(__file__).resolve().parent.parent / "templates" / "dashboard.html"
RE_MARCADOR = re.compile(r"__[A-Z][A-Z0-9_]*__")
AHORA = datetime(2026, 12, 21, 10, 0)


def _datos(**extra):
    d = {"mensual": [{"mes": "2026-10", "m": "Temple", "fac": 1, "ord": 1, "tick": 1},
                     {"mes": "2026-12", "m": "Temple", "fac": 2, "ord": 2, "tick": 1}],
         "ventas": [{"d": "2026-12-17"}],
         "insights_html": "<i>insights</i>", "insights_date": "21 Dec 2026"}
    d.update(extra)
    return d


def _armar(plantilla, **extra):
    return armar_html(plantilla, _datos(**extra), AHORA, log=lambda *_: None)


# ── Guardia: plantilla real y módulo siempre de acuerdo ──────────────────────

def test_guardia_los_marcadores_de_la_plantilla_son_los_del_modulo():
    en_plantilla = set(RE_MARCADOR.findall(PLANTILLA.read_text(encoding="utf-8")))
    assert en_plantilla - MARCADORES_DEL_TEMA == set(MARCADORES), (
        "marcadores sin dato: %s · datos sin marcador: %s" % (
            sorted(en_plantilla - MARCADORES_DEL_TEMA - set(MARCADORES)),
            sorted(set(MARCADORES) - en_plantilla)))


def test_armar_la_plantilla_real_no_deja_ningun_marcador_sin_llenar():
    html = _armar(PLANTILLA.read_text(encoding="utf-8"))
    assert set(RE_MARCADOR.findall(html)) <= MARCADORES_DEL_TEMA


def test_un_marcador_desconocido_falla_y_lo_nombra():
    with pytest.raises(ValueError, match="__NO_EXISTE__"):
        _armar("const X = __NO_EXISTE__;")


def test_los_marcadores_del_tema_no_cuentan_como_desconocidos():
    assert _armar('<img src="__TEMPLE_LOGO__">') == '<img src="__TEMPLE_LOGO__">'


# ── Datos que se serializan como JSON ────────────────────────────────────────

def test_json_compacto_sin_espacios():
    assert _armar("const T = __TURNOS_JSON__;", turnos=[{"a": 1}]) == 'const T = [{"a":1}];'


@pytest.mark.parametrize("marcador,vacio", [
    ("__TURNOS_JSON__", "[]"), ("__CANAL_JSON__", "[]"), ("__TOP10_JSON__", "[]"),
    ("__PD_JSON__", "{}"), ("__PRESET_MESES_JSON__", "{}"), ("__LOCAL_MENSUAL_JSON__", "[]"),
    ("__OBJETIVOS_JSON__", "{}"), ("__LOCALES_OBJ_JSON__", "[]"), ("__DIAS_JSON__", "{}"),
    ("__LOC_COUNT_BY_MES_JSON__", "{}"),
    ("__ROYALTY_JSON__", '{"monthly":{},"avgPct":{}}'),
    ("__IPC_JSON__", "null"), ("__ULTIMA_VENTA_JSON__", "null"),
    ("__MTD_JSON__", "null"), ("__WTC_INFO_JSON__", "null"),
    ("__CERRADOS_JSON__", '{"marcas":{},"locales":{}}'),
    ("__FALTANTES_JSON__", "[]"),
])
def test_dato_faltante_usa_su_valor_de_respaldo(marcador, vacio):
    assert _armar("x=%s;" % marcador) == "x=%s;" % vacio


def test_ipc_ultima_venta_mtd_y_wtc_aceptan_su_dato():
    assert _armar("__IPC_JSON__", ipc={"base": "2026-08"}) == '{"base":"2026-08"}'
    assert _armar("__ULTIMA_VENTA_JSON__", ultima_venta=[{"m": "T"}]) == '[{"m":"T"}]'
    assert _armar("__MTD_JSON__", mtd={"dia": 17}) == '{"dia":17}'
    assert _armar("__WTC_INFO_JSON__", wtc_info={"x": 1}) == '{"x":1}'


def test_cerrados_acepta_su_dato():
    cerrados = {"marcas": {"Feriado": "2026-10-29"}, "locales": {"Temple|PINAMAR": "2026-04-04"}}
    assert _armar("__CERRADOS_JSON__", cerrados=cerrados) == (
        '{"marcas":{"Feriado":"2026-10-29"},"locales":{"Temple|PINAMAR":"2026-04-04"}}')


def test_marcador_ausente_en_la_plantilla_no_cambia_nada():
    assert _armar("<p>sin marcador</p>", ipc={"base": "x"}) == "<p>sin marcador</p>"


def test_el_mismo_marcador_repetido_se_reemplaza_todas_las_veces():
    assert _armar("__STATE_TO_MES__|__STATE_TO_MES__") == "2026-12|2026-12"


# ── Datos derivados ──────────────────────────────────────────────────────────

def test_rango_de_meses_sale_del_dato_mensual():
    assert _armar("__STATE_FROM_MES__ __STATE_TO_MES__ __LATEST_MES__") == "2026-10 2026-12 2026-12"


def test_mensual_se_serializa_y_es_obligatorio():
    assert _armar("__MENSUAL_JSON__").startswith('[{"mes":"2026-10"')
    sin = _datos()
    del sin["mensual"]
    with pytest.raises(ValueError, match="mensual"):
        armar_html("__MENSUAL_JSON__", sin, AHORA, log=lambda *_: None)


def test_fecha_del_snapshot_sale_de_ahora():
    assert _armar("__SNAPSHOT_DATE__") == "2026-12-21"


def test_insights_se_inyectan_tal_cual():
    assert _armar("__INSIGHTS_HTML__|__INSIGHTS_DATE__") == "<i>insights</i>|21 Dec 2026"


@pytest.mark.parametrize("ultima,etiqueta,clase", [
    ("2026-12-21", "actualizado hoy", "data-badge-fresh"),
    ("2026-12-20", "actualizado hoy", "data-badge-fresh"),
    ("2026-12-18", "hace 3 días", "data-badge-fresh"),
    ("2026-12-17", "hace 4 días", "data-badge-warn"),
    ("2026-12-14", "hace 7 días", "data-badge-warn"),
    ("2026-12-13", "hace 8 días", "data-badge-stale"),
])
def test_badge_de_frescura_segun_dias_desde_el_ultimo_dato(ultima, etiqueta, clase):
    html = _armar("__LAST_DATA_DATE__|__DAYS_STALE_LABEL__|__BADGE_CLASS__",
                  ventas=[{"d": "2026-01-01"}, {"d": ultima}])
    fecha, et, cl = html.split("|")
    assert (et, cl) == (etiqueta, clase)
    d = datetime.strptime(ultima, "%Y-%m-%d")
    meses = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
    assert fecha == "%d %s %d" % (d.day, meses[d.month - 1], d.year)


def test_badge_sin_ventas_cuenta_como_actualizado_hoy():
    assert _armar("__DAYS_STALE_LABEL__|__BADGE_CLASS__", ventas=[]) == "actualizado hoy|data-badge-fresh"


def test_es_puro_misma_entrada_mismo_html():
    plantilla = PLANTILLA.read_text(encoding="utf-8")
    assert _armar(plantilla) == _armar(plantilla)


def test_no_muta_el_paquete_de_datos():
    d = _datos(turnos=[{"a": 1}])
    copia = copy.deepcopy(d)
    armar_html("__TURNOS_JSON__ __MENSUAL_JSON__", d, AHORA, log=lambda *_: None)
    assert d == copia
