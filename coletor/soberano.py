"""Série histórica do soberano (Tesouro Direto) — roda no workflow `soberano` e publica na branch `dados-soberano`.

Fonte: Tesouro Transparente, conjunto "Taxas dos Títulos Ofertados pelo Tesouro Direto" (PrecoTaxaTesouroDireto.csv),
taxas diárias desde 31/12/2004. O app usa esta série para o spread da debênture sobre o soberano NA DATA DE EMISSÃO
(a ETTJ ANBIMA do Price Discovery Scanning só existe desde out/2026).

Classes guardadas (as que entram no cálculo do spread):
    IPCA  Tesouro IPCA+ (NTN-B Principal) e Tesouro IPCA+ com Juros Semestrais (NTN-B) — taxa real
    PRÉ   Tesouro Prefixado (LTN) e Tesouro Prefixado com Juros Semestrais (NTN-F) — taxa nominal
taxa = média das taxas de compra e de venda da manhã (% a.a.), aproximação da taxa de mercado do dia.

Saídas em saidas_sob/: soberano_td.parquet (data, classe, titulo, vencimento, taxa_compra, taxa_venda, taxa) e
diagnostico_sob.json.
"""
from __future__ import annotations

import io
import json
import sys
from datetime import datetime, timezone

import pandas as pd
import requests

from .comum import RAIZ

URL = ("https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/"
       "796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv")
SAIDA = RAIZ / "saidas_sob"
CLASSES = {
    "Tesouro IPCA+": "IPCA",
    "Tesouro IPCA+ com Juros Semestrais": "IPCA",
    "Tesouro Prefixado": "PRÉ",
    "Tesouro Prefixado com Juros Semestrais": "PRÉ",
}


def baixar(url: str = URL, tentativas: int = 4) -> str:
    erro = None
    for _ in range(tentativas):
        try:
            r = requests.get(url, timeout=180, headers={"User-Agent": "Mozilla/5.0 (coletor-concessoes)"})
            r.raise_for_status()
            return r.content.decode("utf-8", errors="replace")   # nomes dos títulos são ASCII
        except Exception as e:  # noqa: BLE001
            erro = e
    raise RuntimeError(f"falha ao baixar o CSV do Tesouro Direto: {erro}")


def tratar(texto: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(texto), sep=";", decimal=",", dtype=str)
    df.columns = [c.strip() for c in df.columns]
    df = df[df["Tipo Titulo"].isin(CLASSES)].copy()
    out = pd.DataFrame({
        "data": pd.to_datetime(df["Data Base"], format="%d/%m/%Y", errors="coerce"),
        "classe": df["Tipo Titulo"].map(CLASSES),
        "titulo": df["Tipo Titulo"],
        "vencimento": pd.to_datetime(df["Data Vencimento"], format="%d/%m/%Y", errors="coerce"),
        "taxa_compra": pd.to_numeric(df["Taxa Compra Manha"].str.replace(",", "."), errors="coerce"),
        "taxa_venda": pd.to_numeric(df["Taxa Venda Manha"].str.replace(",", "."), errors="coerce"),
    })
    out["taxa"] = out[["taxa_compra", "taxa_venda"]].mean(axis=1)   # ignora a que faltar
    out = out.dropna(subset=["data", "vencimento", "taxa"])
    out = out[(out["vencimento"] > out["data"]) & (out["taxa"] > -5) & (out["taxa"] < 60)]
    out = out.drop_duplicates(["data", "titulo", "vencimento"], keep="last")
    return out.sort_values(["data", "classe", "vencimento"]).reset_index(drop=True)


def main() -> int:
    SAIDA.mkdir(parents=True, exist_ok=True)
    df = tratar(baixar())
    if df.empty:
        print("[ERRO] série do Tesouro vazia", flush=True)
        return 1
    df.to_parquet(SAIDA / "soberano_td.parquet", index=False)
    diag = {"gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fonte": URL, "linhas": int(len(df)),
            "por_classe": {c: {"linhas": int(len(g)), "inicio": f"{g.data.min():%Y-%m-%d}", "fim": f"{g.data.max():%Y-%m-%d}"}
                           for c, g in df.groupby("classe")}}
    (SAIDA / "diagnostico_sob.json").write_text(json.dumps(diag, indent=1, ensure_ascii=False))
    print(f"[OK] soberano_td: {len(df)} linhas, {df.data.min():%Y-%m-%d} a {df.data.max():%Y-%m-%d}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
