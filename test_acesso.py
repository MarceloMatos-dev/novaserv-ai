"""Autenticação, isolamento e autorização sem credenciais reais."""
import json
import tempfile
import unittest
from acesso import Account, authenticate, hash_password, LoginLimiter, new_session, read_accounts, valid_session
from registros import ScopedAudit, Storage
from novaserv import DemoRetriever, Workflow, load_catalog

PASSWORD = "senha-apenas-nos-testes"
def fixture():
    return {"ana": Account("ana", "user", hash_password(PASSWORD, b"a"*16)),
            "bia": Account("bia", "user", hash_password(PASSWORD, b"b"*16)),
            "gestor": Account("gestor", "admin", hash_password(PASSWORD, b"c"*16))}

class AccessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.accounts = fixture()

    def test_valid_and_invalid_accounts(self):
        raw = json.dumps({k:{"role": a.role, "password_hash": a.password_hash} for k,a in self.accounts.items()})
        self.assertEqual(read_accounts(raw), self.accounts)
        self.assertEqual(authenticate(self.accounts, " ANA ", PASSWORD).role, "user")
        self.assertEqual(authenticate(self.accounts, "gestor", PASSWORD).role, "admin")
        self.assertIsNone(authenticate(self.accounts, "gestor", "errada"))
        self.assertIsNone(authenticate(self.accounts, "inexistente", PASSWORD))
        with self.assertRaises(ValueError):
            read_accounts('{"admin":{"role":"admin","password_hash":"abc"}}')

    def test_session_expiry_and_revocation(self):
        session = new_session(self.accounts["ana"], 100)
        self.assertEqual(valid_session(self.accounts, session, 101).username, "ana")
        self.assertIsNone(valid_session(self.accounts, session, 1900))
        self.assertIsNone(valid_session({}, session, 101))
        changed = dict(self.accounts, ana=Account("ana", "admin", self.accounts["ana"].password_hash))
        self.assertIsNone(valid_session(changed, session, 101))

    def test_rate_limit_shared(self):
        limiter = LoginLimiter()
        for _ in range(5):
            self.assertTrue(limiter.allow("ana", 100))
        self.assertFalse(limiter.allow("ANA", 101))
        self.assertTrue(limiter.allow("bia", 101))
        self.assertTrue(limiter.allow("ana", 161))

    def test_shared_permissions_and_modes(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Storage(directory)
            ana = ScopedAudit(store, self.accounts["ana"], "demo")
            bia = ScopedAudit(store, self.accounts["bia"], "demo")
            admin = ScopedAudit(store, self.accounts["gestor"], "demo")
            docs = load_catalog()
            one = Workflow(docs, DemoRetriever(docs), ana).run("Cliquei em phishing")
            two = Workflow(docs, DemoRetriever(docs), bia).run("Como solicitar auxílio-creche?")
            self.assertEqual(len(ana.rows()), 1)
            self.assertEqual(len(bia.rows()), 1)
            self.assertEqual(len(admin.rows()), 2)
            self.assertEqual({r["usuario"] for r in admin.rows()}, {"ana","bia"})
            with self.assertRaises(KeyError):
                ana.get(two["trace_id"])
            with self.assertRaises(PermissionError):
                ana.update_ticket(one["trace_id"], "RESOLVIDO")
            with self.assertRaises(PermissionError):
                ana.csv_bytes()
            with self.assertRaises(PermissionError):
                ana.report("quality")
            with self.assertRaises(PermissionError):
                admin.feedback(one["trace_id"], "UTIL")
            admin.update_ticket(one["trace_id"], "EM_ANALISE")
            self.assertEqual(ana.get(one["trace_id"])["situacao_chamado"], "EM_ANALISE")
            self.assertEqual(ana.events()[-1]["ator"], "gestor")
            self.assertTrue(all(e["usuario"] == "ana" for e in ana.events()))
            ana.feedback(one["trace_id"], "UTIL")
            self.assertEqual(admin.get(one["trace_id"])["feedback"], "UTIL")
            self.assertEqual(ScopedAudit(Storage(directory), self.accounts["gestor"], "real").rows(), [])
            self.assertIn(b"usuario", admin.csv_bytes())
            self.assertTrue(admin.db_bytes())
            self.assertEqual(len(ScopedAudit(Storage(directory), self.accounts["gestor"], "demo").rows()), 2)

if __name__ == "__main__":
    unittest.main(verbosity=2)
