"""Testes Streamlit isolados de credenciais reais, sem rede externa."""
import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = Path(__file__).with_name("app.py")

class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(APP), default_timeout=30)
        # AppTest.secrets substitui st.secrets inclusive se houver secrets.toml real.
        self.app.secrets.update({
            "GEMINI_API_KEY": "test-placeholder",
            "APP_ACCESS_CODE": "local-test-only",
            "LOCAL_PERSISTENCE": "false",
            "WEBHOOK_URL": "",
            "WEBHOOK_TOKEN": "",
        })
        self.app.run()
        self.clean()

    def tearDown(self):
        for key in ("demo_audit", "real_audit"):
            if key in self.app.session_state:
                self.app.session_state[key].close()

    def clean(self):
        self.assertEqual(len(self.app.exception), 0, [e.message for e in self.app.exception])

    def navigate(self, page):
        self.click(page)

    def click(self, label):
        next(b for b in self.app.button if b.label==label).click().run(timeout=30)
        self.clean()

    def test_chat_navigation_feedback_and_catalog(self):
        self.navigate("Assistente IA")
        self.app.chat_input[0].set_value("Qual o prazo de reembolso de alimentação?").run()
        self.clean()
        self.assertTrue(any(x.value=="Atendimento concluído" for x in self.app.success))
        self.click("Útil")
        self.assertEqual(self.app.session_state.demo_audit.rows()[0]["feedback"],"UTIL")
        self.navigate("Base de conhecimento")
        next(x for x in self.app.text_input if x.label=="Buscar procedimento, código ou termo").set_value("PROC-RH-001").run()
        self.clean()
        self.assertEqual(len(self.app.expander),1)
        self.navigate("Visão geral")
        self.assertEqual(self.app.metric[0].value,"1")
        self.assertEqual(next(x for x in self.app.metric if x.label=="Satisfação").value,"100%")

    def test_real_access_menu_without_network(self):
        self.app.text_input[0].set_value("local-test-only")
        self.click("Habilitar IA real")
        self.assertTrue(self.app.session_state.authorized)
        self.navigate("Painel de resultados")
        self.assertFalse(next(b for b in self.app.button if b.label=="Avaliar recuperação (16 perguntas)").disabled)
        self.click("Sair do modo real")
        self.assertFalse(self.app.session_state.authorized)

    def test_guided_scenarios_require_explicit_submit(self):
        original = len(self.app.session_state.demo_audit.rows())
        for label in ("Férias · recuperação","Phishing · segurança","Auxílio-creche · fora da base"):
            self.navigate("Visão geral")
            self.click(label)
            self.assertEqual(self.app.session_state.page,"Assistente IA")
            self.assertNotEqual(self.app.session_state.example_choice,"Escolher uma pergunta")
            self.assertEqual(len(self.app.session_state.demo_audit.rows()),original)
        self.click("Consultar exemplo")
        self.assertEqual(len(self.app.session_state.demo_audit.rows()),original+1)
        self.assertTrue(self.app.session_state.demo_audit.rows()[-1]["ticket"])

    def test_dark_context(self):
        self.app.context["theme"] = "dark"
        self.app.run()
        self.clean()
        self.navigate("Painel de resultados")
        self.click("Executar os 7 testes")
        self.assertTrue(any(x.value=="100%" for x in self.app.metric))

    def test_kanban_moves_and_audit(self):
        self.navigate("Painel de resultados")
        self.click("Executar os 7 testes")
        self.navigate("Chamados")
        self.assertEqual(sum(b.label=="Iniciar análise" for b in self.app.button),2)
        details = [b for b in self.app.button if b.label=="Ver detalhes"]
        target = details[-1].key.removeprefix("detail_")
        details[-1].click().run()
        self.clean()
        self.assertEqual(self.app.session_state.ticket_select,target)
        self.click("Iniciar análise")
        self.assertEqual(sum(r.get("situacao_chamado")=="EM_ANALISE" for r in self.app.session_state.demo_audit.rows()),1)
        self.click("Resolver")
        self.assertEqual(sum(r.get("situacao_chamado")=="RESOLVIDO" for r in self.app.session_state.demo_audit.rows()),1)
        self.click("Reabrir")
        self.assertEqual(sum(r.get("situacao_chamado")=="ABERTO" for r in self.app.session_state.demo_audit.rows()),2)
        self.assertEqual(sum(e["evento"]=="CHAMADO_ATUALIZADO_LOCAL" for e in self.app.session_state.demo_audit.events()),3)
        self.app.radio[0].set_value("Tabela").run()
        self.clean()
        self.assertGreater(len(self.app.dataframe),0)

    def test_receipt_visible_and_searchable(self):
        from novaserv import Workflow, DemoRetriever, load_catalog
        from test_novaserv import mock_receipt
        self.app.text_input[0].set_value("local-test-only")
        self.click("Habilitar IA real")
        audit = self.app.session_state.real_audit
        catalog = load_catalog()
        flow = Workflow(catalog, DemoRetriever(catalog), audit, live=True,
                        notify=lambda p:("HTTP_REAL",200,mock_receipt(p)))
        row = flow.run("Recebi phishing")
        self.navigate("Chamados")
        self.assertEqual(next(x for x in self.app.metric if x.label=="Triagens confirmadas").value,"1")
        self.assertTrue(any("Triagem confirmada" in x.value for x in self.app.success))
        next(x for x in self.app.text_input if x.label=="Buscar ticket, Trace ID ou execução n8n").set_value("42").run()
        self.clean()
        self.assertEqual(self.app.session_state.ticket_select,row["trace_id"])
        self.navigate("Painel de resultados")
        self.assertTrue(any("Recibo n8n validado" in x.value for x in self.app.markdown))
    def test_quality_resilience_ticket_and_reset(self):
        self.navigate("Painel de resultados")
        self.click("Executar os 7 testes")
        self.assertTrue(any(x.value=="100%" for x in self.app.metric))
        self.click("Executar os 6 testes simulados")
        self.assertTrue(any(x.value=="6/6" for x in self.app.metric))
        self.navigate("Chamados")
        next(x for x in self.app.selectbox if x.label=="Atualizar situação local").set_value("EM_ANALISE")
        self.click("Salvar situação")
        self.assertEqual(sum(r.get("situacao_chamado")=="EM_ANALISE" for r in self.app.session_state.demo_audit.rows()),1)
        next(x for x in self.app.selectbox if x.label=="Prioridade").set_value("ALTA").run()
        self.clean()
        self.assertEqual(len(next(x for x in self.app.selectbox if x.label=="Selecionar chamado").options),1)
        self.navigate("Painel de resultados")
        next(x for x in self.app.checkbox if x.label=="Entendo e desejo começar um novo lote").check().run()
        self.click("Iniciar novo lote")
        self.assertEqual(self.app.session_state.demo_audit.rows(),[])
        self.assertEqual(self.app.session_state.demo_audit.report("quality"),[])

if __name__=="__main__":
    unittest.main(verbosity=2)
