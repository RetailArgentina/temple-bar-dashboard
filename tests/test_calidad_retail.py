"""tests/test_calidad_retail.py — qué hace actualizar_retail.py cuando falta un dato.

calidad_retail.evaluar(datos, errores) decide si el tablero de Ventas se publica y si
la corrida sale roja. Tres niveles por dato: obligatorio (no se publica), importante (se
publica, corrida roja, badge del tablero) y accesorio (se publica, corrida verde, aviso).
"""
import pytest

import calidad_retail as cr

def completos(**cambios):
    """Paquete de datos sin faltantes: todo llegó, mes en curso al día 20 con su MTD."""
    datos = {
        "ventas": [{"d": "2026-12-20", "marca": "Temple", "c": "Salón"}],
        "mensual": [{"mes": "2026-12", "m": "Temple", "fac": 10.0, "ord": 100},
                    {"mes": "2026-12", "m": "Patagonia", "fac": 20.0, "ord": 200},
                    {"mes": "2026-10", "m": "Feriado", "fac": 1.0, "ord": 10}],
        "objetivos": {"Temple": {"2026-12": {"obj_fac": 15, "obj_ord": 150}},
                      "Patagonia": {"2026-12": {"obj_fac": 30, "obj_ord": 300}}},
        "locales_obj": [{"b": "T", "l": "SOHO", "d": {"2026-12": [10, 15, 100, 150]}}],
        "local_mensual": [{"mes": "2026-12", "m": "Temple", "l": "SOHO", "fac": 10.0, "ord": 100}],
        "mtd": {"mes": "2026-12", "dia": 20, "prev": "2026-11", "yoy": "2025-12", "rows": [{}]},
        "loc_count": {"2026-12": {"P": 36, "T": 26}},
        "turnos": [{}], "canal": [{}], "top10": [{}],
        "royalty": {"monthly": {"Temple": {}}, "avgPct": {}},
        "ipc": {"base": "2026-11", "general": {}},
        "ultima_venta": [{"m": "Temple", "l": "SOHO", "u": "2026-12-20"}],
        "wtc": {"filas": [], "cotizaciones": []},
        "objetivos_salteadas": [],
    }
    datos.update(cambios)
    return datos


def niveles(v):
    return {f["dato"]: f["nivel"] for f in v["faltantes"]}


def test_todo_completo_publica_en_verde():
    v = cr.evaluar(completos(), {})
    assert v == {"publicar": True, "rojo": False, "faltantes": []}


def test_cada_dato_tiene_nivel():
    claves = set(completos()) - {"objetivos_salteadas"} | {"historico"}
    assert claves <= set(cr.NIVELES)
    assert set(cr.NIVELES.values()) == {"obligatorio", "importante", "accesorio"}
    assert cr.NIVELES["mensual"] == cr.NIVELES["ventas"] == "obligatorio"
    for k in ("objetivos", "locales_obj", "local_mensual", "mtd", "loc_count"):
        assert cr.NIVELES[k] == "importante", k
    for k in ("turnos", "canal", "top10", "royalty", "ipc", "ultima_venta", "wtc", "historico"):
        assert cr.NIVELES[k] == "accesorio", k


@pytest.mark.parametrize("dato", ["mensual", "ventas"])
def test_falta_un_obligatorio_no_publica(dato):
    v = cr.evaluar(completos(**{dato: []}), {})
    assert v["publicar"] is False and v["rojo"] is True
    assert niveles(v) == {dato: "obligatorio"}


def test_falla_un_importante_publica_en_rojo_con_el_motivo():
    v = cr.evaluar(completos(objetivos=None), {"objetivos": "HttpError 403 permiso denegado"})
    assert v["publicar"] is True and v["rojo"] is True
    [f] = v["faltantes"]
    assert f["dato"] == "objetivos" and f["nivel"] == "importante" and f["etiqueta"] == "Objetivos"
    assert "403" in f["motivo"]


def test_importante_vacio_sin_error_tambien_cuenta():
    v = cr.evaluar(completos(locales_obj=[], loc_count={}), {})
    assert v["rojo"] is True and niveles(v) == {"locales_obj": "importante", "loc_count": "importante"}
    assert all("vacío" in f["motivo"] for f in v["faltantes"])


def test_accesorio_publica_en_verde_pero_queda_anotado():
    v = cr.evaluar(completos(turnos=None, royalty=None), {"turnos": "503 unavailable"})
    assert v["publicar"] is True and v["rojo"] is False
    assert niveles(v) == {"turnos": "accesorio", "royalty": "accesorio"}


def test_historico_de_insights_solo_por_error():
    v = cr.evaluar(completos(), {"historico": "timeout"})
    assert v["rojo"] is False and niveles(v) == {"historico": "accesorio"}


def test_mtd_vacio_con_mes_cerrado_es_normal():
    # último dato el 31/12: el mes está completo y build_mtd devuelve None a propósito
    v = cr.evaluar(completos(mtd=None, ventas=[{"d": "2026-12-31"}]), {})
    assert v["faltantes"] == []


def test_mtd_vacio_con_mes_incompleto_es_importante():
    v = cr.evaluar(completos(mtd=None), {})
    assert v["rojo"] is True and niveles(v) == {"mtd": "importante"}
    assert "mismos días" in v["faltantes"][0]["motivo"]


def test_marca_con_venta_y_sin_objetivo_del_mes_en_curso():
    obj = {"Patagonia": {"2026-12": {"obj_fac": 30, "obj_ord": 300}}, "Temple": {"2026-11": {"obj_fac": 9}}}
    v = cr.evaluar(completos(objetivos=obj), {})
    assert v["rojo"] is True
    [f] = v["faltantes"]
    assert f["dato"] == "objetivos" and f["nivel"] == "importante"
    assert "Temple" in f["motivo"] and "2026-12" in f["motivo"]
    assert "Feriado" not in f["motivo"]          # sin venta en el mes (cerrada): no se le pide objetivo


def test_objetivo_en_cero_cuenta_como_sin_objetivo():
    obj = {"Temple": {"2026-12": {"obj_fac": 0, "obj_ord": 0}}, "Patagonia": {"2026-12": {"obj_fac": 30}}}
    v = cr.evaluar(completos(objetivos=obj), {})
    assert "Temple" in v["faltantes"][0]["motivo"]


def test_filas_de_la_planilla_de_objetivos_que_no_se_leyeron():
    salteadas = [{"fila": 37, "marca": "Temple", "mes": "2026-11", "valor": "#VALUE!"},
                 {"fila": 40, "marca": "Temple", "mes": "2026-12", "valor": "#REF!"}]
    v = cr.evaluar(completos(objetivos_salteadas=salteadas), {})
    assert v["rojo"] is True and v["publicar"] is True
    [f] = v["faltantes"]
    assert f["dato"] == "objetivos" and "2 filas" in f["motivo"] and "fila 37" in f["motivo"]


def test_fila_salteada_nombra_el_local_si_lo_hay():
    salteadas = [{"fila": 180, "marca": "Temple", "local": "Soho", "mes": "2026-11", "valor": "#VALUE!"}]
    [f] = cr.evaluar(completos(objetivos_salteadas=salteadas), {})["faltantes"]
    assert "1 fila de la planilla no se pudo leer" in f["motivo"]
    assert "fila 180 (Temple Soho 2026-11: #VALUE!)" in f["motivo"]


def test_faltantes_ordenados_por_gravedad():
    v = cr.evaluar(completos(turnos=[], objetivos={}, ventas=[]), {})
    assert [f["nivel"] for f in v["faltantes"]] == ["obligatorio", "importante", "accesorio"]


def test_resumen_para_el_log():
    v = cr.evaluar(completos(objetivos=None, top10=[]), {"objetivos": "403"})
    lineas = cr.resumen(v)
    assert lineas[0].startswith("✗") and "se publica" in lineas[0] and "corrida en rojo" in lineas[0]
    assert any("Objetivos" in l and "importante" in l for l in lineas)
    assert any("Top 10" in l and "accesorio" in l for l in lineas)
    assert cr.resumen(cr.evaluar(completos(), {})) == ["✓ Datos completos: se publica"]
    no_pub = cr.resumen(cr.evaluar(completos(mensual=[]), {}))
    assert "NO se publica" in no_pub[0]


def test_para_el_tablero_solo_etiqueta_nivel_y_motivo_generico():
    # El HTML es público: el texto del error (que puede traer datos internos) no va al tablero
    v = cr.evaluar(completos(objetivos=None, top10=[]), {"objetivos": "HttpError 403 token xyz"})
    assert cr.para_tablero(v) == [{"etiqueta": "Objetivos", "nivel": "importante", "motivo": "falló la consulta"},
                                  {"etiqueta": "Top 10", "nivel": "accesorio", "motivo": "vino vacío"}]
