"""Sell In / Sell Out del tablero de destilería: una sola receta para los 12 datos.

Compra (sell-in) contra venta (sell-out) de Gin Bosque y Vermú Feriado en las dos
cadenas (Grupo Temple y Patagonia). Antes eran 12 funciones copiadas en
generar_destileria_dashboard.py; ahora cada combinación producto × cadena es una
`Ficha` (qué producto, de qué tabla sale la venta, cuántos litros por unidad, cómo
se llaman los locales en cada fuente) y hay una función por vista:

    semanal(ficha, fuentes)        → SELLINOUT[_PAT|_FER|_FER_PAT]
    local_semanal(ficha, fuentes)  → ..._LOCAL_WK
    local_mensual(ficha, fuentes)  → ..._LOCAL_MO

`fuentes` es quien trae las filas: FuentesBigQuery en producción, una falsa en los
tests (tests/test_sellinout.py). Las vistas solo combinan, renombran y ordenan.

La compra sale de dos lados: Ventas_Maestro_Con_Cluster_Final hasta el corte (tabla
congelada desde 2026-07-01) y Contabilium desde el corte.
"""
from __future__ import annotations

from dataclasses import dataclass

CORTE_CONTABILIUM = "2026-07-01"


@dataclass(frozen=True)
class Ficha:
    """Una combinación producto × cadena."""
    nombre: str
    cluster_maestro: str            # Clusterizacion en Ventas_Maestro (en minúsculas)
    cluster_contabilium: str        # cluster en Contabilium para clientes sin alias
    producto: str                   # regex sobre el nombre de producto de la compra
    alias_maestro: dict             # NombreDeFantasia → local (None = no es de la cadena)
    alias_contabilium: dict | None  # nombre en Contabilium → local (None = el de Grupo Temple)
    venta_tabla: str                # tabla de venta, con proyecto
    venta_litros: str               # expresión SQL de litros vendidos
    venta_filtro: str               # condición extra sobre la venta ("" = ninguna)
    alias_venta: dict               # Establecimiento (MAYÚSCULAS) → local (None = excluir)
    # Herencia de las copias viejas, a igualar en commits aparte:
    corte_maestro: bool             # Ventas_Maestro solo antes del corte (Feriado Patagonia no lo aplicaba)
    estilo_local_semanal: str       # "bosque": 12 semanas, sin redondeo · "feriado": todas, redondeado
    venta_crudo_semanal: bool = False  # local×semana: local de venta sin alias queda en MAYÚSCULAS


# ── Nombres de local ─────────────────────────────────────────────────────────

# Contabilium (desde el corte): nombre de cliente → local de Grupo Temple.
_CBL_SI_ALIAS: dict[str, str | None] = {
    "TEMPLE PUERTO MADERO":   "Puerto Madero",
    "TEMPLE HOLLYWOOD NUEVO": "Hollywood",
    "TEMPLE MASCHWITZ":       "Maschwitz",
    "TEMPLE PALERMO NUEVO":   "Casa Temple",
    "TEMPLE PASEO LA PLAZA":  "Club Temple",
    "TEMPLE RECOLETA SRL":    "Recoleta",
    "TEMPLE RIO GALLEGOS":    "Rio Gallegos",
    "TEMPLE ROSARIO":         "Rosario 2",
    "TEMPLE SALTA":           "Salta",
    "TEMPLE SOHO":            "Soho",
    "TEMPLE CAMINITO":        "Caminito",
    # nombre_fantasia mal cargado en Contabilium (dice "Cordoba" pero la razón
    # social MOLBRA S.A.S. es en realidad el local Güemes — confirmado 2026-08-11).
    "TEMPLE CORDOBA (USAR)":  "Güemes",
    "BONALAR S.R.L":                      "Santiago del Estero",
    "AREA SUR S.R.L. EN FORMACION":        "Comodoro Rivadavia",
    "QUIJOTE TUCUMAN  S. R. L.":           "Tucumán 3",
    # Los Templos Caballito S.R.L. es la razón social de facturación compartida
    # entre Barrio Chino y Monroe — no se puede separar la compra por local.
    "LOS TEMPLOS CABALLITO S.R.L.": "Barrio Chino + Monroe",
    # Clientes nuevos sin cluster (quedaban afuera de la cadena) — confirmados 2026-10-15.
    "TEMPLE RECOLETA (NUEVO)":  "Recoleta",
    "TEMPLE ROSARIO 2":         "Rosario 2",
    "TEMPLE PICHINCHA":         "Rosario 3",
    "TEMPLE COMODORO":          "Comodoro Rivadavia",
    # Compraba Bosque/Feriado pero quedaba con compra 0 (cluster Temple solo vía Admin) — 2026-12-02.
    "TEMPLE LAB":               "Temple Lab",
}

# Contabilium, Cadena Patagonia (Bosque y Feriado: misma cuenta de cliente) — confirmado 2026-08-11.
_CBL_PAT_SI_ALIAS: dict[str, str | None] = {
    "PATAGONIA POSADAS BEER S.A.": "Mis - Posadas",
    # razón social compartida entre los dos locales de Puerto Iguazú.
    "PATAGONIA IGUAZU BEER":       "Mis - Puerto Iguazu (Ambos)",
    # local sin visibilidad de venta en curated_mix — se muestra la compra igual,
    # el sell-out queda en 0 a propósito (confirmado, no es bug).
    "PATAGONIA 24.7":              "24.7",
    # detectados 2026-08-12 comprando Bosque en Contabilium bajo cluster "Sin
    # Cluster" en lugar de "Cadena Patagonia" — el alias los rescata igual.
    "PATAGONIA LANUS":             "Ba - Lanus",
    "PATAGONIA NEUQUEN":           "Neuquen",
    # Razones sociales de franquicias Patagonia sin conectar — confirmado Darwin 2026-12-02.
    "BRUNO HERMANOS SRL":          "Mis - Puerto Iguazu (Ambos)",
    "BARES DEL SUR SRL":           "Bahia Blanca",
    "PATAGONIA TUCUMAN S.A.S":     "Tcm - Abasto",
    "BARRIO DAMALE S.R.L.":        "Sfe - Alto Rosario",
    "ALICIA 1050 S.A.":            "Puerto Madero",   # Patagonia Puerto Madero
}

# Ventas_Maestro, Grupo Temple (Bosque y Feriado usan la misma lista).
_TEMPLE_SI_ALIAS: dict[str, str | None] = {
    "Temple Craft Madero":              "Puerto Madero",
    "Temple Hollywood":                 "Hollywood",
    "MINIMARKET (Distri Rio Gallegos)": "Rio Gallegos",
    "Temple Barrio Chino":              "Barrio Chino + Monroe",
    "Temple Paseo La Plaza":            "Club Temple",
    "Temple Craft Soho":                "Soho",
    "Temple Monroe":                    "Barrio Chino + Monroe",
    "Temple Recoleta":                  "Recoleta",
    "Temple Santiago del Estero":       "Santiago del Estero",
    "Temple Craft Pilar":               "Pilar",
    "Temple Craft Salta":               "Salta",
    "Temple Comodoro":                  "Comodoro Rivadavia",
    "Temple Maschwitz":                 "Maschwitz",
    "Temple Cordoba":                   "Córdoba",
    "Temple Caminito":                  "Caminito",
    "Temple Palermo":                   "Casa Temple",
    "Temple Rio Gallegos":              "Rio Gallegos",
    "Temple Rosario":                   "Rosario 2",
    "Patagonia Santiago del estero":    None,   # cadena Patagonia, no Temple
    "Barra Patio de los Lecheros":      None,   # no es cadena Grupo Temple
    "Trenque Craft":                    None,   # no es cadena Grupo Temple
}

# Venta Grupo Temple (curated_gin / curated_feriado): Establecimiento → local.
_TEMPLE_SO_ALIAS: dict[str, str | None] = {
    "PUERTO MADERO":       "Puerto Madero",
    "HOLLYWOOD":           "Hollywood",
    "CLUB TEMPLE":         "Club Temple",
    "SOHO":                "Soho",
    "CASA TEMPLE":         "Casa Temple",
    "MASCHWITZ":           "Maschwitz",
    "RIO GALLEGOS":        "Rio Gallegos",
    "BARRIO CHINO":        "Barrio Chino + Monroe",
    "SALTA":               "Salta",
    "PILAR":               "Pilar",
    "MONROE":              "Barrio Chino + Monroe",
    "CORRIENTES":          "Corrientes",
    "RECOLETA":            "Recoleta",
    "SANTIAGO DEL ESTERO": "Santiago del Estero",
    "ROSARIO 2":           "Rosario 2",
    "COMODORO RIVADAVIA":  "Comodoro Rivadavia",
    "TUCUMAN 3":           "Tucumán 3",
    "CAMINITO":            "Caminito",
    "GUEMES":              "Güemes",
    "PINAMAR":             "Pinamar",
}
_FER_TEMPLE_SO_ALIAS = {**_TEMPLE_SO_ALIAS, "TAP ROOM": None}  # no es local de cadena

# Ventas_Maestro, Cadena Patagonia.
_PAT_SI_ALIAS: dict[str, str | None] = {
    "Patagonia Casa Tango":      "Casa Del Tango",
    "Patagonia Lanus":           "Ba - Lanus",
    "Patagonia Leloir":          "Leloir",
    "Patagonia Mendoza":         "Mendoza",
    "Refugio Patagonia Parana":  "Parana",
}
_FER_PAT_SI_ALIAS: dict[str, str | None] = {
    "Patagonia Casa Tango":              "Casa Del Tango",
    "Patagonia Leloir":                  "Leloir",
    "Patagonia Bahia Blanca":            "Bahia Blanca",
    "Patagonia Mendoza":                 "Mendoza",
    "PATAGONIA Neuquen":                 "Neuquen",
    "CERVECER\u00cdA PATAGONIA Neuquen": "Neuquen",
    "Patagonia El Chalten":              "Chalten",
    "PATAGONIA USHUAIA":                 "Ushuaia",
    "PATAGONIA CALAFATE":                "Calafate",
    "PATAGONIA RIO GALLEGOS":            "Rio Gallegos",
    "Patagonia Armenia":                 "Ba - Plaza Armenia",
    "Patagonia Riobamba":                "Ba - Riobamba",
    "Patagonia Puerto Madero":           "Puerto Madero",
    "Refugio Patagonia Parana":          "Parana",
    "Patagonia Caril\u00f3":             "Carilo",
    "Refugio Patagonia Jujuy":           "Jujuy",
    "Patagonia Lanus":                   "Ba - Lanus",
    "CERVECERIA PATAGONIA (PINAMAR)":    "Pinamar",
    "PATAGONIA POSADAS BEER S.A.":       "Mis - Posadas",
    "PATAGONIA ROSARIO LA FLORIDA":      "Sfe - Rosario La Florida",
    "PATAGONIA LA PLATA 20 Y 50":        None,   # sin match en curated_mix
    "BARRIO DAMALE S.R.L.":              None,   # distribuidor
}

# Venta Patagonia (curated_mix): los dos Iguazú se suman bajo el canónico de la compra.
_PAT_SO_ALIAS: dict[str, str | None] = {
    "MIS - PUERTO IGUAZU":   "Mis - Puerto Iguazu (Ambos)",
    "MIS - PUERTO IGUAZU 2": "Mis - Puerto Iguazu (Ambos)",
}

# Productos de curated_mix Patagonia que llevan 50 ml de Gin Bosque en la receta.
_PAT_SO_PRODUCTS = [
    'GIN TONIC - BOSQUE GIN',
    'BOTELLA GIN TONIC - (BOSQUE GIN)',
    'GIN TONIC LIMON',
    'GIN TONIC LIMA',
    'GIN TONIC POMELO',
    'GIN TONIC NARANJA',
    'GIN PEPINO',
    'GIN FRUTOS',
    'GIN MARACUYA',
    'GIN PEPINO LIMON',
    'GIN BOTELLA MEDIDA',
    'DRAGON GIN',
]
_FER_PAT_SO_PRODUCTS = ['VERMU FERIADO', 'VERMU FERIADO CON TONICA', 'VERMU FERIADO CON POMELO']


def _en(productos):
    return "UPPER(TRIM(Producto)) IN (" + ", ".join(f"'{p}'" for p in productos) + ")"


_BOSQUE = r'GIN BOSQUE.*(500|750)'

FICHAS: dict[str, Ficha] = {
    "bosque_temple": Ficha(
        nombre="bosque_temple", cluster_maestro="cadena grupo temple",
        cluster_contabilium="Cadena Grupo Temple", producto=_BOSQUE,
        alias_maestro=_TEMPLE_SI_ALIAS, alias_contabilium=None,
        venta_tabla="temple-bar-439715.curated_database.curated_gin",
        venta_litros="SUM(Gin_Total)", venta_filtro="", alias_venta=_TEMPLE_SO_ALIAS,
        corte_maestro=True, estilo_local_semanal="bosque",
    ),
    "feriado_temple": Ficha(
        nombre="feriado_temple", cluster_maestro="cadena grupo temple",
        cluster_contabilium="Cadena Grupo Temple", producto=r'FERIADO',
        alias_maestro=_TEMPLE_SI_ALIAS, alias_contabilium=None,
        venta_tabla="temple-bar-439715.curated_database.curated_feriado",
        venta_litros="SUM(Feriado_Total)", venta_filtro="", alias_venta=_FER_TEMPLE_SO_ALIAS,
        corte_maestro=True, estilo_local_semanal="feriado", venta_crudo_semanal=True,
    ),
    "bosque_patagonia": Ficha(
        nombre="bosque_patagonia", cluster_maestro="cadena patagonia",
        cluster_contabilium="Cadena Patagonia", producto=_BOSQUE,
        alias_maestro=_PAT_SI_ALIAS, alias_contabilium=_CBL_PAT_SI_ALIAS,
        venta_tabla="patagonia-refugios.curated_database.curated_mix",
        venta_litros="SUM(Cantidad) * 0.05",                    # 50 ml de gin por trago
        venta_filtro=_en(_PAT_SO_PRODUCTS), alias_venta=_PAT_SO_ALIAS,
        corte_maestro=True, estilo_local_semanal="bosque",
    ),
    "feriado_patagonia": Ficha(
        nombre="feriado_patagonia", cluster_maestro="cadena patagonia",
        cluster_contabilium="Cadena Patagonia", producto=r'FERIADO',
        alias_maestro=_FER_PAT_SI_ALIAS, alias_contabilium=_CBL_PAT_SI_ALIAS,
        venta_tabla="patagonia-refugios.curated_database.curated_mix",
        venta_litros="SUM(COALESCE(tragos_total, 0)) * 0.12",   # 120 ml de vermú por trago
        venta_filtro=_en(_FER_PAT_SO_PRODUCTS) + " AND categoria = 'VERMUTH'",
        alias_venta=_PAT_SO_ALIAS,
        corte_maestro=False, estilo_local_semanal="feriado",
    ),
}


def local_de_venta(ficha: Ficha, establecimiento, crudo_sin_alias=False) -> str | None:
    """Nombre de local para una fila de venta (None = no es local de la cadena)."""
    crudo = establecimiento or ""
    return ficha.alias_venta.get(crudo.upper(), crudo if crudo_sin_alias else crudo.title())


def _suma(mapa, clave, litros):
    mapa[clave] = mapa.get(clave, 0.0) + litros


# ── Vistas ───────────────────────────────────────────────────────────────────

def semanal(ficha: Ficha, fuentes, weeks: int = 12) -> list[dict]:
    """Total de la cadena por semana, más reciente primero.
    Alarma: venta de la semana > compra de la semana anterior."""
    si = {p: litros for p, _l, litros in fuentes.compra_maestro(ficha, "semana", weeks + 2, False)}
    so = {p: litros for p, _l, litros in fuentes.venta(ficha, "semana", weeks + 2, False)}
    for (_local, semana), litros in fuentes.compra_contabilium(ficha, "semana").items():
        _suma(si, semana, litros)

    semanas = sorted(set(si) | set(so), reverse=True)[:weeks]
    filas = []
    for i, semana in enumerate(semanas):
        compra, venta = si.get(semana, 0.0), so.get(semana, 0.0)
        anterior = semanas[i + 1] if i + 1 < len(semanas) else None
        compra_previa = si.get(anterior) if anterior else None
        filas.append({
            "w": semana, "si": compra, "so": venta, "diff": round(compra - venta, 2),
            "si_prev": compra_previa, "alarm": compra_previa is not None and venta > compra_previa,
        })
    return filas


def _por_local(ficha, fuentes, grano, n, venta_cruda=False):
    """{(local, periodo): litros} de compra y de venta, ya con nombres de local."""
    si, so = {}, {}
    for periodo, local, litros in fuentes.compra_maestro(ficha, grano, n, True):
        canon = ficha.alias_maestro.get(local, local)
        if canon is not None:
            _suma(si, (canon, periodo), litros)
    for clave, litros in fuentes.compra_contabilium(ficha, grano).items():
        _suma(si, clave, litros)
    for periodo, local, litros in fuentes.venta(ficha, grano, n, True):
        canon = local_de_venta(ficha, local, venta_cruda)
        if canon is not None:
            _suma(so, (canon, periodo), litros)
    return si, so


def local_semanal(ficha: Ficha, fuentes, weeks: int = 12) -> list[dict]:
    """Compra y venta por local y semana (vistas "Por local" y "Sem × Local")."""
    si, so = _por_local(ficha, fuentes, "semana", weeks + 2, ficha.venta_crudo_semanal)
    claves = set(si) | set(so)
    if ficha.estilo_local_semanal == "bosque":
        semanas = sorted({s for _l, s in claves}, reverse=True)[:weeks]
        filas = []
        for local in sorted({l for l, _s in claves}):
            for semana in semanas:
                compra, venta = si.get((local, semana), 0.0), so.get((local, semana), 0.0)
                if compra > 0 or venta > 0:
                    filas.append({"local": local, "w": semana, "si": compra, "so": venta})
        return filas

    filas = []
    for local, semana in sorted(claves, key=lambda k: (k[1], k[0])):
        compra, venta = round(si.get((local, semana), 0.0), 2), round(so.get((local, semana), 0.0), 2)
        if compra == 0 and venta == 0:
            continue
        filas.append({"w": semana, "local": local, "si": compra, "so": venta})
    return filas


def local_mensual(ficha: Ficha, fuentes, months: int = 3) -> list[dict]:
    """Compra y venta por local y mes calendario (filtros Mes Actual / Mes Anterior)."""
    si, so = _por_local(ficha, fuentes, "mes", months)
    filas = []
    for local, mes in sorted(set(si) | set(so)):
        compra, venta = round(si.get((local, mes), 0.0), 2), round(so.get((local, mes), 0.0), 2)
        if compra == 0 and venta == 0:
            continue
        filas.append({"local": local, "mo": mes, "si": compra, "so": venta})
    return filas


# ── Fuente real: BigQuery ────────────────────────────────────────────────────

_PERIODO = {
    "semana": ("DATE_TRUNC({col}, WEEK(MONDAY))", "WEEK"),
    "mes":    ("FORMAT_DATE('%Y-%m', {col})", "MONTH"),
}


class FuentesBigQuery:
    """Trae las filas de BigQuery. `cot_fc_cte` y `cluster_map` vienen del script de
    destilería (los usa también para otras pestañas): la CTE de pares COT→FC, para no
    contar dos veces los litros de una cotización luego facturada, y el mapa de
    nombre Contabilium → cluster para clientes sin cluster cargado."""

    def __init__(self, creds, cot_fc_cte: str, cluster_map: dict, corte: str = CORTE_CONTABILIUM):
        from google.cloud import bigquery
        self._bq = bigquery
        self._creds = creds
        self._cot_fc_cte = cot_fc_cte
        self._cluster_map = cluster_map
        self._corte = corte
        self._clientes = {}

    def _cliente(self, proyecto):
        if proyecto not in self._clientes:
            self._clientes[proyecto] = self._bq.Client(project=proyecto, credentials=self._creds)
        return self._clientes[proyecto]

    def _filas(self, proyecto, sql, por_local):
        return [(str(r.periodo), r.local if por_local else None, float(r.litros))
                for r in self._cliente(proyecto).query(sql).result(timeout=60)]

    def compra_maestro(self, ficha, grano, n, por_local):
        periodo, unidad = _PERIODO[grano]
        local = "TRIM(NombreDeFantasia) AS local," if por_local else ""
        corte = f"AND FechaPedido < '{self._corte}'" if ficha.corte_maestro else ""
        sql = f"""
        SELECT {periodo.format(col="FechaPedido")} AS periodo, {local}
               ROUND(SUM(COALESCE(Litros, 0)), 2) AS litros
        FROM `temple-brewery.Destileria.Ventas_Maestro_Con_Cluster_Final`
        WHERE LOWER(TRIM(Clusterizacion)) = '{ficha.cluster_maestro}'
          AND REGEXP_CONTAINS(UPPER(TRIM(Producto)), r'{ficha.producto}')
          AND FechaPedido >= DATE_SUB(CURRENT_DATE(), INTERVAL {n} {unidad})
          {corte}
        GROUP BY periodo{", local" if por_local else ""}
        """
        return self._filas("temple-brewery", sql, por_local)

    def venta(self, ficha, grano, n, por_local):
        periodo, unidad = _PERIODO[grano]
        local = "TRIM(Establecimiento) AS local," if por_local else ""
        filtro = f"AND {ficha.venta_filtro}" if ficha.venta_filtro else ""
        sql = f"""
        SELECT {periodo.format(col="Fecha")} AS periodo, {local}
               ROUND({ficha.venta_litros}, 2) AS litros
        FROM `{ficha.venta_tabla}`
        WHERE Fecha >= DATE_SUB(CURRENT_DATE(), INTERVAL {n} {unidad})
          {filtro}
        GROUP BY periodo{", local" if por_local else ""}
        """
        return self._filas(ficha.venta_tabla.split(".")[0], sql, por_local)

    def compra_contabilium(self, ficha, grano):
        """Compra desde Contabilium por (local, periodo). Los nombres con alias son locales
        conocidos (se confía en el alias aunque el cluster venga 'Sin Cluster'); el resto
        entra solo si su cluster es el de la cadena."""
        alias = _CBL_SI_ALIAS if ficha.alias_contabilium is None else ficha.alias_contabilium
        periodo = "DATE_TRUNC(ci.fecha_emision, WEEK(MONDAY))" if grano == "semana" \
            else "FORMAT_DATE('%Y-%m', ci.fecha_emision)"
        sql = f"""
        WITH {self._cot_fc_cte},
        cluster_map AS (
          SELECT NombreDeFantasia, Clusterizacion
          FROM `temple-brewery.Destileria.vw_ventas_con_cluster`
          WHERE Clusterizacion IS NOT NULL
          QUALIFY ROW_NUMBER() OVER (
            PARTITION BY NombreDeFantasia ORDER BY FechaPedido DESC
          ) = 1
        )
        SELECT
          {periodo} AS periodo,
          COALESCE(NULLIF(TRIM(cl.nombre_fantasia),''), NULLIF(TRIM(cl.razon_social),''), 'Sin nombre') AS nd,
          COALESCE(cl.cluster, cm.Clusterizacion, 'Sin Cluster') AS cluster_raw,
          (CASE WHEN ci.tipo_fc LIKE 'NC%' THEN -1 ELSE 1 END)
              * IF(pf.fc_id IS NULL, ROUND(COALESCE(ci.litros, 0.0), 3), 0.0)   AS litros
        FROM `temple-bar-439715.Destileria_Contabilium.comprobantes_items` ci
        LEFT JOIN `temple-bar-439715.Destileria_Contabilium.clientes` cl
            ON ci.id_cliente = cl.id_cliente
        LEFT JOIN cluster_map cm
            ON TRIM(cl.nombre_fantasia) = cm.NombreDeFantasia
        LEFT JOIN cot_fc_pares pf ON pf.fc_id = ci.id_comprobante   -- litros ya contados en la COT
        WHERE ci.fecha_emision >= '{self._corte}'
          AND ci.tipo_fc IN ('FCA','FCB','FCC','FCE','FCM','COT','NCA','NCB','NCC','NCT')
          AND COALESCE(ci.cantidad, 0) > 0
          AND COALESCE(ci.tipo_item, 'P') != 'S'
          AND REGEXP_CONTAINS(UPPER(TRIM(ci.concepto)), r'{ficha.producto}')
        """
        resultado: dict[tuple, float] = {}
        for r in self._cliente("temple-bar-439715").query(sql).result(timeout=60):
            if r.nd in alias:
                canon = alias[r.nd]
                if canon is None:
                    continue
            else:
                if self._cluster_map.get(r.nd, r.cluster_raw) != ficha.cluster_contabilium:
                    continue
                canon = r.nd.title()
            _suma(resultado, (canon, str(r.periodo)), float(r.litros))
        return resultado
