"""Regras de negócio compartilhadas pelo painel e pelas ferramentas do chat."""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

MESES = (
    "Janeiro",
    "Fevereiro",
    "Março",
    "Abril",
    "Maio",
    "Junho",
    "Julho",
    "Agosto",
    "Setembro",
    "Outubro",
    "Novembro",
    "Dezembro",
)
TODAS = "Todas as categorias"


@dataclass(frozen=True)
class Filtros:
    inicio: date
    fim: date
    categoria: str = TODAS

    def aplicar(self, df):
        selecao = df.data.between(pd.Timestamp(self.inicio), pd.Timestamp(self.fim))
        if self.categoria != TODAS:
            selecao &= df.categoria.eq(self.categoria)
        return df.loc[selecao]

    def legenda(self):
        return f"{self.categoria} · {self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y}"


def concluidos(df):
    return df.loc[df.status.eq("concluido")]


def receita_total(df):
    return Decimal(int(concluidos(df).centavos.sum())) / 100


def pedidos_concluidos(df):
    return int(concluidos(df).pedido_id.nunique())


def clientes_unicos(df):
    return int(concluidos(df).cliente_id.nunique())


def dividir(valor, base):
    if not base:
        return None
    return (Decimal(valor) / int(base)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ticket_medio(df):
    return dividir(receita_total(df), pedidos_concluidos(df))


def receita_por_cliente(df):
    return dividir(receita_total(df), clientes_unicos(df))


def cancelados(df):
    return int(df.loc[df.status.eq("cancelado"), "pedido_id"].nunique())


def taxa_cancelamento(df):
    # O denominador inclui todos os pedidos do recorte, até os cancelados.
    return dividir(cancelados(df) * 100, df.pedido_id.nunique())


def receita_mensal(df, filtros):
    vendas = concluidos(df)
    meses = pd.period_range(filtros.inicio, filtros.fim, freq="M")
    totais = vendas.groupby(vendas.data.dt.to_period("M")).centavos.sum()
    return {mes: Decimal(int(v)) / 100 for mes, v in totais.reindex(meses, fill_value=0).items()}


def top_cidades(df):
    somas = concluidos(df).groupby("cidade", sort=True).centavos.sum()
    ranking = somas.sort_values(ascending=False, kind="stable").head(5)
    return {cidade: Decimal(int(v)) / 100 for cidade, v in ranking.items()}


def numero(valor):
    return f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def brl(valor):
    return "—" if valor is None else f"R$ {numero(valor)}"


def percentual(valor):
    return "—" if valor is None else numero(valor) + "%"


def mes_extenso(mes):
    return f"{MESES[mes.month - 1]} de {mes.year}"
