"""Receita de construção estimada (capex DFC × fator histórico) quando a construção não é identificada."""
import numpy as np
import pandas as pd

from coletor.financeiro import FATOR_PADRAO, construcao_estimada, fator_construcao


def _base():
    ident = [{"cnpj": f"{i:014d}", "tipo": "anual", "fonte_construcao": "receita DVA; custo DVA",
              "receita_construcao": 90.0, "capex_organico": 100.0, "receita_reportada": 500.0, "receita": 410.0,
              "cpv_reportado": 300.0, "cpv": 210.0, "ebitda": 150.0, "lucro_bruto": 200.0, "margem_construcao": 0.0}
             for i in range(40)]
    alvo = [
        # não identificada: estima 0,9 × 200 = 180
        {"cnpj": "99", "tipo": "anual", "fonte_construcao": "não identificada (DRE/DVA/DFC)", "receita_construcao": np.nan,
         "capex_organico": 200.0, "receita_reportada": 700.0, "receita": 700.0, "cpv_reportado": 400.0, "cpv": 400.0,
         "ebitda": 250.0, "lucro_bruto": 300.0, "margem_construcao": 0.0, "margem_ebitda": 250.0 / 700.0},
        # só margem: custo estimado = receita estimada − margem já retirada
        {"cnpj": "98", "tipo": "anual", "fonte_construcao": "só margem DFC", "receita_construcao": np.nan,
         "capex_organico": 100.0, "receita_reportada": 600.0, "receita": 600.0, "cpv_reportado": 350.0, "cpv": 350.0,
         "ebitda": 200.0, "lucro_bruto": 245.0, "margem_construcao": 5.0},
        # pré-operação: construção estimada ≥ 90% da receita → não mexe
        {"cnpj": "97", "tipo": "anual", "fonte_construcao": "não identificada (DRE/DVA/DFC)", "receita_construcao": np.nan,
         "capex_organico": 500.0, "receita_reportada": 20.0, "receita": 20.0, "cpv_reportado": 10.0, "cpv": 10.0,
         "ebitda": 5.0, "lucro_bruto": 10.0, "margem_construcao": 0.0},
    ]
    return pd.DataFrame(ident + alvo)


def test_fator_historico():
    f, n = fator_construcao(_base())
    assert n == 40 and abs(f - 0.9) < 1e-9
    assert fator_construcao(_base().iloc[:10])[0] == FATOR_PADRAO   # histórico curto → fator padrão


def test_estimativa():
    d = {}
    b = construcao_estimada(_base(), d).set_index("cnpj")
    assert abs(b.loc["99", "receita"] - 520.0) < 1e-9 and abs(b.loc["99", "cpv"] - 220.0) < 1e-9
    assert b.loc["99", "receita_construcao_estimada"] and b.loc["99", "fonte_construcao"].startswith("estimada")
    assert abs(b.loc["99", "margem_ebitda"] - 250.0 / 520.0) < 1e-9
    assert abs(b.loc["98", "receita"] - 510.0) < 1e-9 and abs(b.loc["98", "cpv"] - 265.0) < 1e-9
    assert b.loc["97", "receita"] == 20.0 and not b.loc["97", "receita_construcao_estimada"]
    assert "não estimada" in b.loc["97", "fonte_construcao"]
    # períodos com construção identificada não mudam
    assert (b.drop(index=["99", "98", "97"])["receita"] == 410.0).all()
    assert d["construcao_estimada"]["periodos_estimados"] == 2
