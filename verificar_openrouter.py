"""Verificação opcional com uma consulta real. Rode após preencher o .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

import metricas as m
from agente import responder
from ferramentas import executar
from preparar_dados import carregar


def verificar():
    load_dotenv(Path(__file__).with_name(".env"))
    chave = os.getenv("OPENROUTER_API_KEY", "").strip()
    modelo = os.getenv("OPENROUTER_MODEL", "").strip() or "openrouter/free"
    if not chave:
        raise SystemExit("Configure OPENROUTER_API_KEY no .env antes de executar este teste.")
    df = carregar()
    todos = m.Filtros(df.data.min().date(), df.data.max().date())
    pergunta = "Qual foi a receita média por cliente no período inteiro?"
    referencia = executar("receita_por_cliente", {}, df, todos)
    print(f"Consultando {modelo}…")
    resposta = responder(pergunta, df, todos, chave, modelo)
    if resposta.aviso:
        print(resposta.aviso)
    for resultado in resposta.resultados:
        print(resultado.ferramenta, resultado.recorte, resultado.texto, sep="\n")
    if referencia not in resposta.resultados:
        raise SystemExit(
            "A ferramenta ou os filtros escolhidos não coincidem com o resultado esperado."
        )
    print("A ferramenta e o valor coincidem com os do painel.")
    if resposta.explicacao:
        print(resposta.explicacao)
    else:
        print("A explicação adicional não foi exibida.")


if __name__ == "__main__":
    verificar()
