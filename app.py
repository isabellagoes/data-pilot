"""Inicie a aplicação na pasta do projeto com streamlit run app.py."""

import os
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

import metricas as m
import visual as ui
from agente import responder
from preparar_dados import LIMPO, ORIGINAL, carregar, preparar

RAIZ = Path(__file__).resolve().parent
load_dotenv(RAIZ / ".env")
CHAVE = os.getenv("OPENROUTER_API_KEY", "").strip()
MODELO = os.getenv("OPENROUTER_MODEL", "").strip() or "openrouter/free"

st.set_page_config(
    page_title="Data Pilot · Vendas", page_icon=":material/flight_takeoff:", layout="wide"
)
st.html(RAIZ / "estilo.css")


@st.cache_data(show_spinner=False)
def ler_base(versao):
    return carregar()


def navegar(pagina):
    st.session_state.pagina = pagina


def nova_conversa():
    st.session_state.conversa = []


def mudar_modo():
    st.session_state.modo_ia = st.session_state.controle_ia
    nova_conversa()


def navegacao():
    with st.container(key="topo"):
        logo, menu, exportar = st.columns([1.4, 3.6, 1.25], vertical_alignment="center")
        with logo:
            ui.marca()
        with menu, st.container(horizontal=True, key="menus", gap="small"):
            for pagina, icone in [("Painel", "grid_view"), ("Conversa", "forum")]:
                ativo = st.session_state.pagina == pagina
                st.button(
                    pagina,
                    type="primary" if ativo else "secondary",
                    key=pagina,
                    icon=f":material/{icone}:",
                    on_click=navegar,
                    args=(pagina,),
                )
        return exportar


def barra_filtros(df):
    inicio, fim = df.data.min().date(), df.data.max().date()
    with st.container(key="filtros"):
        titulo, cat, datas = st.columns([2.55, 1.14, 1.28], vertical_alignment="center")
        titulo.html(
            '<div class="principal" role="heading" aria-level="1">'
            + (
                "Visão geral das vendas"
                if st.session_state.pagina == "Painel"
                else "Converse com os dados"
            )
            + "</div>"
        )
        categoria = cat.selectbox(
            "Categoria",
            [m.TODAS] + sorted(df.categoria.unique()),
            key="categoria",
            icon=":material/category:",
            on_change=nova_conversa,
        )
        periodo = datas.date_input(
            "Período",
            (inicio, fim),
            min_value=inicio,
            max_value=fim,
            format="DD/MM/YYYY",
            key="datas",
            on_change=nova_conversa,
        )
    if len(periodo) != 2:
        st.info("Escolha também a data final para atualizar a consulta.")
        st.stop()
    return m.Filtros(*periodo, categoria)


def painel(dados, filtros):
    ui.indicadores(dados)
    esq, direita = st.columns([1.68, 1], gap="medium")
    with esq.container(key="mensal"):
        ui.grafico_mensal(dados, filtros)
    with direita.container(key="cidades"):
        ui.cidades(dados)
    ui.situacao(dados)


def conversa(df, filtros):
    historico = st.session_state.conversa
    esquerda, direita = st.columns([2.2, 1], gap="medium")
    sugestao = None
    with direita.container(key="sugestoes"):
        st.html('<div class="titulo">Perguntas sugeridas</div>')
        for texto in [
            "Qual foi a receita por cliente?",
            "Qual mês teve maior receita?",
            "Quais cidades mais venderam?",
            "Qual foi a taxa de cancelamento?",
            "Qual foi o ticket médio?",
        ]:
            if st.button(
                texto, icon=":material/arrow_outward:", icon_position="right", width="stretch"
            ):
                sugestao = texto
        usar_ia = bool(CHAVE) and st.toggle(
            "Usar OpenRouter",
            value=st.session_state.modo_ia,
            key="controle_ia",
            on_change=mudar_modo,
        )
        if usar_ia:
            st.caption(
                "O modelo recebe suas perguntas, os filtros e os resultados agregados. Evite enviar dados pessoais."
            )
        else:
            st.caption(
                "O modo local reconhece palavras-chave e usa os cálculos do painel. Configure a chave no .env para usar IA."
            )
    with esquerda.container(key="chat"):
        modo = "OpenRouter" if usar_ia else "Modo local · sem IA"
        col1, col2 = st.columns([3, 1.3], vertical_alignment="center")
        col1.html(f'<div class="modo"><i></i>{modo}</div>')
        col2.button(
            "Limpar conversa",
            icon=":material/delete_outline:",
            type="tertiary",
            on_click=nova_conversa,
            width="stretch",
        )
        area = st.container()
        entrada = st.chat_input("Pergunte sobre as vendas…", max_chars=500)
        pergunta = sugestao or entrada
        if pergunta and pergunta.strip():
            with area, st.spinner("Consultando as métricas…"):
                resposta = responder(
                    pergunta, df, filtros, CHAVE if usar_ia else "", MODELO, historico
                )
                historico.append((pergunta, resposta))
        with area:
            if not historico:
                st.html(f"""<div class="boas-vindas"><i>{ui.icone("chat")}</i>
                    <strong>O que você quer saber sobre as vendas?</strong>
                    <span>Use uma sugestão ou escreva uma pergunta.<br>
                    A consulta respeita a categoria e o período selecionados.</span></div>""")
            for texto, resposta in historico:
                ui.bolha(texto, resposta)


def principal():
    st.session_state.setdefault("modo_ia", bool(CHAVE))
    st.session_state.setdefault("pagina", "Painel")
    st.session_state.setdefault("conversa", [])
    try:
        if not LIMPO.exists() or ORIGINAL.stat().st_mtime_ns > LIMPO.stat().st_mtime_ns:
            preparar()
        df = ler_base(LIMPO.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError) as erro:
        st.error(
            f"Falha ao preparar as vendas. Confira o CSV e rode python preparar_dados.py. {erro}"
        )
        st.stop()
    if df.empty:
        st.warning("A base não contém pedidos.")
        st.stop()
    exportar = navegacao()
    filtros = barra_filtros(df)
    dados = filtros.aplicar(df)
    exportar.download_button(
        "Exportar CSV",
        icon=":material/download:",
        width="stretch",
        data=dados.drop(columns="centavos")
        .to_csv(sep=";", decimal=",", index=False, float_format="%.2f", date_format="%Y-%m-%d")
        .encode("utf-8-sig"),
        file_name="vendas_filtradas.csv",
        mime="text/csv",
        on_click="ignore",
    )
    if dados.empty:
        st.info("Não há pedidos nesse recorte. Ajuste a categoria ou o período.")
    elif st.session_state.pagina == "Painel":
        painel(dados, filtros)
    else:
        conversa(df, filtros)


principal()
