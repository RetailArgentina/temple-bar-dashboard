"""Receta única de Sell In/Out (sellinout.py), probada con fuentes falsas: sin BigQuery."""
import sellinout as sio
from sellinout import Ficha


class FuentesFalsas:
    """Adapter en memoria: devuelve filas fijas y anota lo que se le pidió."""

    def __init__(self, maestro=(), contabilium=None, venta=()):
        self._maestro = list(maestro)        # (periodo, local, litros)
        self._cbl = dict(contabilium or {})  # {(local, periodo): litros}
        self._venta = list(venta)            # (periodo, local, litros)
        self.pedidos = []

    @staticmethod
    def _agrupar(filas, por_local):
        if por_local:
            return list(filas)
        tot = {}
        for p, _l, litros in filas:
            tot[p] = tot.get(p, 0.0) + litros
        return [(p, None, litros) for p, litros in tot.items()]

    def compra_maestro(self, ficha, grano, n, por_local):
        self.pedidos.append(("maestro", ficha.nombre, grano, n, por_local))
        return self._agrupar(self._maestro, por_local)

    def compra_contabilium(self, ficha, grano):
        self.pedidos.append(("contabilium", ficha.nombre, grano))
        return dict(self._cbl)

    def venta(self, ficha, grano, n, por_local):
        self.pedidos.append(("venta", ficha.nombre, grano, n, por_local))
        return self._agrupar(self._venta, por_local)


def _ficha(**cambios):
    base = dict(
        nombre="prueba", cluster_maestro="cadena grupo temple", cluster_contabilium="Cadena Grupo Temple",
        producto=r"FERIADO", alias_maestro={"Temple Monroe": "Barrio Chino + Monroe", "Trenque": None},
        alias_contabilium=None, venta_tabla="p.d.t", venta_litros="SUM(x)", venta_filtro="",
        alias_venta={"MONROE": "Barrio Chino + Monroe", "TAP ROOM": None},
        estilo_local_semanal="feriado",
    )
    base.update(cambios)
    return Ficha(**base)


SEMANAS = ["2026-11-02", "2026-11-09", "2026-11-16"]


# ── semanal ──────────────────────────────────────────────────────────────────

def test_semanal_suma_maestro_y_contabilium_y_marca_alarma_contra_compra_previa():
    f = FuentesFalsas(
        maestro=[("2026-11-02", "A", 10.0)],
        contabilium={("Recoleta", "2026-11-02"): 5.0, ("Soho", "2026-11-09"): 4.0},
        venta=[("2026-11-02", "X", 3.0), ("2026-11-09", "X", 20.0)],
    )
    filas = sio.semanal(_ficha(), f, weeks=12)
    assert [r["w"] for r in filas] == ["2026-11-09", "2026-11-02"]  # más reciente primero
    nueva, vieja = filas
    assert vieja == {"w": "2026-11-02", "si": 15.0, "so": 3.0, "diff": 12.0, "si_prev": None, "alarm": False}
    assert nueva["si_prev"] == 15.0 and nueva["alarm"] is True  # vendió 20 con compra previa de 15
    assert ("maestro", "prueba", "semana", 14, False) in f.pedidos  # ventana = semanas + 2


def test_semanal_se_queda_con_las_n_semanas_mas_recientes():
    f = FuentesFalsas(venta=[(w, "X", 1.0) for w in SEMANAS])
    assert [r["w"] for r in sio.semanal(_ficha(), f, weeks=2)] == ["2026-11-16", "2026-11-09"]


# ── local × semana ───────────────────────────────────────────────────────────

def test_local_semanal_aplica_alias_y_excluye_los_none():
    f = FuentesFalsas(
        maestro=[("2026-11-02", "Temple Monroe", 2.0), ("2026-11-02", "Trenque", 9.0)],
        venta=[("2026-11-02", "MONROE", 1.5), ("2026-11-02", "TAP ROOM", 7.0), ("2026-11-02", "SOHO", 1.0)],
    )
    filas = sio.local_semanal(_ficha(), f, weeks=12)
    assert {r["local"] for r in filas} == {"Barrio Chino + Monroe", "Soho"}


def test_local_semanal_estilo_feriado_redondea_y_no_recorta_semanas():
    f = FuentesFalsas(venta=[(w, "SOHO", 1.234) for w in SEMANAS])
    filas = sio.local_semanal(_ficha(estilo_local_semanal="feriado"), f, weeks=1)
    assert filas == [{"w": w, "local": "Soho", "si": 0.0, "so": 1.23} for w in SEMANAS]


def test_local_semanal_estilo_bosque_recorta_semanas_y_ordena_por_local():
    f = FuentesFalsas(
        contabilium={("Recoleta", "2026-11-16"): -2.0},  # nota de crédito sin venta: se descarta
        venta=[(w, "SOHO", 1.234) for w in SEMANAS] + [("2026-11-16", "MONROE", 1.0)],
    )
    filas = sio.local_semanal(_ficha(estilo_local_semanal="bosque"), f, weeks=2)
    assert filas == [
        {"local": "Barrio Chino + Monroe", "w": "2026-11-16", "si": 0.0, "so": 1.0},
        {"local": "Soho", "w": "2026-11-16", "si": 0.0, "so": 1.234},
        {"local": "Soho", "w": "2026-11-09", "si": 0.0, "so": 1.234},
    ]


# ── local × mes ──────────────────────────────────────────────────────────────

def test_local_mensual_suma_contabilium_redondea_y_saltea_ceros():
    f = FuentesFalsas(
        maestro=[("2026-11", "Temple Monroe", 1.111)],
        contabilium={("Barrio Chino + Monroe", "2026-11"): 2.0, ("Soho", "2026-10"): 0.0},
        venta=[("2026-11", "MONROE", 0.5)],
    )
    assert sio.local_mensual(_ficha(), f, months=3) == [
        {"local": "Barrio Chino + Monroe", "mo": "2026-11", "si": 3.11, "so": 0.5},
    ]
    assert ("venta", "prueba", "mes", 3, True) in f.pedidos


# ── nombres de venta ─────────────────────────────────────────────────────────

def test_nombre_de_venta_busca_en_mayusculas_y_si_no_esta_usa_titulo():
    ficha = _ficha()
    assert sio.local_de_venta(ficha, "monroe") == "Barrio Chino + Monroe"
    assert sio.local_de_venta(ficha, "SANTIAGO DEL ESTERO") == "Santiago Del Estero"
    assert sio.local_de_venta(ficha, "TAP ROOM") is None
    assert sio.local_de_venta(ficha, None) == ""


def test_compra_y_venta_del_mismo_local_quedan_en_una_fila_aunque_vengan_en_mayusculas():
    # Contabilium trae "Temple Lab" y la venta "TEMPLE LAB": antes salían dos locales distintos.
    f = FuentesFalsas(contabilium={("Temple Lab", "2026-11-02"): 3.0}, venta=[("2026-11-02", "TEMPLE LAB", 1.0)])
    assert sio.local_semanal(_ficha(), f) == [{"w": "2026-11-02", "local": "Temple Lab", "si": 3.0, "so": 1.0}]


# ── consultas ────────────────────────────────────────────────────────────────

def test_la_compra_de_ventas_maestro_corta_donde_empieza_contabilium_en_todas_las_fichas():
    for ficha in sio.FICHAS.values():
        for grano in ("semana", "mes"):
            sql = sio.sql_compra_maestro(ficha, grano, 14, True, corte="2026-07-01")
            assert "FechaPedido < '2026-07-01'" in sql, (ficha.nombre, grano)


# ── las 4 fichas ─────────────────────────────────────────────────────────────

def test_hay_una_ficha_por_producto_y_red():
    assert set(sio.FICHAS) == {"bosque_temple", "bosque_patagonia", "feriado_temple", "feriado_patagonia"}
    assert sio.FICHAS["bosque_patagonia"].venta_tabla.startswith("patagonia-refugios.")
    assert sio.FICHAS["feriado_temple"].venta_tabla.startswith("temple-bar-439715.")
