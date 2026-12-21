"""Registros compartilhados por perfil. SQLite local ou PostgreSQL opcional."""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from novaserv import Audit, FEEDBACK_VALUES, TICKET_STATES, utc

class Storage:
    def __init__(self, directory, database_url=""):
        self.database_url = database_url
        self.directory = Path(directory)
        if self.database_url:
            if not self.database_url.startswith(("postgresql://", "postgres://")):
                raise ValueError("DATABASE_URL precisa ser PostgreSQL.")
            import psycopg
            self.psycopg = psycopg
            options = psycopg.conninfo.conninfo_to_dict(self.database_url)
            self.sslmode = options.get("sslmode", "require")
            if self.sslmode not in ("require", "verify-ca", "verify-full"):
                raise ValueError("O PostgreSQL remoto requer TLS.")
        else:
            self.directory.mkdir(parents=True, exist_ok=True)
        with self.connection(write=True) as conn:
            self.execute(conn, """CREATE TABLE IF NOT EXISTS ns25_records (
                mode TEXT NOT NULL, trace_id TEXT NOT NULL, owner TEXT NOT NULL,
                created TEXT NOT NULL, registro TEXT NOT NULL,
                PRIMARY KEY(mode, trace_id))""")
            id_type = "BIGSERIAL PRIMARY KEY" if self.database_url else "INTEGER PRIMARY KEY"
            self.execute(conn, f"""CREATE TABLE IF NOT EXISTS ns25_events (
                id {id_type}, mode TEXT NOT NULL, trace_id TEXT NOT NULL,
                owner TEXT NOT NULL, evento TEXT NOT NULL)""")
            self.execute(conn, """CREATE TABLE IF NOT EXISTS ns25_reports (
                mode TEXT NOT NULL, name TEXT NOT NULL, result TEXT NOT NULL,
                PRIMARY KEY(mode, name))""")
            self.execute(conn, "CREATE INDEX IF NOT EXISTS ns25_records_owner ON ns25_records(mode,owner,created)")
            self.execute(conn, "CREATE INDEX IF NOT EXISTS ns25_events_owner ON ns25_events(mode,owner,id)")

    @contextmanager
    def connection(self, write=False):
        conn = self.psycopg.connect(self.database_url, connect_timeout=8, sslmode=self.sslmode) if self.database_url else sqlite3.connect(self.directory / "novaserv_v25.db", timeout=15)
        try:
            if write and not self.database_url:
                conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def execute(self, conn, sql, args=()):
        return conn.execute(sql.replace("?", "%s") if self.database_url else sql, args)

    @property
    def description(self):
        return "PostgreSQL compartilhado" if self.database_url else "SQLite compartilhado nesta instância"

class ScopedAudit(Audit):
    """Uma visão autorizada, não uma conexão global com papel mutável."""
    def __init__(self, store, account, mode):
        if mode not in ("demo", "real"):
            raise ValueError("Modo inválido")
        self.store, self.account, self.mode = store, account, mode
        self.batch = "BATCH-OPERACAO-" + mode.upper()
        self.path = None

    def _admin(self):
        if not self.account.admin:
            raise PermissionError("Operação exclusiva do administrador.")

    def _where(self):
        return ("mode=?", (self.mode,)) if self.account.admin else ("mode=? AND owner=?", (self.mode, self.account.username))

    def _dump(self, data):
        return json.dumps(data, ensure_ascii=False)

    def _event(self, conn, trace_id, evento, owner, **data):
        row = dict(timestamp=utc(), batch_id=self.batch, trace_id=trace_id, evento=evento,
                   usuario=owner, ator=self.account.username, **data)
        self.store.execute(conn, "INSERT INTO ns25_events(mode,trace_id,owner,evento) VALUES (?,?,?,?)",
                           (self.mode, trace_id, owner, self._dump(row)))

    def event(self, trace_id, evento, **data):
        with self.store.connection(write=True) as conn:
            self._event(conn, trace_id, evento, self.account.username, **data)

    def save(self, row):
        row["usuario"] = self.account.username
        row["perfil"] = self.account.role
        with self.store.connection(write=True) as conn:
            self.store.execute(conn, "INSERT INTO ns25_records(mode,trace_id,owner,created,registro) VALUES (?,?,?,?,?)",
                               (self.mode, row["trace_id"], self.account.username, row["timestamp"], self._dump(row)))

    def rows(self):
        where, args = self._where()
        with self.store.connection() as conn:
            return [json.loads(r[0]) for r in self.store.execute(conn, "SELECT registro FROM ns25_records WHERE "+where+" ORDER BY created,trace_id", args)]

    def events(self):
        where, args = self._where()
        with self.store.connection() as conn:
            return [json.loads(r[0]) for r in self.store.execute(conn, "SELECT evento FROM ns25_events WHERE "+where+" ORDER BY id", args)]

    def _get(self, conn, trace_id, lock=False):
        where, args = self._where()
        suffix = " FOR UPDATE" if lock and self.store.database_url else ""
        row = self.store.execute(conn, "SELECT registro FROM ns25_records WHERE "+where+" AND trace_id=?"+suffix,
                                 (*args, trace_id)).fetchone()
        if row is None:
            raise KeyError("Atendimento não encontrado ou não autorizado")
        return json.loads(row[0])

    def get(self, trace_id):
        with self.store.connection() as conn:
            return self._get(conn, trace_id)

    def _update_row(self, conn, row):
        self.store.execute(conn, "UPDATE ns25_records SET registro=? WHERE mode=? AND trace_id=?",
                           (self._dump(row), self.mode, row["trace_id"]))

    def update_ticket(self, trace_id, status):
        self._admin()
        if status not in TICKET_STATES:
            raise ValueError("Situação inválida")
        with self.store.connection(write=True) as conn:
            row = self._get(conn, trace_id, lock=True)
            if not row.get("ticket"):
                raise ValueError("Atendimento sem chamado")
            old = row.get("situacao_chamado") or "ABERTO"
            if old != status:
                row.update(situacao_chamado=status, atualizado_em=utc())
                self._update_row(conn, row)
                self._event(conn, trace_id, "CHAMADO_ATUALIZADO_LOCAL", row["usuario"],
                            ticket=row["ticket"], anterior=old, atual=status)
            return row

    def feedback(self, trace_id, value):
        if value not in FEEDBACK_VALUES:
            raise ValueError("Feedback inválido")
        with self.store.connection(write=True) as conn:
            row = self._get(conn, trace_id, lock=True)
            if row["usuario"] != self.account.username:
                raise PermissionError("Feedback exclusivo do solicitante.")
            old = row.get("feedback")
            if old != value:
                row["feedback"] = value
                self._update_row(conn, row)
                self._event(conn, trace_id, "FEEDBACK", row["usuario"], anterior=old, valor=value)
            return row

    def report(self, name):
        self._admin()
        with self.store.connection() as conn:
            row = self.store.execute(conn, "SELECT result FROM ns25_reports WHERE mode=? AND name=?", (self.mode, name)).fetchone()
            return json.loads(row[0]) if row else []

    def save_report(self, name, results):
        self._admin()
        if name not in ("quality", "resilience", "retrieval"):
            raise ValueError("Relatório inválido")
        with self.store.connection(write=True) as conn:
            self.store.execute(conn, "INSERT INTO ns25_reports(mode,name,result) VALUES (?,?,?) ON CONFLICT(mode,name) DO UPDATE SET result=excluded.result",
                               (self.mode, name, self._dump(results)))

    def csv_bytes(self):
        self._admin()
        return super().csv_bytes()

    def jsonl_bytes(self):
        self._admin()
        return super().jsonl_bytes()

    def db_bytes(self):
        self._admin()
        return super().db_bytes()

    def bundle(self, catalog, quality, resilience):
        self._admin()
        return super().bundle(catalog, quality, resilience)

    def close(self):
        # Cada operação fecha a própria conexão.
        pass

    def begin_batch(self):
        raise PermissionError("A operação compartilhada não pode ser reiniciada por sessão.")

    def batches(self):
        return [self.batch]

    def select_batch(self, batch):
        if batch != self.batch:
            raise ValueError("Lote indisponível")
