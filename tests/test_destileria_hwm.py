"""Tests del high-water-mark del guardrail de integridad Contabilium."""
from generar_destileria_dashboard import merge_cbl_hwm, meses_con_caida


def B(total, li, ce=10.0, cot=1):
    return {"total": total, "cot": cot, "li": li, "ce": ce}


def test_sin_rebase_conserva_el_maximo():
    hwm = {"2026-10": B(182.0, 41.0)}
    out = merge_cbl_hwm(hwm, {"2026-10": B(149.0, 35.0)})
    assert out["2026-10"] == B(182.0, 41.0)


def test_rebase_baja_el_mes_aprobado_y_no_toca_los_otros():
    hwm = {"2026-10": B(182.0, 41.0), "2026-11": B(260.0, 22.0)}
    cur = {"2026-10": B(149.0, 35.0), "2026-11": B(259.0, 21.9)}
    out = merge_cbl_hwm(hwm, cur, {"2026-10"})
    assert out["2026-10"] == B(149.0, 35.0)
    assert out["2026-11"] == B(260.0, 22.0)


def test_meses_fuera_de_la_corrida_se_conservan():
    hwm = {"2026-06": B(100.0, 9.0)}
    out = merge_cbl_hwm(hwm, {"2026-10": B(1.0, 1.0)}, {"2026-10"})
    assert out["2026-06"] == B(100.0, 9.0)


def test_meses_con_caida_lee_los_errores_del_guardrail():
    errs = ["Facturación $ Contabilium 2026-10 cayó 17.9% vs. el máximo histórico (1 → 2)",
            "Litros Contabilium 2026-10 cayó 13.1% vs. el máximo histórico (1 → 2)",
            "Envases Contabilium 2026-09 cayó 11.0% vs. el máximo histórico (1 → 2)",
            "otro error sin mes"]
    assert meses_con_caida(errs) == {"2026-10", "2026-09"}
    assert meses_con_caida([]) == set()
