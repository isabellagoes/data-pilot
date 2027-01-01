"""Pequenos componentes de apresentação. Os cálculos vivem em metricas.py."""

from base64 import b64encode
from html import escape

import plotly.graph_objects as go
import streamlit as st

import metricas as m

ICONES = {
    "receita": '<circle cx="12" cy="12" r="9"/><path d="M15 8.5h-4a2 2 0 0 0 0 4h2a2 2 0 0 1 0 4H9m3-10v2m0 8v2"/>',
    "sacola": '<path d="M4 7h16l1 13H3L4 7Zm4 3V6a4 4 0 0 1 8 0v4"/>',
    "ticket": '<path d="M5 3l2 1.5L9.5 3 12 4.5 14.5 3 17 4.5 19 3v18l-2-1.5-2.5 1.5-2.5-1.5L9.5 21 7 19.5 5 21V3Zm4 6h6m-6 4h4"/>',
    "pessoas": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20v-2a5 5 0 0 1 5-4h3a5 5 0 0 1 5 4v2m.5-15.5a3.5 3.5 0 0 1 0 7M18 14a5 5 0 0 1 3.5 4v2"/>',
    "chat": '<path d="M3 5.5C3 4 4 3 5.5 3h13C20 3 21 4 21 5.5v10c0 1.5-1 2.5-2.5 2.5H10l-6 3v-3c-.5 0-1-1-1-2.5Z"/><path d="M7 8h10M7 12h6"/>',
    "bot": '<path d="m12 2 2.5 7.5L22 12l-7.5 2.5L12 22l-2.5-7.5L2 12l7.5-2.5L12 2Z"/>',
    "pin": '<path d="M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0Z"/><circle cx="12" cy="10" r="2.6"/>',
    "grafico": '<path d="M3 18 9 11l4 4 8-10m-6 0h6v6"/>',
}


def imagem(svg):
    # SVGs fixos do app. O HTML do Streamlit aceita imagens e remove tags svg soltas.
    svg = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    uri = b64encode(svg.encode()).decode()
    return f'<img alt="" src="data:image/svg+xml;base64,{uri}">'


def icone(nome):
    cores = {"receita": "#ffffff", "sacola": "#13796b", "ticket": "#bc6210", "pessoas": "#4066ca"}
    cor = cores.get(nome, "#6446D9")
    return imagem(
        f'<svg viewBox="0 0 24 24" width="21" height="21" fill="none" '
        f'stroke="{cor}" stroke-width="1.8" stroke-linecap="round" '
        f'stroke-linejoin="round" aria-hidden="true">{ICONES[nome]}</svg>'
    )


def marca():
    logo = imagem("""<svg width="38" height="38" viewBox="0 0 40 40" aria-hidden="true">
        <rect width="40" height="40" rx="12" fill="#6145D9"/>
        <path d="M6.5 17.5 33 7 22.8 33 18 22Z" fill="white"/>
        <path d="M33 7 18 22l-5 5 2-7Z" fill="#B6A7FF"/>
        <path d="M13 27l5-5 1.4 3.2Z" fill="#DAD4FF"/></svg>""")
    st.html(f'<div class="brand">{logo}<span>Data <b>Pilot</b></span></div>')


def indicadores(df):
    cards = [
        ("receita", "Receita total", m.brl(m.receita_total(df)), "Vendas concluídas"),
        (
            "sacola",
            "Pedidos concluídos",
            m.pedidos_concluidos(df),
            f"De {len(df)} pedidos no período",
        ),
        ("ticket", "Ticket médio", m.brl(m.ticket_medio(df)), "Média por pedido concluído"),
        (
            "pessoas",
            "Receita por cliente",
            m.brl(m.receita_por_cliente(df)),
            f"{m.clientes_unicos(df)} clientes únicos",
        ),
    ]
    partes = []
    for nome, rotulo, valor, rodape in cards:
        partes.append(f"""<div class="kpi {nome}">
             <div class="rotulo"><i>{icone(nome)}</i>{rotulo}</div>
             <div class="valor">{valor}</div><div class="rodape">{rodape}</div></div>""")
    st.html('<div class="kpis">' + "".join(partes) + "</div>")


def grafico_mensal(df, filtros):
    serie = m.receita_mensal(df, filtros)
    valores = [float(v) for v in serie.values()]
    meses = [
        m.MESES[mes.month - 1][:3]
        + (f"/{mes.year % 100:02}" if filtros.fim.year != filtros.inicio.year else "")
        for mes in serie
    ]
    pico = max(serie, key=serie.get)
    if serie[pico]:
        legenda = f"Pico em {m.mes_extenso(pico).lower()} · <b>{m.brl(serie[pico])}</b>"
    else:
        legenda = "Sem receita no período selecionado"
    st.html(
        f'<div class="titulo"><i>{icone("grafico")}</i>Receita mensal</div><div class="legenda">{legenda}</div>'
    )
    cor = "#6949DF"
    fig = go.Figure(
        go.Scatter(
            x=meses,
            y=valores,
            mode="lines+markers",
            line={"color": cor, "width": 3, "shape": "linear"},
            marker={
                "color": cor,
                "size": [11 if mes == pico and serie[pico] else 8 for mes in serie],
                "line": {"color": "#FFFFFF", "width": 2},
            },
            fill="tozeroy",
            fillgradient={
                "type": "vertical",
                "colorscale": [[0, "rgba(116,82,235,0.01)"], [1, "rgba(116,82,235,0.24)"]],
            },
            customdata=[[m.mes_extenso(mes), m.brl(v)] for mes, v in serie.items()],
            hovertemplate="%{customdata[0]}<br><b>%{customdata[1]}</b><extra></extra>",
            cliponaxis=False,
        )
    )
    teto = max(valores) or 100
    passo = next(
        (
            x
            for x in [
                1,
                2,
                5,
                10,
                20,
                50,
                100,
                200,
                500,
                1000,
                2000,
                5000,
                10000,
                20000,
                25000,
                50000,
                100000,
                200000,
            ]
            if x * 5 >= teto
        ),
        500000,
    )
    ticks = [i * passo for i in range(6)]
    rotulos = [f"R$ {n // 1000} mil" if n >= 1000 and n % 1000 == 0 else f"R$ {n}" for n in ticks]
    fig.update_layout(
        template="none",
        margin={"l": 0, "r": 16, "b": 4, "t": 10},
        height=252,
        showlegend=False,
        plot_bgcolor="white",
        paper_bgcolor="white",
        font={"family": "Arial, sans-serif", "color": "#646B83", "size": 12},
        xaxis={
            "type": "category",
            "showgrid": False,
            "showline": False,
            "fixedrange": True,
            "automargin": True,
            "ticklabelstandoff": 10,
            "range": [-0.24, len(meses) - 0.76] if len(meses) > 1 else [-0.5, 0.5],
        },
        yaxis={
            "gridcolor": "#E6E8F1",
            "griddash": "dot",
            "fixedrange": True,
            "tickvals": ticks,
            "ticktext": rotulos,
            "zeroline": True,
            "zerolinecolor": "#E6E8F1",
            "ticklabelstandoff": 8,
            "automargin": True,
            "range": [0, 5.08 * passo],
        },
        hoverlabel={"bgcolor": "#292641", "font_color": "#FFFFFF", "bordercolor": "#292641"},
    )
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False, "scrollZoom": False})


def cidades(df):
    ranking = m.top_cidades(df)
    maior = max(ranking.values(), default=0) or 1
    linhas = []
    for i, (cidade, valor) in enumerate(ranking.items(), 1):
        linhas.append(f"""<div class="cidade"><div><span><em>{i:02d}</em>{escape(cidade)}</span>
             <strong>{m.brl(valor)}</strong></div><div class="barra">
             <div style="width:{100 * valor / maior:.2f}%"></div></div></div>""")
    if not ranking:
        linhas.append('<div class="legenda">Sem pedidos concluídos.</div>')
    st.html(f"""<div class="titulo"><i>{icone("pin")}</i>Top 5 cidades</div>
        <div class="legenda">Por receita em vendas concluídas</div>
        <div class="ranking">{"".join(linhas)}</div>""")


def situacao(df):
    taxa = m.taxa_cancelamento(df)
    concluidos = m.pedidos_concluidos(df)
    completo = m.dividir(100 * concluidos, len(df))
    st.html(f"""<div class="status">
        <div class="status-cab"><strong>Situação dos pedidos</strong>
        <span>{len(df)} no total</span></div>
        <div class="status-corpo">
        <div class="status-texto"><span><i></i>Concluídos <b>{concluidos} · {m.percentual(completo)}</b></span>
        <span><i></i>Cancelados <b>{m.cancelados(df)} · {m.percentual(taxa)}</b></span></div>
        <div class="progresso"><div style="width:{completo}%"></div></div></div>
        </div>""")


def bolha(pergunta, resposta):
    html = f'<div class="pergunta"><span>{escape(pergunta)}</span></div>'
    html += f'<div class="resposta"><div class="autor">{icone("bot")}Data Pilot</div>'
    for item in resposta.resultados:
        html += (
            f'<div class="resultado"><strong>{escape(item.texto)}</strong>'
            f'<div class="detalhe">{escape(item.detalhe)}</div>'
            f'<div class="origem"><code>{escape(item.ferramenta)}</code>'
            f"<span>{escape(item.recorte)}</span></div></div>"
        )
    if resposta.explicacao:
        html += f'<div class="detalhe">{escape(resposta.explicacao)}</div>'
    if resposta.aviso:
        html += f'<div class="detalhe">{escape(resposta.aviso)}</div>'
    st.html(html + "</div>")
