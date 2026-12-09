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


# ---- trimestres sem construção reconciliados com o ano fechado (DFP) e LTM pela soma dos trimestres
from coletor.financeiro import construcao_ltm, construcao_trimestres_ano  # noqa: E402


def _ano(rc_tri, fontes, capex=(10.0, 20.0, 30.0, 40.0), rc_ano=100.0, cc_ano=100.0):
    lin = [{"cnpj": "1", "tipo": "anual", "exercicio": 2023, "trimestre": 4, "dt_fim": "2023-12-31",
            "fonte_construcao": "receita DRE; custo DRE", "receita_construcao": rc_ano, "custo_construcao": cc_ano,
            "receita_reportada": 1000.0, "receita": 1000.0 - rc_ano, "cpv_reportado": 600.0, "cpv": 600.0 - cc_ano,
            "ebitda": 300.0, "lucro_bruto": 400.0, "lucro_liquido": 100.0, "margem_construcao": rc_ano - cc_ano,
            "capex_organico": sum(capex)}]
    for k, (rc, fo, cx) in enumerate(zip(rc_tri, fontes, capex), start=1):
        lin.append({"cnpj": "1", "tipo": "trimestral", "exercicio": 2023, "trimestre": k,
                    "dt_fim": ["2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31"][k - 1], "fonte_construcao": fo,
                    "receita_construcao": rc, "custo_construcao": rc, "receita_reportada": 250.0,
                    "receita": 250.0 - (0 if np.isnan(rc) else rc), "cpv_reportado": 150.0,
                    "cpv": 150.0 - (0 if np.isnan(rc) else rc), "ebitda": 75.0, "lucro_bruto": 100.0,
                    "lucro_liquido": 25.0, "margem_construcao": 0.0, "capex_organico": cx})
    lin.append({"cnpj": "1", "tipo": "ltm", "exercicio": 2023, "trimestre": 4, "dt_fim": "2023-12-31",
                "fonte_construcao": "receita DRE; custo DRE", "receita_construcao": np.nan, "custo_construcao": np.nan,
                "receita_reportada": 1000.0, "receita": 1000.0, "cpv_reportado": 600.0, "cpv": 600.0, "ebitda": 300.0,
                "lucro_bruto": 400.0, "lucro_liquido": 100.0, "margem_construcao": 0.0, "capex_organico": 100.0})
    return pd.DataFrame(lin)


def test_um_trimestre_por_diferenca():
    b = construcao_trimestres_ano(_ano([20.0, 25.0, np.nan, 30.0],
                                       ["receita DVA; custo DVA"] * 2 + ["receita DRE; custo DRE"] + ["receita DRE; custo DRE"]))
    t3 = b[(b.tipo == "trimestral") & (b.trimestre == 3)].iloc[0]
    assert abs(t3.receita_construcao - 25.0) < 1e-9 and abs(t3.receita - 225.0) < 1e-9 and abs(t3.cpv - 125.0) < 1e-9
    assert t3.receita_construcao_diferenca and t3.fonte_construcao.startswith("por diferença")


def test_varios_trimestres_rateio_pelo_capex_e_margem():
    nao = "não identificada (DRE/DVA/DFC)"
    # ano: construção 100, custo 90 (margem 10); 4T identificado 40 sem margem → resto 60 (margem 10) em 1T-3T por capex 10/20/30
    b = construcao_trimestres_ano(_ano([np.nan, np.nan, np.nan, 40.0], [nao, nao, nao, "receita DRE; custo DRE"], cc_ano=90.0))
    q = b[b.tipo == "trimestral"].set_index("trimestre")
    assert np.allclose(q.loc[[1, 2, 3], "receita_construcao"], [10.0, 20.0, 30.0])
    assert abs(q.receita_construcao.sum() - 100.0) < 1e-9                      # trimestres somam o ano
    assert abs((q.receita_construcao - q.custo_construcao).sum() - 10.0) < 1e-9   # margem do ano preservada
    assert abs(q.loc[3, "ebitda"] - (75.0 - 5.0)) < 1e-9                       # margem sai do EBITDA do trimestre
    assert abs(q.loc[3, "lucro_liquido"] - (25.0 - 5.0 * 0.66)) < 1e-9


def test_sem_dfp_identificada_nao_mexe():
    nao = "não identificada (DRE/DVA/DFC)"
    base = _ano([np.nan] * 4, [nao] * 4)
    base.loc[base.tipo == "anual", ["receita_construcao", "fonte_construcao"]] = [np.nan, nao]
    b = construcao_trimestres_ano(base)
    assert not b.receita_construcao_diferenca.any()


def test_ltm_pela_soma_dos_trimestres():
    b = construcao_trimestres_ano(_ano([20.0, 25.0, np.nan, 30.0], ["receita DVA; custo DVA"] * 4))
    b = construcao_ltm(b)
    l = b[b.tipo == "ltm"].iloc[0]
    assert abs(l.receita_construcao - 100.0) < 1e-9 and abs(l.receita - 900.0) < 1e-9
    assert l.fonte_construcao.startswith("soma dos 4 trimestres") and l.receita_construcao_diferenca
