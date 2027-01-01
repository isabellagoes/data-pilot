"""Interações com Streamlit sem abrir navegador ou usar chaves reais."""

import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app.py"


def html(app):
    return " ".join(parte.proto.body for parte in app.get("html"))


@patch.dict("os.environ", {"OPENROUTER_API_KEY": ""})
class Interface(unittest.TestCase):
    def abrir(self):
        app = AppTest.from_file(str(APP), default_timeout=15).run()
        self.assertFalse(app.exception)
        return app

    def test_filtro_preservado_entre_menus(self):
        app = self.abrir()
        self.assertEqual(len(app.get("plotly_chart")), 1)
        app.selectbox[0].select("Acessórios").run()
        self.assertIn("R$ 2.622,90", html(app))
        app.button(key="Conversa").click().run()
        app.chat_input[0].set_value("Qual a receita média por cliente?").run()
        self.assertIn("R$ 2.622,90", html(app))
        self.assertIn("Modo local", html(app))
        app.selectbox[0].select("Móveis").run()
        self.assertFalse(app.session_state["conversa"])
        self.assertFalse(app.exception)

    def test_periodo_sem_pedidos_e_dia_so_com_cancelamentos(self):
        app = self.abrir()
        dia = date(2025, 1, 1)
        app.date_input[0].set_value((dia, dia)).run()
        self.assertIn("100,00%", html(app))
        self.assertIn("R$ 0,00", html(app))
        app.selectbox[0].select("Acessórios").run()
        self.assertIn("Não há pedidos", app.info[0].value)
        self.assertFalse(app.exception)

    @patch("agente.requests.post")
    def test_chave_ativa_o_fluxo_de_ferramentas(self, post):
        with patch.dict("os.environ", {"OPENROUTER_API_KEY": "teste"}):
            chamada = {
                "type": "function",
                "id": "id_1",
                "function": {"name": "clientes_unicos", "arguments": "{}"},
            }
            post.return_value.json.side_effect = [
                {"choices": [{"message": {"role": "assistant", "tool_calls": [chamada]}}]},
                {
                    "choices": [
                        {"message": {"role": "assistant", "content": "Cada cliente conta uma vez."}}
                    ]
                },
            ]
            app = self.abrir()
            app.button(key="Conversa").click().run()
            app.chat_input[0].set_value("Quantos clientes únicos?").run()
            self.assertIn("94", html(app))
            self.assertIn("Cada cliente conta uma vez.", html(app))
            self.assertEqual(post.call_count, 2)
            app.toggle[0].set_value(False).run()
            self.assertIn("Modo local", html(app))
            self.assertFalse(app.session_state["conversa"])
            self.assertFalse(app.exception)
