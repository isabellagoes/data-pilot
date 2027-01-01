"""Catálogo do agente e validação de chamadas. Nenhuma função executa código do modelo."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

import metricas as m

DESCRICOES = {
    "receita_total": "Soma da receita das vendas concluídas, também chamada faturamento.",
    "pedidos_concluidos": "Quantidade de pedidos concluídos, não o número de itens vendidos.",
    "ticket_medio": "Receita média por pedido concluído. Use para ticket médio.",
    "clientes_unicos": "Quantidade de clientes distintos com pelo menos uma compra concluída.",
    "taxa_cancelamento": "Percentual e quantidade de pedidos cancelados sobre todos os pedidos.",
    "receita_por_cliente": "Receita média por cliente distinto, incluindo compras repetidas. Não é ticket médio.",
    "receita_mensal": "Série de receita por mês, incluindo meses sem vendas.",
    "melhor_mes": "Mês ou meses com maior receita e o valor do pico.",
    "top_cidades": "Ranking de até cinco cidades com maior receita, com valores em reais.",
}


def normalizar(texto):
    decomposicao = unicodedata.normalize("NFD", texto.casefold())
    return "".join(c for c in decomposicao if not unicodedata.combining(c)).strip()


def ferramentas(categorias):
    campos = {
        "categoria": {
            "type": "string",
            "enum": sorted(categorias),
            "description": "Omita se a pergunta não especificar uma categoria.",
        },
        "inicio": {
            "type": "string",
            "description": "Primeiro dia incluído, no formato AAAA-MM-DD.",
        },
        "fim": {"type": "string", "description": "Último dia incluído, no formato AAAA-MM-DD."},
    }
    return [
        {
            "type": "function",
            "function": {
                "name": nome,
                "description": descricao,
                "parameters": {
                    "type": "object",
                    "properties": campos,
                    "required": [],
                    "additionalProperties": False,
                },
            },
        }
        for nome, descricao in DESCRICOES.items()
    ]


def validar_filtros(df, ativos, argumentos):
    if not isinstance(argumentos, dict) or set(argumentos) - {"categoria", "inicio", "fim"}:
        raise ValueError("Parâmetros desconhecidos.")
    if not all(isinstance(v, str) for v in argumentos.values()):
        raise ValueError("Parâmetros precisam ser texto.")
    categorias = {normalizar(c): c for c in df.categoria.unique()}
    categoria = ativos.categoria
    if "categoria" in argumentos:
        categoria = categorias.get(normalizar(argumentos["categoria"]))
        if not categoria or ativos.categoria not in (m.TODAS, categoria):
            raise ValueError("Escolha uma categoria disponível ou ajuste o filtro do painel.")

    def dia(chave, padrao):
        if chave not in argumentos:
            return padrao
        valor = argumentos[chave]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
            raise ValueError("Informe a data como AAAA-MM-DD.")
        return date.fromisoformat(valor)

    inicio = dia("inicio", ativos.inicio)
    fim = dia("fim", ativos.fim)
    if not ativos.inicio <= inicio <= fim <= ativos.fim:
        raise ValueError("O intervalo solicitado está fora do filtro ou tem datas invertidas.")
    return m.Filtros(inicio, fim, categoria)


@dataclass(frozen=True)
class Resultado:
    ferramenta: str
    recorte: str
    texto: str
    detalhe: str = ""


def executar(nome, argumentos, df, ativos):
    if nome not in DESCRICOES:
        raise ValueError("Ferramenta indisponível.")
    filtros = validar_filtros(df, ativos, argumentos)
    dados = filtros.aplicar(df)
    detalhe = ""
    if dados.empty:
        texto = "Não há pedidos nesse recorte."
    elif nome == "taxa_cancelamento":
        texto = f"A taxa de cancelamento foi de {m.percentual(m.taxa_cancelamento(dados))}."
        detalhe = f"{m.cancelados(dados)} de {dados.pedido_id.nunique()} pedidos foram cancelados."
    elif nome == "pedidos_concluidos":
        texto = f"Pedidos concluídos no período — {m.pedidos_concluidos(dados)}."
    elif nome == "clientes_unicos":
        texto = f"Clientes com compras concluídas — {m.clientes_unicos(dados)}."
    elif nome == "receita_total":
        texto = f"A receita total foi de {m.brl(m.receita_total(dados))}."
        detalhe = f"Pedidos concluídos — {m.pedidos_concluidos(dados)}."
    elif nome == "receita_mensal":
        texto = "Receita mensal dos pedidos concluídos"
        detalhe = "\n".join(
            f"{m.mes_extenso(mes)} — {m.brl(v)}"
            for mes, v in m.receita_mensal(dados, filtros).items()
        )
    elif not m.pedidos_concluidos(dados):
        texto = "Não houve pedidos concluídos nesse recorte."
    elif nome == "ticket_medio":
        texto = f"O ticket médio foi de {m.brl(m.ticket_medio(dados))} por pedido."
        detalhe = f"{m.brl(m.receita_total(dados))} em receita ÷ {m.pedidos_concluidos(dados)} pedidos concluídos."
    elif nome == "receita_por_cliente":
        texto = f"A receita média por cliente foi de {m.brl(m.receita_por_cliente(dados))}."
        detalhe = f"{m.brl(m.receita_total(dados))} em receita ÷ {m.clientes_unicos(dados)} clientes únicos."
    elif nome == "melhor_mes":
        serie = m.receita_mensal(dados, filtros)
        pico = max(serie.values())
        melhores = [m.mes_extenso(mes) for mes, v in serie.items() if v == pico]
        texto = f"{', '.join(melhores)} — {m.brl(pico)} em vendas concluídas."
    elif nome == "top_cidades":
        texto = "Cidades com maior receita"
        detalhe = "\n".join(
            f"{i}. {cidade} — {m.brl(v)}"
            for i, (cidade, v) in enumerate(m.top_cidades(dados).items(), 1)
        )
    else:
        raise ValueError("Ferramenta sem implementação.")
    return Resultado(nome, filtros.legenda(), texto, detalhe)
