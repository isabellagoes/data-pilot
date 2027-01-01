"""Converte a base do desafio para CSV brasileiro. Uma linha por pedido."""

from pathlib import Path

import pandas as pd

PASTA = Path(__file__).resolve().parent / "dados"
ORIGINAL = PASTA / "sales.csv"
LIMPO = PASTA / "sales_limpo.csv"
COLUNAS = [
    "pedido_id",
    "data",
    "produto",
    "categoria",
    "cliente_id",
    "cidade",
    "canal",
    "quantidade",
    "preco_unitario",
    "status",
]


def limpar(bruto: pd.DataFrame) -> pd.DataFrame:
    faltam = set(COLUNAS) - set(bruto.columns)
    if faltam:
        raise ValueError(f"Colunas ausentes: {', '.join(sorted(faltam))}")
    df = bruto[COLUNAS].copy()
    for col in df.select_dtypes(include=["object", "string"]):
        df[col] = df[col].astype("string").str.strip()
    if df.replace("", pd.NA).isna().any().any():
        raise ValueError("Há campos obrigatórios vazios.")
    df["data"] = pd.to_datetime(df["data"], format="%Y-%m-%d", errors="raise")
    df["status"] = (
        df["status"]
        .str.casefold()
        .str.normalize("NFKD")
        .str.replace(r"[\u0300-\u036f]", "", regex=True)
    )
    if not df["status"].isin(["concluido", "cancelado"]).all():
        raise ValueError("Status inválido. Use concluído ou cancelado.")
    qtd = pd.to_numeric(df["quantidade"], errors="raise")
    preco = pd.to_numeric(df["preco_unitario"], errors="raise")
    if not ((qtd > 0) & (qtd % 1 == 0)).all():
        raise ValueError("Cada quantidade precisa ser um inteiro positivo.")
    if not ((preco >= 0) & ((preco * 100 - (preco * 100).round()).abs() < 1e-6)).all():
        raise ValueError("O preço deve ser positivo ou zero, com até duas casas decimais.")
    df["quantidade"] = qtd.astype("int64")
    df["preco_unitario"] = preco.astype(float)
    df = df.drop_duplicates().reset_index(drop=True)
    if df["pedido_id"].duplicated().any():
        raise ValueError("Mesmo pedido_id com dados diferentes. Revise a origem.")
    centavos = (df["preco_unitario"] * 100).round().astype("int64")
    df["receita"] = (df["quantidade"] * centavos).where(df.status == "concluido", 0) / 100
    return df


def preparar(origem=ORIGINAL, destino=LIMPO):
    df = limpar(pd.read_csv(origem, encoding="utf-8-sig", dtype="string"))
    df.to_csv(
        destino,
        index=False,
        sep=";",
        decimal=",",
        float_format="%.2f",
        date_format="%Y-%m-%d",
        encoding="utf-8-sig",
        lineterminator="\n",
    )
    return len(df)


def carregar(caminho=LIMPO):
    df = pd.read_csv(
        caminho,
        sep=";",
        decimal=",",
        encoding="utf-8-sig",
        parse_dates=["data"],
        dtype={"cliente_id": str, "pedido_id": str},
    )
    # Mantemos inteiros nas somas para que 1 centavo continue sendo 1 centavo.
    df["centavos"] = (df["receita"] * 100).round().astype("int64")
    return df


if __name__ == "__main__":
    print(f"{preparar()} pedidos gravados em {LIMPO.name}.")
