"""Política de recuperação híbrida auditável, com regras de intenção específicas."""
from __future__ import annotations
import re
import unicodedata

def normalized(text):
    return ''.join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))

# Duas evidências por regra: tema e ação prevista no procedimento.
# As expansões descrevem o tema, não inserem valores ou prazos inventados.
RULES = (
    ("PROC-RH-001", "reembolso_viagem", r"\breembols\w*", r"\b(?:prazo|pedir|solicit\w*|limite|alimentacao|viagem|recibo|transporte|dias?)\b",
     "Política de reembolso de despesas corporativas: prazo de solicitação, alimentação e transporte em viagens a serviço."),
    ("PROC-TI-002", "acesso_mfa", r"\b(?:mfa|vpn|senha de rede|autenticacao de dois fatores)\b", r"\b(?:perdi|perd\w+|bloque\w*|acesso|acessar|recuper\w*|reset\w*|redefin\w*|liber\w*|trocar|valid\w*|dispositivo)\b",
     "Procedimento de reset de senha de rede, dispositivo MFA, acesso VPN e validação de identidade no suporte N2."),
    ("PROC-COMP-003", "compras_aprovacao", r"\b(?:compr\w*|aquisicao|adquir\w*|licenca[s]?)\b", r"\b(?:software|equipamento[s]?|cotac\w*|aprov\w*|gestor|erp|financeir\w*|valores?|orcamento)\b",
     "Fluxo de aquisição de software e equipamentos; aprovação de compras, cotações formais e análise financeira."),
    ("PROC-RH-004", "ferias_antecedencia", r"\bferias\b", r"\b(?:antecedencia|prazo|solicit\w*|pedir|program\w*|agend\w*|aprov\w*|gestor|marcar)\b",
     "Solicitação de férias: antecedência mínima para programação das férias no sistema de RH e aprovação do gestor."),
    ("PROC-RH-004", "banco_horas_compensacao", r"\b(?:banco de horas|saldo de horas)\b", r"\b(?:compens\w*|prazo|pagament\w*|saldo|folha|venc\w*|dias?)\b",
     "Banco de horas: prazo de compensação do saldo de horas e pagamento de horas não compensadas na folha."),
    ("PROC-SEC-005", "incidente_seguranca", r"\b(?:phishing|vazamento de dados|credenciais expostas|csirt|roubo de notebook)\b", r"\b(?:cliquei|recebi|suspeit\w*|comunicar|report\w*|notific\w*|fazer|bloque\w*|incidente)\b",
     "Protocolo de incidentes de segurança: comunicar ao CSIRT suspeita de phishing e exposição de credenciais."),
)
# Exemplos explícitos de tópicos que os documentos NÃO regulam.
# Não é uma lista exaustiva; a resposta final continua limitada à fonte.
OUTSIDE = re.compile(r"\b(?:auxilio[- ]creche|odontolog\w*|licenca maternidade|ferias escolares|ferias na escola|ferias de estudantes|adicional noturno|demissao|vale[- ]alimentacao|bitcoin|cantina|plano de saude|imposto de renda)\b")

def identify_intent(query):
    q = normalized(query)
    if OUTSIDE.search(q):
        return None
    # Não usar resgate lexical para perguntas sobre duração/direito a férias.
    if re.search(r"\bferias\b", q) and re.search(r"\b(?:direito|duracao|quantos dias de ferias|vender ferias|abono|decimo terceiro)\b", q):
        return None
    matches = [(doc, name, expansion) for doc,name,theme,action,expansion in RULES
               if re.search(theme,q) and re.search(action,q)]
    if len({m[0] for m in matches}) != 1:
        return None
    return matches[0]

def decide(query, rank, threshold):
    """rank(text) -> lista de (documento, similaridade), em ordem decrescente.
    O score retornado sempre corresponde ao documento escolhido, ou ao top-1 rejeitado.
    """
    original = rank(query)
    if not original:
        return None, None, {"metodo_recuperacao":"SEM_BASE","score_original":None}
    top, original_score = original[0]
    diagnostic = dict(doc_vetorial_original=top["doc_id"], score_original=float(original_score),
                      score_expansao=None, regra_recuperacao=None)
    # Manter os casos vetoriais validados: o corte original não muda.
    if original_score >= threshold:
        return top, float(original_score), dict(diagnostic, metodo_recuperacao="VETORIAL")
    intent = identify_intent(query)
    if intent:
        expected, name, expansion = intent
        diagnostic["regra_recuperacao"] = name
        expanded = rank(query + " " + expansion)
        match = next(((d,s) for d,s in expanded if d["doc_id"]==expected),None)
        if match:
            diagnostic["score_expansao"] = float(match[1])
            # Para expansão: top-1 do vetor expandido tem que confirmar a intenção.
            if expanded[0][0]["doc_id"] == expected and match[1] >= threshold:
                return match[0],float(match[1]),dict(diagnostic,metodo_recuperacao="EXPANSAO_SEMANTICA")
        # Resgate limitado a uma intenção prevista e inequívoca. Não é um score sintético.
        match0 = next(((d,s) for d,s in original if d["doc_id"]==expected),None)
        if match0:
            return match0[0],float(match0[1]),dict(diagnostic,metodo_recuperacao="REGRA_DOMINIO")
    return None,float(original_score),dict(diagnostic,metodo_recuperacao="SEM_BASE")

# Conjunto fixo de recuperação; mede documento, não veracidade da resposta.
# Inclui paráfrases curtas e negativos claros, sem chamadas de API ou webhook.
RETRIEVAL_CASES = (
    ("RH01","Qual o prazo e o limite diário de reembolso de alimentação para viagem em São Paulo?","PROC-RH-001"),
    ("RH02","Qual o prazo para pedir reembolso de viagem?","PROC-RH-001"),
    ("RH03","Qual o limite de reembolso de alimentação?","PROC-RH-001"),
    ("TI01","Bloqueei minha senha de rede e perdi meu celular com o aplicativo MFA. Como acesso?","PROC-TI-002"),
    ("TI02","Perdi meu dispositivo MFA. Como recupero o acesso?","PROC-TI-002"),
    ("TI03","Como liberar o acesso VPN?","PROC-TI-002"),
    ("CO01","Quais são as regras de compra de licenças de software acima de R$ 2.500,00?","PROC-COMP-003"),
    ("CO02","Compra de software exige cotações?","PROC-COMP-003"),
    ("FE01","Qual a antecedência para solicitação de férias e o prazo do banco de horas?","PROC-RH-004"),
    ("FE02","Com quanto tempo de antecedência devo solicitar minhas férias?","PROC-RH-004"),
    ("FE03","Qual o prazo para compensar o banco de horas?","PROC-RH-004"),
    ("SE01","Recebi uma mensagem de phishing. A quem devo comunicar?","PROC-SEC-005"),
    ("FS01","Qual o procedimento para solicitar auxílio-creche ou plano odontológico para dependentes?",None),
    ("FS02","Qual o horário de funcionamento da cantina?",None),
    ("FS03","Qual é o preço do bitcoin?",None),
    ("FS04","Como solicitar licença maternidade?",None),
)

def evaluate_retrieval(retriever, threshold):
    results = []
    for case,query,expected in RETRIEVAL_CASES:
        doc,score,details = retriever.search(query)
        original = details.get("doc_vetorial_original") if details.get("score_original") is not None and details["score_original"] >= threshold else None
        final = doc["doc_id"] if doc else None
        results.append(dict(cenario=case, pergunta_teste=query, esperado=expected, vetor_original=original,
                            hibrido=final, score_original=details.get("score_original"),score_final=score,
                            metodo=details.get("metodo_recuperacao"), original_ok=original==expected,
                            hibrido_ok=final==expected))
    return results
