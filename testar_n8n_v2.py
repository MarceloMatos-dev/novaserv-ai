"""Teste independente da triagem NovaServ n8n v2. Não modifica o projeto."""
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import requests

OLD = "/webhook/novaserv-sprint08-chamados"
NEW = "/webhook/novaserv-sprint08-v2-chamados"


def configuracao():
    try:
        import tomllib
        with (Path(__file__).parent / ".streamlit" / "secrets.toml").open("rb") as f:
            secrets = tomllib.load(f)
    except ImportError:
        import toml
        secrets = toml.load(str(Path(__file__).parent / ".streamlit" / "secrets.toml"))
    url = urlsplit(secrets["WEBHOOK_URL"])
    token = secrets["WEBHOOK_TOKEN"]
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.query or url.fragment or url.path not in (OLD, NEW)
            or not isinstance(token, str) or not token.strip()):
        raise ValueError("Confira a URL de produção e o token no arquivo local de secrets.")
    # Preserva exatamente o host configurado e usa exclusivamente o caminho novo.
    return urlunsplit((url.scheme, url.netloc, NEW, "", "")), token


def payload(prioridade, motivo):
    now = datetime.now(timezone.utc)
    return {
        "sistema": "NovaServ AI", "evento": "ABERTURA_CHAMADO", "ambiente": "Sprint08",
        "trace_id": "TRX-" + uuid4().hex[:8].upper(),
        "ticket_id": "INC-" + now.strftime("%Y%m%d") + "-" + uuid4().hex[:6].upper(),
        "batch_id": "BATCH-" + uuid4().hex[:12].upper(),
        "prioridade": prioridade, "motivo": motivo, "mensagem": motivo,
        "timestamp": now.isoformat(),
    }


def enviar(url, token, dados):
    headers = {"X-NovaServ-Token": token} if token else {}
    return requests.post(url, json=dados, headers=headers, timeout=(5, 25),
                         allow_redirects=False)


def recibo_valido(r, dados, destino, status, acao):
    if r.status_code != 200:
        return False
    try:
        d = r.json()
        return (isinstance(d, dict) and d.get("protocolo") == "novaserv-ack-v1"
                and d.get("aceito") is True and d.get("entrega_externa") is False
                and all(d.get(k) == dados[k] for k in ("ticket_id", "trace_id", "batch_id", "prioridade"))
                and d.get("destino") == destino and d.get("status_triagem") == status
                and d.get("acao") == acao and bool(d.get("execucao_id")) and bool(d.get("recebido_em")))
    except (ValueError, TypeError):
        return False


def rejeicao_valida(r):
    if r.status_code != 400:
        return False
    try:
        d = r.json()
        return (isinstance(d, dict) and d.get("protocolo") == "novaserv-ack-v1"
                and d.get("aceito") is False and d.get("erro") == "PAYLOAD_INVALIDO"
                and isinstance(d.get("campos_invalidos"), list)
                and "trace_id" in d["campos_invalidos"]
                and d.get("entrega_externa") is False)
    except (ValueError, TypeError):
        return False


def main():
    try:
        url, token = configuracao()
    except (OSError, ValueError, TypeError, KeyError, ImportError):
        print("ERRO: confira se este arquivo está na pasta do projeto e se .streamlit/secrets.toml está configurado.")
        return 1
    print("NovaServ AI | Teste de integração n8n v2")
    print("4 requisições de teste com dados fictícios. O arquivo secrets.toml não será alterado.")
    print("Nenhuma chamada ao Gemini. Nenhum token será exibido.")
    casos = [
        ("Segurança", payload("ALTA", "Incidente de segurança"),
         "EQUIPE_DE_SEGURANCA", "ESCALONADO_CRITICO", "ATENDIMENTO_PRIORITARIO"),
        ("Suporte", payload("NORMAL", "Consulta fora da base"),
         "EQUIPE_DE_SUPORTE", "ENCAMINHADO_SUPORTE", "ANALISE_MANUAL"),
    ]
    acertos = 0
    try:
        for nome, dados, destino, status, acao in casos:
            r = enviar(url, token, dados)
            ok = recibo_valido(r, dados, destino, status, acao)
            acertos += int(ok)
            print(f"{nome}: {'APROVADO' if ok else 'FALHOU'} | HTTP {r.status_code}")
            if ok:
                print(f"  Trace ID: {dados['trace_id']} | Execução n8n: {r.json()['execucao_id']}")
            if r.status_code in (401, 403, 404):
                print("Interrompido: confira publicação e credencial do webhook novo.")
                return 1
        invalid = payload("NORMAL", "Consulta fora da base")
        invalid["trace_id"] = "INVALIDO"
        r = enviar(url, token, invalid)
        ok = rejeicao_valida(r)
        acertos += int(ok)
        print(f"Entrada inválida: {'APROVADO' if ok else 'FALHOU'} | HTTP {r.status_code}")
        r = enviar(url, None, payload("NORMAL", "Consulta fora da base"))
        ok = r.status_code in (401, 403)
        acertos += int(ok)
        print(f"Sem autenticação: {'APROVADO' if ok else 'FALHOU'} | HTTP {r.status_code}")
    except requests.RequestException as exc:
        print(f"ERRO DE CONEXÃO: {type(exc).__name__}")
        return 1
    print(f"Resultado: {acertos}/4 cenários aprovados.")
    return 0 if acertos == 4 else 1


if __name__ == "__main__":
    raise SystemExit(main())
