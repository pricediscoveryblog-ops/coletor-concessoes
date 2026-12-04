"""Teste offline do tratamento do CSV do Tesouro Direto (mesmo leiaute do PrecoTaxaTesouroDireto.csv)."""
from coletor.soberano import tratar

CSV = """Tipo Titulo;Data Vencimento;Data Base;Taxa Compra Manha;Taxa Venda Manha;PU Compra Manha;PU Venda Manha;PU Base Manha
Tesouro Selic;01/03/2029;03/12/2026;0,06;0,07;20409,10;20394,10;20394,10
Tesouro IPCA+ com Juros Semestrais;15/08/2035;03/12/2026;7,10;7,22;4200,00;4190,00;4190,00
Tesouro IPCA+;15/05/2045;03/12/2026;6,90;7,02;1200,00;1190,00;1190,00
Tesouro Prefixado;01/01/2029;03/12/2026;13,50;13,62;800,00;799,00;799,00
Tesouro Prefixado com Juros Semestrais;01/01/2037;03/12/2026;13,80;;900,00;;899,00
Tesouro Renda+ Aposentadoria Extra;15/01/2065;03/12/2026;6,80;6,92;1500,00;1490,00;1490,00
"""


def test_tratar():
    d = tratar(CSV)
    assert set(d.classe) == {"IPCA", "PRÉ"}
    assert len(d) == 4
    ntnb = d[d.titulo == "Tesouro IPCA+ com Juros Semestrais"].iloc[0]
    assert abs(ntnb.taxa - 7.16) < 1e-9
    ntnf = d[d.titulo == "Tesouro Prefixado com Juros Semestrais"].iloc[0]
    assert abs(ntnf.taxa - 13.80) < 1e-9      # só a taxa de compra disponível
