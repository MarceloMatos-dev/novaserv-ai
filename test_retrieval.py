"""Testes determinísticos da política híbrida; não baixam modelo nem consomem APIs."""
import unittest
from recuperacao import decide, identify_intent, evaluate_retrieval, RETRIEVAL_CASES
from novaserv import load_catalog, Workflow, Audit, AUTO, OUTSIDE, THRESHOLD

class RetrievalTests(unittest.TestCase):
    def setUp(self):
        self.docs = {d["doc_id"]: d for d in load_catalog()}
        self.rh = self.docs["PROC-RH-004"]
        self.ti = self.docs["PROC-TI-002"]
        self.short = "Com quanto tempo de antecedência devo solicitar minhas férias?"
        self.original = [(self.ti,.45),(self.rh,.41)]

    def test_semantic_above_cut_unchanged(self):
        d,s,m=decide(self.short,lambda q:[(self.rh,.63),(self.ti,.4)],THRESHOLD)
        self.assertEqual((d,s,m["metodo_recuperacao"]),(self.rh,.63,"VETORIAL"))

    def test_short_question_expansion(self):
        def rank(q):
            return self.original if q==self.short else [(self.rh,.62),(self.ti,.43)]
        doc,s,m=decide(self.short,rank,THRESHOLD)
        self.assertEqual((doc,s,m["metodo_recuperacao"]),(self.rh,.62,"EXPANSAO_SEMANTICA"))
        self.assertEqual(m["score_original"],.45)
        self.assertEqual(m["score_expansao"],.62)

    def test_lexical_rescue_preserves_actual_score(self):
        doc,s,m=decide(self.short,lambda q:self.original,THRESHOLD)
        self.assertEqual((doc,s,m["metodo_recuperacao"]),(self.rh,.41,"REGRA_DOMINIO"))
        self.assertLess(s,THRESHOLD)

    def test_expansion_requires_matching_top_one(self):
        def rank(q):
            return self.original if q==self.short else [(self.ti,.8),(self.rh,.65)]
        self.assertEqual(decide(self.short,rank,THRESHOLD)[2]["metodo_recuperacao"],"REGRA_DOMINIO")

    def test_out_of_scope(self):
        for q in ["Como solicitar auxílio-creche?", "Quantos dias de férias tenho direito?", "Qual a data das férias escolares?", "Como pedir licença maternidade?"]:
            self.assertIsNone(identify_intent(q))
            d,s,m=decide(q,lambda q:self.original,THRESHOLD)
            self.assertIsNone(d)
            self.assertEqual(m["metodo_recuperacao"],"SEM_BASE")

    def test_ambiguous_requests_not_rescued(self):
        self.assertIsNone(identify_intent("Como recuperar acesso VPN e solicitar férias?"))

    def test_insufficient_matches(self):
        self.assertIsNone(identify_intent("Férias?"))
        self.assertIsNone(identify_intent("Qual o prazo?"))

    def test_workflow_records_real_diagnostic(self):
        outer=self
        class Retriever:
            def search(self,q):
                return decide(q,lambda q:outer.original,THRESHOLD)
        a=Audit()
        try:
            wf=Workflow(list(self.docs.values()), Retriever(), a, live=True,
                        generate=lambda q,d: "PROC-RH-004: 30 dias corridos.")
            row=wf.run(self.short)
            self.assertEqual(row["status"],AUTO)
            self.assertEqual(row["score"],.41)
            self.assertEqual(row["metodo_recuperacao"],"REGRA_DOMINIO")
            self.assertTrue(any(e.get("metodo_recuperacao")=="REGRA_DOMINIO" for e in a.events()))
        finally:
            a.close()

    def test_evaluation_comparison_mock(self):
        outer=self
        class Retriever:
            def search(self,q):
                expected=next(e for _,question,e in RETRIEVAL_CASES if q==question)
                rank=[(outer.docs[expected],.65)] if expected else [(outer.ti,.3)]
                return decide(q,lambda q:rank,THRESHOLD)
        rows=evaluate_retrieval(Retriever(),THRESHOLD)
        self.assertEqual(len(rows),16)
        self.assertTrue(all(r["original_ok"] and r["hibrido_ok"] for r in rows))
        self.assertEqual(len({r["cenario"] for r in rows}),16)

if __name__=="__main__":
    unittest.main(verbosity=2)
