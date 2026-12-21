"""Rode localmente; produz somente hashes para guardar como segredo."""
import getpass
import json
from acesso import hash_password, ID_PATTERN

def main():
    accounts = {}
    print("NovaServ AI — criar contas privadas. Não use senhas de outros serviços.")
    for role, default in (("user", "usuario"), ("admin", "admin")):
        while True:
            username = (input(f"Login [{default}]: ").strip() or default).lower()
            if ID_PATTERN.fullmatch(username) and username not in accounts:
                break
            print("Use 3 a 64 letras minúsculas, números, ponto, hífen ou sublinhado; login único.")
        while True:
            password = getpass.getpass(f"Senha de {username} (mínimo 12 caracteres): ")
            confirm = getpass.getpass("Confirme: ")
            if 12 <= len(password) <= 256 and password == confirm:
                break
            print("Senhas diferentes ou tamanho inválido.")
        accounts[username] = {"role": role, "password_hash": hash_password(password)}
    raw = json.dumps(accounts, ensure_ascii=True, separators=(",", ":"))
    print("\nAdicione esta linha ao .streamlit/secrets.toml (não ao Git):")
    print("NOVASERV_ACCOUNTS = '" + raw + "'")
    print("\nNa Vercel, crie a variável NOVASERV_ACCOUNTS com apenas o JSON abaixo:")
    print(raw)
    print("\nMantenha NOVASERV_REAL_ENABLED=false até concluir os testes de autenticação.")
if __name__ == "__main__":
    main()
