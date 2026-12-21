"""Autenticação local para o protótipo acadêmico. Nenhuma senha padrão."""
import hashlib
import hmac
import json
import re
import secrets
import time
from collections import deque
from dataclasses import dataclass
from threading import RLock

ITERATIONS = 600_000
ID_PATTERN = re.compile(r"[a-z0-9._-]{3,64}")
IDLE_SECONDS = 30 * 60
MAX_SESSION_SECONDS = 8 * 60 * 60

@dataclass(frozen=True)
class Account:
    username: str
    role: str
    password_hash: str

    @property
    def admin(self):
        return self.role == "admin"

    @property
    def fingerprint(self):
        return hashlib.sha256(f"{self.username}:{self.role}:{self.password_hash}".encode()).hexdigest()

def hash_password(password, salt=None):
    salt = secrets.token_bytes(16) if salt is None else salt
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return f"pbkdf2_sha256${ITERATIONS}${salt.hex()}${digest.hex()}"

def parse_hash(encoded):
    if not isinstance(encoded, str):
        raise ValueError("Hash inválido.")
    algorithm, rounds, salt, digest = encoded.split("$")
    if algorithm != "pbkdf2_sha256" or rounds != str(ITERATIONS):
        raise ValueError("Hash inválido.")
    salt, digest = bytes.fromhex(salt), bytes.fromhex(digest)
    if len(salt) != 16 or len(digest) != 32:
        raise ValueError("Hash inválido.")
    return salt, digest

def read_accounts(raw):
    records = json.loads(raw)
    if not isinstance(records, dict) or not records:
        raise ValueError("Configure contas.")
    accounts = {}
    for username, record in records.items():
        if not ID_PATTERN.fullmatch(username) or not isinstance(record, dict):
            raise ValueError("Identificador inválido.")
        role, encoded = record.get("role"), record.get("password_hash")
        if role not in ("user", "admin"):
            raise ValueError("Perfil inválido.")
        parse_hash(encoded)
        accounts[username] = Account(username, role, encoded)
    if not any(a.admin for a in accounts.values()) or not any(not a.admin for a in accounts.values()):
        raise ValueError("Configure pelo menos um usuário e um administrador.")
    return accounts

def authenticate(accounts, username, password):
    username = username.strip().lower()
    account = accounts.get(username)
    if not isinstance(password, str) or len(password) > 256:
        return None
    # Executa a mesma derivação mesmo para identificadores desconhecidos.
    salt, expected = parse_hash(account.password_hash) if account else (b"\0" * 16, b"\0" * 32)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, ITERATIONS)
    return account if hmac.compare_digest(actual, expected) and account else None

def new_session(account, now=None):
    now = time.monotonic() if now is None else now
    return dict(username=account.username, fingerprint=account.fingerprint, started=now, touched=now)

def valid_session(accounts, session, now=None):
    now = time.monotonic() if now is None else now
    if not isinstance(session, dict):
        return None
    account = accounts.get(session.get("username"))
    if account and hmac.compare_digest(account.fingerprint, session.get("fingerprint", "")) and (
        0 <= now - session.get("touched", -1) < IDLE_SECONDS
        and 0 <= now - session.get("started", -1) < MAX_SESSION_SECONDS
    ):
        return account
    return None

class LoginLimiter:
    """Limite por processo, compartilhado entre sessões, não distribuído."""
    def __init__(self):
        self.attempts = deque()
        self.by_account = {}
        self.lock = RLock()

    def allow(self, username, now=None):
        now = time.monotonic() if now is None else now
        with self.lock:
            while self.attempts and now - self.attempts[0] >= 60:
                self.attempts.popleft()
            self.by_account = {k: v for k, v in self.by_account.items() if v and now - v[-1] < 60}
            account_key = username.strip().lower()[:64]
            recent = self.by_account.get(account_key, [])
            recent = [t for t in recent if now - t < 60]
            if len(self.attempts) >= 60 or len(recent) >= 5:
                return False
            self.attempts.append(now)
            self.by_account[account_key] = recent + [now]
            return True
