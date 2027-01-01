import unittest
from datetime import date
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

import metricas as m
from preparar_dados import LIMPO, ORIGINAL, carregar, limpar, preparar

ANO = m.Filtros(date(2025, 1, 1), date(2025, 12, 31))


class Limpeza(unittest.TestCase):
    def setUp(self):
        self.bruto = pd.read_csv(ORIGINAL, nrows=4)

    def test_status_datas_e_duplicados(self):
        extra = self.bruto.iloc[[0]].assign(status="  Concluído ")
        dados = limpar(pd.concat([self.bruto, extra]))
        self.assertEqual(len(dados), 4)
        self.assertEqual(set(dados.status), {"concluido", "cancelado"})
        self.assertEqual(dados.iloc[0].data, pd.Timestamp("2025-07-05"))
        self.assertEqual(dados.iloc[1].receita, 2763.90)
        self.assertEqual(dados.iloc[2].receita, 0)

    def test_id_conflitante(self):
        extra = self.bruto.iloc[[0]].assign(quantidade=4)
        with self.assertRaisesRegex(ValueError, "pedido_id"):
            limpar(pd.concat([self.bruto, extra]))

    def test_entradas_invalidas(self):
        for campo, valor in [
            ("data", "2025-02-31"),
            ("quantidade", 0),
            ("status", "pendente"),
            ("preco_unitario", 1.234),
            ("cliente_id", " "),
        ]:
            with self.subTest(campo=campo), self.assertRaises(ValueError):
                limpar(self.bruto.assign(**{campo: valor}))

    def test_csv_reproduzivel(self):
        with TemporaryDirectory() as pasta:
            destino = Path(pasta, "vendas.csv")
            self.assertEqual(preparar(ORIGINAL, destino), 500)
            self.assertEqual(destino.read_bytes(), LIMPO.read_bytes())
            self.assertIn(";369,70;concluido;369,70", destino.read_text(encoding="utf-8-sig"))
            self.assertEqual(carregar(destino).iloc[0].centavos, 36970)


class Metricas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = carregar()

    def test_totais_do_csv_original(self):
        self.assertEqual(m.pedidos_concluidos(self.df), 295)
        self.assertEqual(m.cancelados(self.df), 205)
        self.assertEqual(m.taxa_cancelamento(self.df), Decimal("41.00"))
        self.assertEqual(m.receita_total(self.df), Decimal("653416.96"))
        self.assertEqual(m.clientes_unicos(self.df), 94)
        self.assertEqual(m.ticket_medio(self.df), Decimal("2214.97"))
        self.assertEqual(m.receita_por_cliente(self.df), Decimal("6951.24"))

    def test_mensal_e_cidades(self):
        serie = m.receita_mensal(self.df, ANO)
        self.assertEqual(len(serie), 12)
        self.assertEqual(sum(serie.values()), m.receita_total(self.df))
        self.assertEqual(max(serie.values()), Decimal("85634.82"))
        self.assertEqual(max(serie, key=serie.get).month, 12)
        ranking = m.top_cidades(self.df)
        self.assertEqual(len(ranking), 5)
        self.assertEqual(next(iter(ranking.items())), ("Porto Alegre", Decimal("74048.64")))

    def test_filtro_inclusivo(self):
        filtros = m.Filtros(date(2025, 3, 1), date(2025, 3, 31), "Acessórios")
        dados = filtros.aplicar(self.df)
        self.assertEqual(m.receita_total(dados), Decimal("13639.51"))
        self.assertEqual(m.pedidos_concluidos(dados), 7)
        dia = date(2025, 1, 1)
        self.assertEqual(len(m.Filtros(dia, dia).aplicar(self.df)), 1)

    def test_periodo_sem_vendas(self):
        df = self.df.loc[self.df.status.eq("cancelado")]
        self.assertEqual(m.receita_total(df), 0)
        self.assertIsNone(m.ticket_medio(df))
        self.assertIsNone(m.receita_por_cliente(df))
        self.assertEqual(m.taxa_cancelamento(df), 100)
        self.assertEqual(m.top_cidades(df), {})
        self.assertTrue(all(v == 0 for v in m.receita_mensal(df, ANO).values()))
        self.assertIsNone(m.taxa_cancelamento(df.iloc[:0]))

    def test_cancelado_nao_soma_nem_com_valor_bruto(self):
        df = self.df.copy()
        df.loc[df.status.eq("cancelado"), "centavos"] = 99999
        self.assertEqual(m.receita_total(df), Decimal("653416.96"))
        self.assertEqual(m.top_cidades(df), m.top_cidades(self.df))
