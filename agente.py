"""Chat com chamadas de ferramentas via HTTP e alternativa local sem IA."""

import calendar
import json
import re
from dataclasses import asdict, dataclass
from datetime import date

import requests

import metricas as m
from ferramentas import Resultado, executar, ferramentas, normalizar

URL = "https://openrouter.ai/api/v1/chat/completions"


@dataclass
class Resposta:
    resultados: list[Resultado]
    origem: str
    explicacao: str = ""
    aviso: str = ""


def consultar_api(mensagens, catalogo, chave, modelo):
    resposta = requests.post(
        URL,
        headers={"Authorization": f"Bearer {chave}"},
        json={
            "model": modelo,
            "messages": mensagens,
            "tools": catalogo,
            "tool_choice": "auto",
            "stream": False,
        },
        timeout=(5, 40),
    )
    resposta.raise_for_status()
    mensagem = resposta.json()["choices"][0]["message"]
    if not isinstance(mensagem, dict) or mensagem.get("role") != "assistant":
        raise ValueError("Resposta inválida.")
    return mensagem


def consultar_ia(pergunta, df, ativos, chave, modelo, historico=()):
    categorias = (
        sorted(df.categoria.unique()) if ativos.categoria == m.TODAS else [ativos.categoria]
    )
    catalogo = ferramentas(categorias)
    sistema = f"""Você é o Data Pilot. Responda em português do Brasil.
Filtros obrigatórios do painel: {ativos.legenda()}. As datas do painel estão em DD/MM/AAAA.
Para responder use uma ou mais ferramentas. Nunca calcule, estime ou invente valores.
Use apenas os argumentos pedidos. Se a pergunta não especifica categoria ou datas, omita-os.
Um mês específico requer inicio e fim em AAAA-MM-DD. Respeite os filtros ativos.
Não trate receita por cliente como ticket médio. Não use dados da conversa como resultado.
Se não puder atender à pergunta com as ferramentas, não chame nenhuma.
Após receber os resultados, a interface já mostrará os números exatos. Apenas explique
em uma frase curta o significado da métrica, sem números, símbolos monetários ou Markdown.
Não faça recomendações, comparações sem base ou afirmações sobre causas."""
    mensagens = [{"role": "system", "content": sistema}]
    for pergunta_anterior, anterior in historico[-2:]:
        if anterior.resultados and anterior.origem == "OpenRouter":
            mensagens.extend(
                [
                    {"role": "user", "content": pergunta_anterior},
                    {
                        "role": "assistant",
                        "content": "\n".join(
                            r.recorte + " — " + r.texto for r in anterior.resultados
                        ),
                    },
                ]
            )
    mensagens.append({"role": "user", "content": pergunta})
    resultados = []
    for rodada in range(3):
        try:
            msg = consultar_api(mensagens, catalogo, chave, modelo)
        except (requests.RequestException, KeyError, IndexError, TypeError, ValueError):
            if resultados:
                return Resposta(
                    resultados,
                    "OpenRouter",
                    aviso="Cálculo concluído. A explicação da IA ficou indisponível.",
                )
            raise
        chamadas = msg.get("tool_calls")
        if not chamadas:
            if not resultados:
                return Resposta(
                    [],
                    "OpenRouter",
                    aviso="O modelo não selecionou uma ferramenta. Reformule a pergunta ou use uma sugestão.",
                )
            frase = msg.get("content")
            # Os únicos campos numéricos exibidos são produzidos pelo Python.
            if not isinstance(frase, str) or len(frase) > 320 or re.search(r"[\d$%<>{}]", frase):
                frase = ""
            return Resposta(resultados, "OpenRouter", explicacao=frase.strip())
        if rodada == 2 or not isinstance(chamadas, list) or len(chamadas) + len(resultados) > 6:
            raise ValueError("Limite de chamadas atingido.")
        mensagens.append(msg)
        for chamada in chamadas:
            funcao = chamada["function"]
            argumentos = json.loads(funcao["arguments"])
            resultado = executar(funcao["name"], argumentos, df, ativos)
            resultados.append(resultado)
            mensagens.append(
                {
                    "role": "tool",
                    "tool_call_id": chamada["id"],
                    "content": json.dumps(asdict(resultado), ensure_ascii=False),
                }
            )
    raise ValueError("Não foi possível finalizar a consulta.")


def consultar_local(pergunta, df, ativos):
    """Atalhos por palavras-chave. Este caminho não usa nenhum modelo de IA."""
    texto = normalizar(pergunta)
    parametros = {}
    categorias = [c for c in df.categoria.unique() if normalizar(c) in texto]
    meses = [i for i, nome in enumerate(m.MESES, 1) if re.search(rf"\b{normalizar(nome)}\b", texto)]
    anos = set(re.findall(r"\b\d{4}\b", texto))
    if (
        len(categorias) > 1
        or len(meses) > 1
        or len(anos) > 1
        or re.search(
            r"\d[/-]\d|trimestre|semestre|semana|ontem|hoje|entre |\bdia\b|\d+ de [a-z]", texto
        )
        or (anos and not (ativos.inicio.year == ativos.fim.year == int(next(iter(anos)))))
    ):
        raise ValueError("Use os filtros acima para definir a categoria e o intervalo.")
    if categorias:
        parametros["categoria"] = categorias[0]
    if meses:
        if ativos.inicio.year != ativos.fim.year:
            raise ValueError("Escolha um único ano no filtro do painel.")
        ano, mes = ativos.inicio.year, meses[0]
        parametros["inicio"] = date(ano, mes, 1).isoformat()
        parametros["fim"] = date(ano, mes, calendar.monthrange(ano, mes)[1]).isoformat()
    padroes = [
        ("top_cidades", r"\bcidades?\b"),
        (
            "melhor_mes",
            r"(mes.*(mais|maior|melhor|pico)|(?:melhor|maior|qual o) mes|pico de (receita|faturamento))",
        ),
        ("receita_mensal", r"mensal|por mes|mes a mes|cada mes|meses"),
        ("taxa_cancelamento", r"cancel"),
        ("receita_por_cliente", r"(por|cada) (um dos )?clientes?|cliente.*(gastou|media)"),
        ("ticket_medio", r"ticket|tique?te medio|por pedido"),
        ("clientes_unicos", r"clientes?|compradores?"),
        ("pedidos_concluidos", r"pedidos?|quantas vendas"),
        ("receita_total", r"receita|fatur|vendas|vendemos"),
    ]
    nome = next((n for n, p in padroes if re.search(p, texto)), None)
    if (
        not nome
        or re.search(
            r"\b(lucro|margem|previsao|produtos?|canais|canal|crescimento|mediana|percentil)\b",
            texto,
        )
        or ("categoria" in texto and not categorias and "todas as categorias" not in texto)
        or any(normalizar(cidade) in texto for cidade in df.cidade.unique())
        or re.search(r"\b(menor|menos|pior|comparar|compare|variacao)\b", texto)
    ):
        return Resposta(
            [],
            "Local",
            aviso="O modo local reconhece as métricas do painel. Experimente uma pergunta sugerida.",
        )
    return Resposta([executar(nome, parametros, df, ativos)], "Local")


def responder(pergunta, df, ativos, chave="", modelo="openrouter/free", historico=()):
    if not chave:
        try:
            return consultar_local(pergunta, df, ativos)
        except ValueError as erro:
            return Resposta([], "Local", aviso=str(erro))
    try:
        return consultar_ia(pergunta, df, ativos, chave, modelo, historico)
    except requests.RequestException:
        return Resposta(
            [],
            "OpenRouter",
            aviso="Não foi possível consultar o OpenRouter. Confira a chave, a conexão e o limite do modelo. Você também pode usar o modo local.",
        )
    except (KeyError, TypeError, IndexError, ValueError, AttributeError):
        return Resposta(
            [],
            "OpenRouter",
            aviso="A chamada não pôde ser validada. Confira o período e a categoria ou reformule a pergunta.",
        )
