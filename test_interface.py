"""Testes reais de widgets Streamlit, com contas e banco de teste isolados."""
import json
import tempfile
import unittest
from pathlib import Path
import streamlit as st
from streamlit.testing.v1 import AppTest
from acesso import hash_password
from novaserv import Workflow, DemoRetriever, load_catalog
from registros import ScopedAudit, Storage
from acesso import read_accounts

APP = Path(__file__).with_name("app.py")
PASSWORD = "senha-ficticia-so-teste"
ACCOUNTS = json.dumps({name: {"role":role, "password_hash":hash_password(PASSWORD, bytes([i])*16)}
                       for i, (name,role) in enumerate([("usuario","user"),("outro","user"),("admin","admin")],1)})

class InterfaceTests(unittest.TestCase):
    def setUp(self):
        st.cache_resource.clear()
        self.directory = tempfile.TemporaryDirectory()
        self.app = self.new_app()

    def tearDown(self):
        st.cache_resource.clear()
        self.directory.cleanup()

    def new_app(self, real=False, accounts=ACCOUNTS):
        app = AppTest.from_file(str(APP), default_timeout=30)
        app.secrets.update({"NOVASERV_ACCOUNTS":accounts, "NOVASERV_REAL_ENABLED":str(real).lower(),
                            "NOVASERV_DATA_DIR":self.directory.name,
                            "NOVASERV_DATABASE_URL":"", "GEMINI_API_KEY":"test-placeholder",
                            "WEBHOOK_URL":"", "WEBHOOK_TOKEN":""})
        app.run()
        self.clean(app)
        return app

    def clean(self, app=None):
        app = self.app if app is None else app
        self.assertEqual(len(app.exception), 0, [e.message for e in app.exception])

    def click(self, label, app=None):
        app = self.app if app is None else app
        next(b for b in app.button if b.label==label).click().run(timeout=30)
        self.clean(app)

    def login(self, username="admin", app=None, password=PASSWORD):
        app = self.app if app is None else app
        next(i for i in app.text_input if i.label=="Usuário").set_value(username)
        next(i for i in app.text_input if i.label=="Senha").set_value(password)
        self.click("Entrar", app)

    def scope(self, user="admin", mode="demo"):
        return ScopedAudit(Storage(self.directory.name), read_accounts(ACCOUNTS)[user], mode)

    def test_login_wrong_password_and_no_default(self):
        self.assertFalse(any(b.label=="Assistente IA" for b in self.app.button))
        self.login(password="incorreta")
        self.assertTrue(any("inválidos" in e.value for e in self.app.error))
        self.assertNotIn("identity", self.app.session_state)
        empty = self.new_app(accounts="")
        self.assertTrue(next(b for b in empty.button if b.label=="Entrar").disabled)

    def test_user_own_tickets_and_logout(self):
        self.login("usuario")
        self.assertFalse(any(b.label in ("Visão geral","Painel de resultados") for b in self.app.button))
        self.app.chat_input[0].set_value("Cliquei em phishing").run()
        self.clean()
        self.click("Útil")
        self.click("Meus chamados")
        self.assertEqual(next(m for m in self.app.metric if m.label=="Total de chamados").value,"1")
        self.assertFalse(any(b.label in ("Iniciar análise","Salvar situação") for b in self.app.button))
        self.app.session_state.page = "Painel de resultados"
        self.app.run()
        self.clean()
        self.assertEqual(self.app.session_state.page,"Assistente IA")
        self.click("Sair da conta")
        self.assertNotIn("identity", self.app.session_state)
        self.assertNotIn("chat_demo", self.app.session_state)
        self.assertFalse(any(b.label=="Meus chamados" for b in self.app.button))

    def test_two_sessions_admin_updates_user_ticket(self):
        self.login("usuario")
        self.app.chat_input[0].set_value("Como solicitar auxílio-creche?").run()
        self.clean()
        self.click("Meus chamados")
        admin = self.new_app()
        self.login("admin", admin)
        self.click("Chamados", admin)
        self.assertEqual(next(m for m in admin.metric if m.label=="Total de chamados").value,"1")
        self.click("Iniciar análise", admin)
        self.click("Resolver", admin)
        self.app.run()
        self.clean()
        self.assertEqual(next(m for m in self.app.metric if m.label=="Resolvidos").value,"1")
        other = self.new_app()
        self.login("outro", other)
        self.click("Meus chamados", other)
        self.assertEqual(next(m for m in other.metric if m.label=="Total de chamados").value,"0")

    def test_admin_quality_and_guided_examples(self):
        self.login()
        self.click("Férias · recuperação")
        self.assertEqual(self.scope().rows(),[])
        self.click("Consultar exemplo")
        self.assertEqual(len(self.scope().rows()),1)
        self.click("Base de conhecimento")
        next(x for x in self.app.text_input if x.label=="Buscar procedimento, código ou termo").set_value("PROC-RH-001").run()
        self.clean()
        self.assertEqual(len(self.app.expander),1)
        self.click("Painel de resultados")
        self.click("Executar os 7 testes")
        self.assertTrue(any(x.value=="100%" for x in self.app.metric))
        self.click("Executar os 6 testes simulados")
        self.assertTrue(any(x.value=="6/6" for x in self.app.metric))
        self.assertEqual(len(self.scope().rows()),8)

    def test_configured_real_mode_without_network(self):
        app=self.new_app(real=True)
        self.login("admin",app)
        self.click("Painel de resultados",app)
        self.assertFalse(next(b for b in app.button if b.label=="Avaliar recuperação (16 perguntas)").disabled)
        next(r for r in app.radio if r.label=="Ambiente da operação").set_value("Demonstração").run()
        self.clean(app)
        self.assertTrue(next(b for b in app.button if b.label=="Avaliar recuperação (16 perguntas)").disabled)

    def test_receipt_visible_and_searchable(self):
        from test_novaserv import mock_receipt
        app=self.new_app(real=True)
        self.login("admin",app)
        audit=self.scope(mode="real")
        catalog=load_catalog()
        flow=Workflow(catalog,DemoRetriever(catalog),audit,live=True,notify=lambda p:("HTTP_REAL",200,mock_receipt(p)))
        row=flow.run("Recebi phishing")
        self.click("Chamados",app)
        self.assertEqual(next(x for x in app.metric if x.label=="Triagens confirmadas").value,"1")
        next(x for x in app.text_input if x.label=="Buscar ticket, Trace ID ou execução n8n").set_value("42").run()
        self.clean(app)
        self.assertEqual(app.session_state.ticket_select,row["trace_id"])

if __name__=="__main__":
    unittest.main(verbosity=2)
