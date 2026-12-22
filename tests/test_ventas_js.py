"""tests/test_ventas_js.py — cuentas de la pestaña Ventas (banner de KPIs y tabla de locales).

Extrae el bloque VENTAS_CORE de templates/dashboard.html y lo corre con Node, igual que
test_finanzas_js.py con FINANZAS_CORE. Se saltea si Node no está instalado.

Escenario: hoy = 20/12/2026, con datos hasta el día 20 (MTD). Montos en $M.
"""
import json
import os
import re
import shutil

import pytest
from tests.helpers_js import ejecutar_node

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="requiere Node")

TEMPLATE = os.path.join(os.path.dirname(__file__), "..", "templates", "dashboard.html")

DATOS = """{
  MENSUAL:[
    {mes:"2025-11",m:"Patagonia",fac:80,ord:800},{mes:"2025-11",m:"Temple",fac:40,ord:400},
    {mes:"2025-12",m:"Patagonia",fac:100,ord:1000},{mes:"2025-12",m:"Temple",fac:50,ord:500},
    {mes:"2026-10",m:"Patagonia",fac:90,ord:900},{mes:"2026-10",m:"Temple",fac:45,ord:450},
    {mes:"2026-11",m:"Patagonia",fac:110,ord:1100},{mes:"2026-11",m:"Temple",fac:55,ord:550},
    {mes:"2026-12",m:"Patagonia",fac:70,ord:700},{mes:"2026-12",m:"Temple",fac:35,ord:350}],
  MTD:{mes:"2026-12",dia:20,prev:"2026-11",yoy:"2025-12",rows:[
    {mes:"2026-11",m:"Patagonia",l:"A",fac:60,ord:600},{mes:"2026-11",m:"Temple",l:"B",fac:30,ord:300},
    {mes:"2025-12",m:"Patagonia",l:"A",fac:55,ord:550},{mes:"2025-12",m:"Temple",l:"B",fac:28,ord:280}]},
  PD:{
    mes_actual:{meses:["2026-12"],prevMeses:["2026-11"],yoyMeses:["2025-12"],label:"Dic 26",prevLabel:"Nov 26",yoyLabel:"Dic 25"},
    mes_anterior:{meses:["2026-11"],prevMeses:["2026-10"],yoyMeses:["2025-11"],label:"Nov 26",prevLabel:"Oct 26",yoyLabel:"Nov 25"},
    todo:{meses:null,prevMeses:null,yoyMeses:null,label:"Todo",prevLabel:"",yoyLabel:""}},
  OBJETIVOS:{
    Patagonia:{"2026-01":{obj_fac:50,obj_ord:500},"2026-11":{obj_fac:100,obj_ord:1000},
               "2026-12":{obj_fac:120,obj_ord:1200},"2025-12":{obj_fac:999,obj_ord:1}},
    Temple:{"2026-12":{obj_fac:60,obj_ord:600}},
    Feriado:{}},
  LOCAL_MENSUAL:[
    {mes:"2025-12",m:"Patagonia",l:"A",fac:100,ord:1000},{mes:"2025-12",m:"Temple",l:"B",fac:50,ord:500},
    {mes:"2026-11",m:"Patagonia",l:"A",fac:110,ord:1100},{mes:"2026-11",m:"Temple",l:"B",fac:55,ord:550},
    {mes:"2026-12",m:"Patagonia",l:"A",fac:70,ord:700},{mes:"2026-12",m:"Temple",l:"B",fac:30,ord:300},
    {mes:"2026-12",m:"Temple",l:"C",fac:5,ord:50}],
  LOC_COUNT_BY_MES:{"2026-12":{P:1,T:2},"2025-12":{P:1,T:1}},
  IPC:{base:"2026-12",general:{"2025-12":50,"2026-11":95,"2026-12":100}},
  LOCALES_OBJ:[
    {b:"P",l:"A",d:{"2026-11":[110,100,1100,1000],"2026-12":[70,120,700,1000],"2027-01":[0,130,0,1000]}},
    {b:"T",l:"B",d:{"2026-11":[55,50,550,500],"2026-12":[30,60,300,600]}},
    {b:"T",l:"C",d:{"2026-12":[5,0,50,0]}}]
}"""

HOY = "new Date(2026,11,20)"


def run_js(expr, tmp_path):
    """Evalúa `expr` (JS) después del bloque VENTAS_CORE, con `D` = datos de prueba."""
    with open(TEMPLATE, encoding="utf-8") as f:
        html = f.read()
    m = re.search(r"/\* VENTAS_CORE:START.*?\*/(.*?)/\* VENTAS_CORE:END \*/", html, re.S)
    assert m, "no se encontró el bloque VENTAS_CORE en la plantilla"
    script = tmp_path / "ventas.js"
    script.write_text(m.group(1) + f"\nconst D={DATOS};\nconsole.log(JSON.stringify({expr}));", encoding="utf-8")
    return json.loads(ejecutar_node(script).stdout)


def banner(filtro, tmp_path, hoy=HOY):
    f = json.dumps({"marca": "todas", "periodo": "mes_actual", "real": False, **filtro})
    return run_js(f"ventasBanner(D,{f},{hoy})", tmp_path)


def locales(filtro, tmp_path, hoy=HOY):
    f = json.dumps({"marca": "todas", "periodo": "mes_actual", "locMetric": "fac", "locSort": "real", **filtro})
    return run_js(f"ventasLocales(D,{f},{hoy})", tmp_path)


# ── Ritmo ─────────────────────────────────────────────────────────────────────

def test_ritmo_mes_en_curso_y_periodo_cerrado(tmp_path):
    r = run_js(f'[ventasRitmo(["2026-12"],{HOY}),ventasRitmo(["2026-11","2026-12"],{HOY}),'
               f'ventasRitmo(["2026-11"],{HOY}),ventasRitmo(null,{HOY}),ventasRitmo(["2027-01"],{HOY})]', tmp_path)
    assert r[0]["dias"] == 20 and r[0]["total"] == 31 and r[0]["abierto"] is True
    assert r[0]["esperado"] == pytest.approx(20 / 31 * 100)
    assert r[1]["dias"] == 50 and r[1]["total"] == 61 and r[1]["esperado"] == pytest.approx(50 / 61 * 100)
    assert r[2] == {"dias": 30, "total": 30, "avance": 1, "abierto": False, "esperado": 100}
    assert r[3] == {"dias": 0, "total": 0, "avance": None, "abierto": False, "esperado": 100}
    assert r[4]["avance"] is None and r[4]["esperado"] == 100   # mes futuro: no cuenta días


# ── Banner ────────────────────────────────────────────────────────────────────

def test_banner_mes_en_curso_compara_mismos_dias(tmp_path):
    b = banner({}, tmp_path)
    assert b["meses"] == ["2026-12"]
    assert b["mtd"] == {"on": True, "prev": True, "yoy": True, "dia": 20, "mesPrev": "2026-11"}
    assert b["actual"]["fac"] == pytest.approx(105) and b["actual"]["ord"] == 1050
    assert b["actual"]["tick"] == pytest.approx(100000)
    assert b["anterior"]["fac"] == pytest.approx(90) and b["anterior"]["ord"] == 900   # 1–20 nov, no nov entero
    assert b["anioAnt"]["fac"] == pytest.approx(83) and b["anioAnt"]["ord"] == 830     # 1–20 dic-25
    assert b["ritmo"]["dias"] == 20 and b["ritmo"]["abierto"] is True
    assert b["fallback"] is None


def test_banner_objetivos_del_periodo_y_del_anio(tmp_path):
    b = banner({}, tmp_path)
    assert b["objetivo"] == {"fac": 180, "ord": 1800, "tick": pytest.approx(100000)}
    assert b["objetivoAnual"]["anio"] == "2026"
    assert b["objetivoAnual"]["fac"] == 330 and b["objetivoAnual"]["ord"] == 3300   # 2025-12 no entra
    t = banner({"marca": "Temple"}, tmp_path)
    assert t["objetivo"]["fac"] == 60 and t["objetivoAnual"]["fac"] == 60


def test_banner_real_deflacta_valores_pero_no_el_cumplimiento(tmp_path):
    b = banner({"real": True}, tmp_path)
    assert b["actual"]["fac"] == pytest.approx(105) and b["actual"]["facNom"] == pytest.approx(105)
    assert b["anterior"]["fac"] == pytest.approx(90 * 100 / 95)
    assert b["anioAnt"]["fac"] == pytest.approx(166)                 # 83 × 100/50
    assert b["sameStore"]["yoyFac"] == pytest.approx(166)
    sin_ipc = run_js('ventasBanner(Object.assign({},D,{IPC:null}),{marca:"todas",periodo:"mes_actual",real:true},'
                     + HOY + ').anioAnt.fac', tmp_path)
    assert sin_ipc == pytest.approx(83)


def test_banner_same_store_solo_locales_en_ambos_periodos_con_mismos_dias(tmp_path):
    ss = banner({}, tmp_path)["sameStore"]
    assert ss["n"] == 2                                             # C no estaba el año anterior
    assert ss["curFac"] == pytest.approx(100) and ss["yoyFac"] == pytest.approx(83)
    assert ss["curTick"] == pytest.approx(100000) and ss["yoyTick"] == pytest.approx(100000)
    assert banner({"marca": "Temple"}, tmp_path)["sameStore"]["n"] == 1


def test_banner_periodo_personalizado(tmp_path):
    b = banner({"periodo": "custom", "fromMes": "2026-11", "toMes": "2026-12"}, tmp_path)
    assert b["meses"] == ["2026-11", "2026-12"]
    assert b["prevMeses"] == ["2025-12", "2026-10"]                 # los 2 meses con datos anteriores
    assert b["yoyMeses"] == ["2025-11", "2025-12"]
    assert b["etiquetas"] == {"periodo": "2026-11 → 2026-12", "prev": "2025-12 → 2026-10",
                              "yoy": "2025-11 → 2025-12"}
    assert b["mtd"]["on"] is True and b["mtd"]["prev"] is False and b["mtd"]["yoy"] is True
    assert b["anioAnt"]["fac"] == pytest.approx(120 + 83)           # nov-25 entero + 1–20 dic-25
    assert b["ritmo"]["dias"] == 50 and b["ritmo"]["total"] == 61


def test_banner_personalizado_sin_anio_anterior(tmp_path):
    b = banner({"periodo": "custom", "fromMes": "2026-10", "toMes": "2026-10"}, tmp_path)
    assert b["yoyMeses"] is None and b["etiquetas"]["yoy"] == ""


def test_banner_sin_periodo_para_comparar_no_compara_contra_todo_el_historico(tmp_path):
    # "Todo" no tiene período anterior ni año anterior: antes sumaba todo MENSUAL y daba +0,0%
    todo = banner({"periodo": "todo"}, tmp_path)
    assert todo["actual"]["fac"] == pytest.approx(675)              # todo el histórico, eso sí
    assert todo["anterior"] is None and todo["anioAnt"] is None
    # Personalizado desde el primer mes con datos: sin anterior ni año anterior (antes daba −99%)
    desde_inicio = banner({"periodo": "custom", "fromMes": "2025-11", "toMes": "2025-11"}, tmp_path)
    assert desde_inicio["prevMeses"] is None and desde_inicio["anterior"] is None
    assert desde_inicio["yoyMeses"] is None and desde_inicio["anioAnt"] is None


def test_banner_mes_actual_sin_ventas_del_mes_avisa_fallback(tmp_path):
    b = banner({}, tmp_path, hoy="new Date(2027,0,3)")
    assert b["fallback"] == {"mesDatos": "2026-12", "mesHoy": "2027-01"}
    assert b["ritmo"]["abierto"] is False and b["ritmo"]["esperado"] == 100


def test_banner_locales_por_marca(tmp_path):
    loc = banner({}, tmp_path)["locales"]
    assert loc["mes"] == "2026-12" and loc["mesYoy"] == "2025-12"
    por = {x["m"]: x for x in loc["marcas"]}
    assert list(por) == ["Patagonia", "Temple", "Feriado"]
    assert por["Temple"] == {"m": "Temple", "n": 2, "n25": 1, "fac": pytest.approx(35), "facYoy": pytest.approx(28)}
    assert por["Feriado"]["n"] == 0 and por["Feriado"]["fac"] == 0
    assert loc["total"] == {"n": 3, "n25": 2, "fac": pytest.approx(105), "facYoy": pytest.approx(83)}
    assert [x["m"] for x in banner({"marca": "Temple"}, tmp_path)["locales"]["marcas"]] == ["Temple"]


def test_banner_locales_sin_conteo_usa_el_respaldo(tmp_path):
    loc = banner({"periodo": "mes_anterior"}, tmp_path)["locales"]
    assert [(x["n"], x["n25"]) for x in loc["marcas"]] == [(36, 0), (26, 0), (2, 0)]


def test_banner_desglose_por_marca_nominal_contra_objetivo(tmp_path):
    d = banner({"real": True}, tmp_path)["desglose"]
    assert d["fac"] == [{"m": "Patagonia", "real": 70, "pct": pytest.approx(70 / 120 * 100)},
                        {"m": "Temple", "real": 35, "pct": pytest.approx(35 / 60 * 100)}]
    assert d["ord"][0] == {"m": "Patagonia", "real": 700, "pct": pytest.approx(700 / 1200 * 100)}
    assert banner({"marca": "Temple"}, tmp_path)["desglose"] == {"fac": [], "ord": []}


# ── Tabla de locales ──────────────────────────────────────────────────────────

def test_locales_mes_en_curso_proyecta_el_cierre(tmp_path):
    t = locales({}, tmp_path)
    assert t["meses"] == ["2026-12"] and t["parcial"] is True     # ene-27 tiene objetivo pero no venta
    assert t["ritmo"]["dias"] == 20 and t["ritmo"]["esperadoMes"] == 65
    assert t["ritmo"]["avanceMes"] == pytest.approx(20 / 31)
    assert t["ritmo"]["esperadoPeriodo"] == pytest.approx(20 / 31 * 100)
    a = t["filas"][0]
    assert a["l"] == "A" and a["pctFac"] == pytest.approx(70 / 120)
    assert a["proy"] == pytest.approx(70 * 31 / 20) and a["proyOrd"] == pytest.approx(700 * 31 / 20)
    assert a["proyPct"] == pytest.approx(70 * 31 / 20 / 120)
    assert a["cur"]["fac"] == pytest.approx(70 * 31 / 20)          # cierre estimado contra mes completo
    assert a["prv"]["fac"] == 110 and a["yoy"]["fac"] == 100


def test_locales_mes_cerrado(tmp_path):
    t = locales({"periodo": "mes_anterior"}, tmp_path)
    assert t["meses"] == ["2026-11"] and t["parcial"] is False
    assert t["ritmo"] == {"dias": None, "avanceMes": None, "esperadoMes": None, "esperadoPeriodo": 100}
    a = t["filas"][0]
    assert a["proy"] is None and a["prv"]["fac"] == 100 and a["yoy"] is None
    assert t["resumen"] == {"enRitmo": 2, "atencion": 0, "bajo": 0, "sinObj": 0}


def test_locales_sin_objetivo_se_muestra_y_va_al_final_por_cumplimiento(tmp_path):
    t = locales({"locSort": "pct"}, tmp_path)
    assert [f["l"] for f in t["filas"]] == ["A", "B", "C"]
    assert t["filas"][2]["sinObj"] is True and t["filas"][2]["pctFac"] is None
    assert t["resumen"] == {"enRitmo": 0, "atencion": 1, "bajo": 1, "sinObj": 1}


def test_locales_orden_por_metrica(tmp_path):
    assert [f["l"] for f in locales({"locMetric": "ord"}, tmp_path)["filas"]] == ["A", "B", "C"]
    tick = locales({"locMetric": "tick", "locSort": "pct"}, tmp_path)["filas"]
    assert [f["l"] for f in tick] == ["B", "A", "C"]   # B 100k vs 100k obj; A 100k vs 120k; C sin obj


def test_locales_filtro_de_marca_y_feriado_sin_objetivos(tmp_path):
    assert [f["l"] for f in locales({"marca": "Temple"}, tmp_path)["filas"]] == ["B", "C"]
    fer = locales({"marca": "Feriado"}, tmp_path)
    assert fer["marcaSinObjetivos"] is True and fer["filas"] == []


def test_locales_resumen_compara_contra_el_avance_del_periodo(tmp_path):
    # nov cerrado + dic al día 20: se espera el 82% del período (50 de 61 días), no el 65% del mes.
    # A 180/220 = 81,8% y B 85/110 = 77,3% están "en atención", como pinta la barra.
    t = locales({"periodo": "todo"}, tmp_path)
    assert t["meses"] == ["2026-11", "2026-12"]
    assert t["resumen"] == {"enRitmo": 0, "atencion": 2, "bajo": 0, "sinObj": 1}


def test_locales_personalizado(tmp_path):
    t = locales({"periodo": "custom", "fromMes": "2026-11", "toMes": "2026-12"}, tmp_path)
    assert t["meses"] == ["2026-11", "2026-12"] and t["parcial"] is True
    assert t["ritmo"]["esperadoPeriodo"] == pytest.approx(50 / 61 * 100)
    a = t["filas"][0]
    assert a["sumR"] == 180 and a["proy"] == pytest.approx(110 + 70 * 31 / 20)


# ── Meses de la tabla de locales por período (los mismos que el banner) ─────────────────────
# D2: objetivos también en enero (como la planilla real, que arranca en ene-26) y los
# períodos del banner (PD) para Últ. 3/6 meses e YTD.
D2 = ("Object.assign({},D,{LOCALES_OBJ:[{b:'P',l:'A',d:Object.assign({'2026-01':[50,50,500,500]},"
      "D.LOCALES_OBJ[0].d)}].concat(D.LOCALES_OBJ.slice(1)),"
      "PD:Object.assign({},D.PD,{ultimos_3m:{meses:['2026-10','2026-11','2026-12']},"
      "ultimos_6m:{meses:['2026-07','2026-08','2026-09','2026-10','2026-11','2026-12']},"
      "ytd:{meses:['2026-01','2026-10','2026-11','2026-12']}})})")


def meses_obj(filtro, tmp_path, datos=D2):
    f = json.dumps({"marca": "todas", **filtro})
    return run_js(f"(()=>{{const X={datos};return ventasMesesObjetivo(X,{f},"
                  f"[...new Set(X.LOCALES_OBJ.flatMap(r=>Object.keys(r.d)))].sort());}})()", tmp_path)


def test_meses_objetivo_ultimos_3_y_6_son_los_del_banner(tmp_path):
    t3 = meses_obj({"periodo": "ultimos_3m"}, tmp_path)
    assert t3["meses"] == ["2026-11", "2026-12"]          # oct sin objetivo cargado
    assert t3["recortado"] is True and t3["sinObjetivos"] is False and t3["desde"] == "2026-01"
    assert meses_obj({"periodo": "ultimos_6m"}, tmp_path)["meses"] == ["2026-11", "2026-12"]
    ytd = meses_obj({"periodo": "ytd"}, tmp_path)
    assert ytd["meses"] == ["2026-01", "2026-11", "2026-12"]


def test_meses_objetivo_mes_actual_anterior_y_todo_como_antes(tmp_path):
    assert meses_obj({"periodo": "mes_actual"}, tmp_path)["meses"] == ["2026-12"]
    assert meses_obj({"periodo": "mes_anterior"}, tmp_path)["meses"] == ["2026-11"]
    todo = meses_obj({"periodo": "todo"}, tmp_path)
    assert todo["meses"] == ["2026-01", "2026-11", "2026-12"]   # sin el 2027-01 futuro
    assert todo["recortado"] is False and todo["desde"] == "2026-01"


def test_meses_objetivo_rango_sin_objetivos_queda_vacio(tmp_path):
    r = meses_obj({"periodo": "custom", "fromMes": "2025-11", "toMes": "2025-12"}, tmp_path)
    assert r["meses"] == [] and r["sinObjetivos"] is True and r["desde"] == "2026-01"


def test_meses_objetivo_rango_que_toca_2026_en_parte(tmp_path):
    r = meses_obj({"periodo": "custom", "fromMes": "2025-12", "toMes": "2026-11"}, tmp_path)
    assert r["meses"] == ["2026-11"] and r["recortado"] is True


def test_locales_ultimos_3m_no_suma_todo_el_anio(tmp_path):
    f = json.dumps({"marca": "todas", "periodo": "ultimos_3m", "locMetric": "fac", "locSort": "real"})
    t = run_js(f"ventasLocales({D2},{f},{HOY})", tmp_path)
    assert t["meses"] == ["2026-11", "2026-12"]
    a = [x for x in t["filas"] if x["l"] == "A"][0]
    assert a["sumR"] == 180                                 # sin los 50 de enero
    assert t["recortado"] is True and t["desdeObj"] == "2026-01"


def test_locales_rango_sin_objetivos_no_cae_al_anio(tmp_path):
    t = locales({"periodo": "custom", "fromMes": "2025-11", "toMes": "2025-12"}, tmp_path)
    assert t["meses"] == [] and t["filas"] == [] and t["resumen"] is None
    assert t["sinObjetivosPeriodo"] is True and t["desdeObj"] == "2026-11"


# ── Objetivos: Plan de acción, Objetivos por marca y Proyección cierre ───────────
# ventasObjetivos(datos, filtro, hoy): siempre el mes y el año de la fecha de los datos (no
# miran el período ni nominal/real). Objetivos de prueba: Patagonia ene/nov/dic-26 (y dic-25),
# Temple solo dic-26, Feriado sin objetivos.

def objetivos(filtro, tmp_path, hoy=HOY, datos="D"):
    f = json.dumps({"marca": "todas", **filtro})
    return run_js(f"ventasObjetivos({datos},{f},{hoy})", tmp_path)


def test_objetivos_mes_de_referencia_en_curso(tmp_path):
    o = objetivos({}, tmp_path)
    assert o["marcas"] == ["Patagonia", "Temple"]            # Feriado no tiene objetivos
    m = o["mes"]
    assert {k: m[k] for k in ["mes", "y", "mo", "diasMes", "diasTrans", "diasRest", "abierto"]} == \
        {"mes": "2026-12", "y": 2026, "mo": 12, "diasMes": 31, "diasTrans": 20, "diasRest": 11, "abierto": True}
    assert m["esperado"] == pytest.approx(20 / 31 * 100)
    assert o["anio"]["anio"] == "2026" and o["anio"]["diasRest"] == 11
    assert o["anio"]["esperado"] == pytest.approx(353 / 365 * 100)   # 01/01 → 20/12 a las 0 h


def test_objetivos_por_marca_mes_y_anio(tmp_path):
    o = objetivos({}, tmp_path)
    p, t = o["porMarca"]
    assert p["marca"] == "Patagonia" and p["conMes"] is True
    pm = p["mes"]
    assert (pm["obj"], pm["real"], pm["ord"], pm["falta"]) == (120, 70, 700, 50)
    assert pm["pct"] == pytest.approx(70 / 120)
    assert pm["ritmoAct"] == pytest.approx(3.5) and pm["ritmoNec"] == pytest.approx(50 / 11)
    assert pm["brecha"] == pytest.approx(50 / 11 - 3.5) and pm["pctBrecha"] == pytest.approx((50 / 11 - 3.5) / 3.5)
    assert pm["ordDia"] == 35 and pm["ticket"] == 100000
    assert pm["ordExtraDia"] == pytest.approx(50e6 / 11 / 100000)
    assert pm["deltaTicket"] == pytest.approx(50e6 / 11 / 35)
    pa = p["anio"]
    assert (pa["obj"], pa["real"], pa["falta"]) == (270, 180, 90)   # ene (sin venta) + nov + dic
    assert pa["pct"] == pytest.approx(180 / 270) and pa["ritmoNec"] == pytest.approx(90 / 11)
    assert t["marca"] == "Temple" and (t["mes"]["obj"], t["mes"]["real"]) == (60, 35)
    # Así está hoy: el real del año suma los meses con objetivo de CUALQUIER marca del filtro
    # (noviembre entra por Patagonia). Con el filtro en Temple solo cuenta diciembre.
    assert (t["anio"]["obj"], t["anio"]["real"]) == (60, 90)
    solo = objetivos({"marca": "Temple"}, tmp_path)
    assert solo["marcas"] == ["Temple"] and solo["porMarca"][0]["anio"]["real"] == 35


def test_objetivos_proyeccion_cierre(tmp_path):
    pr = objetivos({}, tmp_path)["proyeccion"]
    assert (pr["obj"], pr["real"], pr["mesesConDatos"]) == (330, 270, 2)
    assert pr["restoMes"]["mo"] == 12 and pr["restoMes"]["dias"] == 11
    assert pr["restoMes"]["obj"] == pytest.approx(120 * 11 / 31 + 60 * 11 / 31)
    assert pr["pendientes"] == {"meses": 1, "obj": 50}          # enero sin datos cuenta al 100%
    valor = 270 + 180 * 11 / 31 + 50
    assert pr["valor"] == pytest.approx(valor)
    assert pr["dif"] == pytest.approx(valor - 330) and pr["pct"] == pytest.approx((valor - 330) / 330 * 100)


def test_objetivos_mes_cerrado_el_ultimo_dia(tmp_path):
    o = objetivos({}, tmp_path, hoy="new Date(2026,11,31)")
    m = o["mes"]
    assert (m["abierto"], m["diasTrans"], m["diasRest"], m["esperado"]) == (False, 31, 0, 100)
    assert o["anio"]["diasRest"] == 0
    p = o["porMarca"][0]["mes"]
    assert p["ritmoNec"] == 0 and p["ordExtraDia"] == 0 and p["deltaTicket"] == 0
    assert p["ritmoAct"] == pytest.approx(70 / 31)
    assert o["proyeccion"]["restoMes"] == {"mo": 12, "dias": 0, "obj": 0}


def test_objetivos_marca_sin_objetivos(tmp_path):
    f = objetivos({"marca": "Feriado"}, tmp_path)      # cargada pero vacía
    assert f["marcas"] == ["Feriado"] and f["mes"] is None and f["porMarca"] == [] and f["proyeccion"] is None
    assert objetivos({"marca": "Otra"}, tmp_path) is None   # sin objetivos cargados


def test_objetivos_marca_sin_objetivo_ni_venta_en_el_mes(tmp_path):
    # Feriado con objetivo solo en noviembre (cerró): queda en el año pero fuera del mes
    d = 'Object.assign({},D,{OBJETIVOS:Object.assign({},D.OBJETIVOS,{Feriado:{"2026-11":{obj_fac:10,obj_ord:1}}})})'
    o = objetivos({}, tmp_path, datos=d)
    fe = [x for x in o["porMarca"] if x["marca"] == "Feriado"][0]
    assert fe["conMes"] is False and fe["mes"]["obj"] == 0 and fe["anio"]["obj"] == 10


def test_objetivos_sin_meses_con_venta(tmp_path):
    # Objetivos cargados solo para meses sin ventas: sin mes de referencia, pero sí proyección
    d = 'Object.assign({},D,{OBJETIVOS:{Patagonia:{"2026-01":{obj_fac:50,obj_ord:500}}}})'
    o = objetivos({}, tmp_path, datos=d)
    assert o["mes"] is None and o["porMarca"] == []
    assert o["proyeccion"]["obj"] == 50 and o["proyeccion"]["pendientes"] == {"meses": 1, "obj": 50}
