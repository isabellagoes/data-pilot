import json
import unittest
from datetime import date
from unittest.mock import Mock, patch

import requests

import metricas as m
from agente import responder
from ferramentas import DESCRICOES, executar, ferramentas
from preparar_dados import carregar

ANO = m.Filtros(date(2025, 1, 1), date(2025, 12, 31))


def mensagem(texto=None, chamadas=None):
    simulado = Mock()
    msg = {"role": "assistant", "content": texto}
    if chamadas:
        msg["tool_calls"] = [
            {
                "id": f"id_{i}",
                "type": "function",
                "function": {"name": nome, "arguments": json.dumps(argumentos)},
            }
            for i, (nome, argumentos) in enumerate(chamadas)
        ]
    simulado.json.return_value = {"choices": [{"message": msg}]}
    return simulado


class Ferramentas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = carregar()

    def test_catalogo_e_execucao(self):
        catalogo = ferramentas(self.df.categoria.unique())
        self.assertEqual({t["function"]["name"] for t in catalogo}, set(DESCRICOES))
        for nome in DESCRICOES:
            with self.subTest(nome=nome):
                self.assertTrue(executar(nome, {}, self.df, ANO).texto)

    def test_mesma_metrica_em_todas_as_categorias(self):
        for categoria in self.df.categoria.unique():
            ativos = m.Filtros(ANO.inicio, ANO.fim, categoria)
            dados = ativos.aplicar(self.df)
            for nome, calculo, formato in [
                ("receita_total", m.receita_total, m.brl),
                ("ticket_medio", m.ticket_medio, m.brl),
                ("receita_por_cliente", m.receita_por_cliente, m.brl),
                ("clientes_unicos", m.clientes_unicos, str),
                ("pedidos_concluidos", m.pedidos_concluidos, str),
                ("taxa_cancelamento", m.taxa_cancelamento, m.percentual),
            ]:
                with self.subTest(categoria=categoria, nome=nome):
                    r = executar(nome, {}, self.df, ativos)
                    self.assertIn(formato(calculo(dados)), r.texto)

    def test_argumentos_fora_do_escopo(self):
        ativos = m.Filtros(ANO.inicio, ANO.fim, "Móveis")
        for params in [
            {"categoria": "Acessórios"},
            {"inicio": "2024-12-01"},
            {"inicio": "2025-10-01", "fim": "2025-09-30"},
            {"fim": "2025-01-32"},
            {"consulta": "total"},
            {"inicio": 30},
        ]:
            with self.subTest(params=params), self.assertRaises(ValueError):
                executar("receita_total", params, self.df, ativos)

    @patch("agente.requests.post")
    def test_modo_local_sem_rede(self, post):
        perguntas = {
            "qual a receita média por cliente?": "6.951,24",
            "Qual foi o ticket médio?": "2.214,97",
            "Qual mês teve maior receita?": "85.634,82",
            "Qual o faturamento de acessorios em março?": "13.639,51",
            "Qual foi a taxa de cancelamento?": "41,00%",
            "Quais cidades mais venderam?": "Porto Alegre",
        }
        for texto, alvo in perguntas.items():
            item = responder(texto, self.df, ANO).resultados[0]
            self.assertIn(alvo, item.texto + item.detalhe)
        self.assertFalse(responder("E o lucro?", self.df, ANO).resultados)
        self.assertFalse(responder("Receita em 2024?", self.df, ANO).resultados)
        post.assert_not_called()

    @patch("agente.requests.post")
    def test_fluxo_com_duas_ferramentas(self, post):
        post.side_effect = [
            mensagem(chamadas=[("receita_por_cliente", {}), ("ticket_medio", {})]),
            mensagem("Um cliente pode ter feito mais de um pedido."),
        ]
        r = responder("Compare a receita por cliente e o ticket médio.", self.df, ANO, "teste")
        self.assertEqual(r.origem, "OpenRouter")
        self.assertIn("6.951,24", r.resultados[0].texto)
        self.assertIn("2.214,97", r.resultados[1].texto)
        self.assertIn("pedido", r.explicacao)
        self.assertEqual(post.call_count, 2)
        payload = post.call_args.kwargs["json"]
        self.assertEqual(payload["model"], "openrouter/free")
        self.assertEqual(payload["tool_choice"], "auto")
        self.assertEqual(len(payload["tools"]), len(DESCRICOES))
        self.assertEqual(
            [x["tool_call_id"] for x in payload["messages"] if x["role"] == "tool"],
            ["id_0", "id_1"],
        )
        self.assertNotIn("PED-0001", json.dumps(payload))

    @patch("agente.requests.post")
    def test_ia_com_parametros_e_numero_inventado(self, post):
        argumentos = {"categoria": "Acessórios", "inicio": "2025-03-01", "fim": "2025-03-31"}
        post.side_effect = [
            mensagem(chamadas=[("receita_total", argumentos)]),
            mensagem("Você faturou R$ 999,00."),
        ]
        r = responder("Receita de Acessórios em março?", self.df, ANO, "teste")
        self.assertIn("13.639,51", r.resultados[0].texto)
        self.assertEqual(r.explicacao, "")

    @patch("agente.requests.post")
    def test_sem_chamada_ou_ferramenta_desconhecida(self, post):
        post.side_effect = [
            mensagem("Receita de 80 milhões."),
            mensagem(chamadas=[("inexistente", {})]),
        ]
        for _ in range(2):
            r = responder("Receita?", self.df, ANO, "teste")
            self.assertFalse(r.resultados)
            self.assertTrue(r.aviso)
            self.assertNotIn("milhões", r.aviso)

    @patch("agente.requests.post")
    def test_limite_e_timeout(self, post):
        post.side_effect = [
            requests.Timeout(),
            mensagem(chamadas=[("receita_total", {})]),
            requests.Timeout(),
        ]
        self.assertFalse(responder("Receita?", self.df, ANO, "teste").resultados)
        r = responder("Receita?", self.df, ANO, "teste")
        self.assertIn("653.416,96", r.resultados[0].texto)
        self.assertTrue(r.aviso)
        post.side_effect = [mensagem(chamadas=[("receita_total", {})]) for _ in range(3)]
        self.assertFalse(responder("Receita?", self.df, ANO, "teste").resultados)
