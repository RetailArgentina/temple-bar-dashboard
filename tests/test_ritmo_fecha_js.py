"""Cuentas de ritmo del tablero con la fecha del ÚLTIMO DÍA CON DATOS, no la de la compu.

El 01/01/2027, con ventas hasta el 31/12/2026, "Proyección cierre", "Objetivos por marca" y
"Plan de acción" tomaban 2027 (fecha de la compu) y salían en $ 0. ventasHoy (VENTAS_CORE)
devuelve el último día con datos; hoyDatos() la usa y las tres tarjetas la toman de ahí.
"""
import os
import shutil
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))
from test_finanzas_js import run_dom_js  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="requiere Node")

# Compu de quien mira el 01/01/2027 a las 10:00 (constructor sin argumentos y Date.now)
COMPU_1_ENE = """
const _RealDate=Date;
Date=class extends _RealDate{constructor(...a){ if(a.length) super(...a); else super(2027,0,1,10,0,0); }
  static now(){ return new _RealDate(2027,0,1,10).getTime(); }};
"""
FECHA = "(d=>d?[d.getFullYear(),d.getMonth()+1,d.getDate()]:null)"


def hoy(tmp_path, mtd, mensual, ahora):
    return run_dom_js(["ventasHoy"], "", f"{FECHA}(ventasHoy({mtd},{mensual},{ahora}))", tmp_path)


MENSUAL_DIC = '[{mes:"2026-11",m:"Temple",fac:1,ord:1},{mes:"2026-12",m:"Temple",fac:1,ord:1}]'


def test_hoy_es_el_dia_del_mtd(tmp_path):
    assert hoy(tmp_path, '{mes:"2026-12",dia:21}', MENSUAL_DIC, "new Date(2026,11,22)") == [2026, 12, 21]


def test_mes_completo_sin_mtd_es_el_ultimo_dia_de_ese_mes(tmp_path):
    # 01/01/2027 con datos hasta el 31/12: build_mtd devuelve None porque diciembre está completo
    assert hoy(tmp_path, "null", MENSUAL_DIC, "new Date(2027,0,1,10)") == [2026, 12, 31]


def test_pipeline_atrasado_usa_el_dia_de_los_datos(tmp_path):
    # datos hasta el 28/11 mirados el 03/12: la referencia es el 28/11, no el 03/12
    mensual = '[{mes:"2026-11",m:"Temple",fac:1,ord:1}]'
    assert hoy(tmp_path, '{mes:"2026-11",dia:28}', mensual, "new Date(2026,11,3)") == [2026, 11, 28]


def test_sin_mtd_en_el_mes_en_curso_queda_la_fecha_de_la_compu(tmp_path):
    # MTD que falló con el mes abierto: no se puede saber el día, queda la fecha de la compu
    assert hoy(tmp_path, "null", MENSUAL_DIC, "new Date(2026,11,15)") == [2026, 12, 15]


def test_sin_datos_queda_la_fecha_de_la_compu(tmp_path):
    assert hoy(tmp_path, "null", "[]", "new Date(2026,11,15)") == [2026, 12, 15]


# ── Las tarjetas el 01/01/2027 con datos hasta el 31/12/2026 ────────────────────────────────

DATOS_CIERRE = """
const MN=["","Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"];
const MENSUAL=[{mes:"2026-11",m:"Temple",fac:100,ord:1000},{mes:"2026-12",m:"Temple",fac:110,ord:1100}];
const OBJETIVOS={Temple:{"2026-11":{obj_fac:90,obj_ord:900},"2026-12":{obj_fac:120,obj_ord:1200}}};
const MTD=null;
const LOCAL_MENSUAL=[], LOCALES_OBJ=[], PD={}, LOC_COUNT_BY_MES={}, IPC=null;   // los lee ventasDatos()
const STATE={marca:"todas",periodo:"mes_actual"};
function fmtM(v){return "$"+Math.round(v);} function tPct(v){return v.toFixed(1)+"%";}
function hoyDatos(){ return ventasHoy(MTD, MENSUAL, new Date()); }
"""


def test_proyeccion_cierre_el_1_de_enero_muestra_el_anio_de_los_datos(tmp_path):
    html = run_dom_js(["ventasHoy", "ventasObjetivos", "ventasDatos", "buildObjetivosResumen"], COMPU_1_ENE + DATOS_CIERRE + "buildObjetivosResumen();",
                      "_els.objResumen.innerHTML", tmp_path)
    assert "Proyección cierre 2026" in html
    assert "$210" in html and "$0" not in html.split("Objetivo anual")[1].split("</b>")[0]


def test_contexto_del_mes_el_1_de_enero_es_diciembre_cerrado(tmp_path):
    ctx = run_dom_js(["ventasHoy", "ventasObjetivos"], COMPU_1_ENE + DATOS_CIERRE,
                     '(o=>({mes:o.mes.mes,actual:o.mes.abierto,anio:o.anio.anio,restAnio:o.anio.diasRest,'
                     'trans:o.mes.diasTrans}))(ventasObjetivos({MENSUAL,OBJETIVOS},STATE,hoyDatos()))', tmp_path)
    assert ctx == {"mes": "2026-12", "actual": False, "anio": "2026", "restAnio": 0, "trans": 31}
