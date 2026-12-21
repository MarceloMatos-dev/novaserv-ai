"""NovaServ AI 2.5 — aplicação Streamlit do Projeto Integrador SENAI."""
import json
import os
import re
import sqlite3
import time
from functools import partial
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from novaserv import (
    APP_VERSION, MODEL, THRESHOLD, EMBEDDING_MODEL, Audit, DemoRetriever,
    SemanticRetriever, Workflow, evaluate, evaluate_resilience, gemini_answer,
    load_catalog, webhook_notify, normalized, AUTO, CRITICAL, OUTSIDE, INVALID,
    FAIL, TICKET_STATES, ACK_PROTOCOL,
)

from acesso import LoginLimiter, authenticate, new_session, read_accounts, valid_session
from registros import Storage, ScopedAudit
from recuperacao import RETRIEVAL_CASES, evaluate_retrieval
from visual import CSS, BRAND, HERO, METHODS, CHART_LIGHT, CHART_DARK, LABEL_LIGHT, LABEL_DARK

st.set_page_config(page_title="NovaServ AI | Central de operações", page_icon="🟢", layout="wide",
                   initial_sidebar_state="collapsed")

# HTML/CSS exclusivamente estáticos, sem dados de usuário.
st.markdown(CSS, unsafe_allow_html=True)

def setting(key, default=""):
    try:
        return str(st.secrets.get(key, os.environ.get(key, default)))
    except (FileNotFoundError, st.errors.StreamlitSecretNotFoundError):
        return os.environ.get(key, default)

@st.cache_resource
def login_limiter():
    return LoginLimiter()

ss = st.session_state
try:
    accounts = read_accounts(setting("NOVASERV_ACCOUNTS"))
except (ValueError, TypeError):
    accounts = {}

account = valid_session(accounts, ss.get("identity"))
if not account:
    if ss.get("identity"):
        ss.clear()
        ss["session_expired"] = True
    _, entry, _ = st.columns([1, 2.3, 1])
    with entry:
        st.markdown(BRAND, unsafe_allow_html=True)
        st.markdown("""<div class="nova-hero nova-login-hero"><h1>Seu atendimento começa aqui.</h1>
        <p>Consulte procedimentos, acompanhe seus chamados e acesse as ferramentas do seu perfil.</p></div>""", unsafe_allow_html=True)
        with st.container(border=True, key="login_card"):
            st.title("Entrar")
            st.caption("Utilize as credenciais fornecidas pelo administrador.")
            if ss.pop("session_expired", False):
                st.info("Sessão encerrada. Entre novamente.")
            if not accounts:
                st.warning("Acesso indisponível. O administrador precisa configurar as contas.")
            with st.form("login", clear_on_submit=True):
                username = st.text_input("Usuário", max_chars=64, placeholder="Seu usuário")
                password = st.text_input("Senha", type="password", max_chars=256)
                submitted = st.form_submit_button("Entrar", type="primary", width="stretch", disabled=not accounts)
            if submitted:
                if not login_limiter().allow(username):
                    st.error("Muitas tentativas. Aguarde um minuto e tente novamente.")
                else:
                    found = authenticate(accounts, username, password)
                    if found:
                        ss.clear()
                        ss["identity"] = new_session(found)
                        st.rerun()
                    st.error("Usuário ou senha inválidos.")
            st.caption("Não existe cadastro público. Solicite acesso ao administrador.")
    st.stop()

ss["identity"]["touched"] = time.monotonic()
is_admin = account.admin

@st.cache_data
def catalog():
    return load_catalog()

@st.cache_resource(show_spinner=False)
def semantic_index():
    return SemanticRetriever(catalog())

@st.cache_resource
def shared_storage(directory, database_url):
    return Storage(directory, database_url)

docs = catalog()
api_key = setting("GEMINI_API_KEY")
model = setting("GEMINI_MODEL", MODEL)
url = setting("WEBHOOK_URL")
token = setting("WEBHOOK_TOKEN")
real_enabled = setting("NOVASERV_REAL_ENABLED", "false").strip().lower() in ("true", "1", "yes") and bool(api_key)
try:
    store = shared_storage(setting("NOVASERV_DATA_DIR", str(Path(__file__).with_name("dados_locais"))),
                           setting("NOVASERV_DATABASE_URL"))
except Exception:
    st.error("Armazenamento indisponível. Contate o administrador.")
    if st.button("Sair"):
        ss.clear()
        st.rerun()
    st.stop()

PAGES = ["Visão geral", "Assistente IA", "Chamados", "Base de conhecimento", "Painel de resultados"] if is_admin else ["Assistente IA", "Chamados", "Base de conhecimento"]
LABELS = {AUTO:"Concluído automaticamente", CRITICAL:"Escalonado crítico",
          OUTSIDE:"Fora da base", INVALID:"Entrada rejeitada", FAIL:"Falha de integração"}
COLORS = {AUTO:"#18794e", CRITICAL:"#b42318", OUTSIDE:"#b15d07", INVALID:"#65758b", FAIL:"#8555a1"}
TICKET_LABELS = {"ABERTO": "Aberto", "EM_ANALISE": "Em análise", "RESOLVIDO": "Resolvido"}
EXAMPLES = [
    "Qual o prazo e o limite diário de reembolso de alimentação para viagem em São Paulo?",
    "Perdi meu dispositivo MFA. Como recupero o acesso?",
    "Qual o procedimento para comprar software acima de R$ 2.500?",
    "Com quanto tempo de antecedência devo solicitar minhas férias?",
    "Cliquei em um link de phishing. O que devo fazer?",
    "Como solicitar auxílio-creche?",
]
for key, value in (("chat_demo", []), ("chat_real", []), ("page", PAGES[0])):
    if key not in ss:
        ss[key] = value
if ss.page not in PAGES:
    ss.page = PAGES[0]

def go(page):
    if page in PAGES:
        ss.page = page

def prepare_example(query):
    if query in EXAMPLES:
        ss["pending_example"] = query
        ss.page = "Assistente IA"

brand, access = st.columns([4, 1.7], vertical_alignment="center")
with brand:
    st.markdown(BRAND, unsafe_allow_html=True)
with access:
    with st.popover("Administrador" if is_admin else "Minha conta", width="stretch", icon=":material/account_circle:"):
        st.write("**Usuário:**", account.username)
        st.caption("Administrador · gestão da operação" if is_admin else "Usuário · atendimento e consultas")
        st.caption("IA real habilitada na configuração" if real_enabled else "Modo demonstração · sem API")
        if st.button("Sair da conta", width="stretch"):
            ss.clear()
            st.rerun()
nav_icons = {"Visão geral":":material/dashboard:", "Assistente IA":":material/forum:",
             "Chamados":":material/confirmation_number:", "Base de conhecimento":":material/library_books:",
             "Painel de resultados":":material/monitoring:"}
with st.container(key="navigation", horizontal=True, wrap=True):
    for name in PAGES:
        st.button("Meus chamados" if name=="Chamados" and not is_admin else name, key=f"nav_{name}", icon=nav_icons[name],
                  type="primary" if ss.page == name else "secondary",
                  on_click=go, args=(name,), width="content")

if is_admin and real_enabled:
    current_mode = st.radio("Ambiente da operação", ["IA real", "Demonstração"], horizontal=True, key="admin_mode")
    live = current_mode == "IA real"
else:
    live = real_enabled

audit = ScopedAudit(store, account, "real" if live else "demo")
chat_key = "chat_real" if live else "chat_demo"
page = ss.page
mode_description = (f"IA real · {model} · FAISS semântico · " +
                    ("Webhook HTTPS configurado" if url and token else "Notificações locais")) if live else (
                    "Demonstração · respostas do catálogo por palavras-chave · sem API externa")
st.caption(mode_description + f" · v{APP_VERSION} · Utilize somente dados fictícios.")
if not store.database_url:
    st.caption("Registros compartilhados nesta instância. Em hospedagem temporária, podem desaparecer após reinício ou escala.")

class LazySemantic:
    def search(self, query):
        with st.spinner("Consultando a base vetorial… A primeira consulta pode levar mais tempo."):
            return semantic_index().search(query)

def workflow():
    if live:
        return Workflow(docs, LazySemantic(), audit, generate=partial(gemini_answer, api_key, model),
                        notify=partial(webhook_notify, url=url, token=token), live=True, model=model)
    return Workflow(docs, DemoRetriever(docs), audit)

def status_counts(rows):
    return {key: sum(r["status"] == key for r in rows) for key in LABELS}

def metrics(rows, quality):
    n = len(rows)
    satisfaction = [r.get("feedback") for r in rows if r.get("feedback")]
    a, b, c, d, e = st.columns(5)
    a.metric("Atendimentos", n, border=True)
    b.metric("Qualidade dos testes", f"{sum(t['avaliacao']=='Aprovado' for t in quality)/len(quality):.0%}" if quality else "—",
             border=True, help="Proporção aprovada na bateria de sete cenários.")
    c.metric("Chamados em aberto", sum(bool(r.get("ticket")) and r.get("situacao_chamado") != "RESOLVIDO" for r in rows), border=True)
    d.metric("Latência média", f"{sum(r['latencia_ms'] for r in rows)/n/1000:.2f} s" if n else "—", border=True)
    e.metric("Satisfação", f"{sum(x == 'UTIL' for x in satisfaction)/len(satisfaction):.0%}" if satisfaction else "—", border=True,
             help=f"{sum(x == 'UTIL' for x in satisfaction)}/{len(satisfaction)} avaliações positivas; não representa todos os atendimentos.")
    if satisfaction:
        st.caption(f"Satisfação: {sum(x == 'UTIL' for x in satisfaction)}/{len(satisfaction)} avaliações positivas.")

def chart_data(rows):
    return pd.DataFrame([{"Status": LABELS[key], "Total": count, "Cor": COLORS[key]}
                         for key, count in status_counts(rows).items()])

def charts(rows):
    if not rows:
        st.info("Os gráficos serão atualizados quando houver atendimentos.")
        return
    left, right = st.columns([1,1])
    df = chart_data(rows)
    with left:
        with st.container(border=True):
            st.subheader("Distribuição por status")
            colors = alt.Scale(domain=df["Status"].tolist(), range=df["Cor"].tolist())
            shorts = ["Concluídos", "Críticos", "Fora da base", "Rejeitados", "Falha de integração"]
            df["Categoria"] = shorts
            base = alt.Chart(df).encode(y=alt.Y("Categoria:N", sort=shorts, title=None,
                       axis=alt.Axis(labelLimit=180, labelFontSize=12)),
                       x=alt.X("Total:Q", title="Atendimentos", scale=alt.Scale(domain=[0,max(1, int(df.Total.max())*1.25)]),
                               axis=alt.Axis(tickMinStep=1, grid=False)))
            bars = base.mark_bar(cornerRadiusEnd=5, size=22).encode(
                color=alt.Color("Status:N", scale=colors, legend=None), tooltip=["Status:N","Total:Q"])
            labels = base.mark_text(align="left", dx=8, fontWeight="bold", color=LABEL_DARK if st.context.theme.type=="dark" else LABEL_LIGHT).encode(text="Total:Q")
            st.altair_chart((bars+labels).properties(height=225), width="stretch")
            st.caption("Contagens do lote ativo. Passe o cursor para ver os rótulos completos.")
            st.dataframe(df[["Status","Total"]], hide_index=True, width="stretch", height=210)
    with right:
        with st.container(border=True):
            st.subheader("Tempo de resposta")
            data = pd.DataFrame([{"Consulta": f"{i+1:02d}", "Latência (ms)":r["latencia_ms"],
                                  "Status":LABELS.get(r["status"],r["status"])} for i,r in enumerate(rows)])
            chart = alt.Chart(data).mark_bar(cornerRadiusEnd=4, color=CHART_DARK if st.context.theme.type=="dark" else CHART_LIGHT).encode(
                x=alt.X("Consulta:N", title="Ordem do atendimento", sort=None),
                y=alt.Y("Latência (ms):Q", title="Milissegundos"),
                tooltip=["Consulta:N", "Latência (ms):Q","Status:N"]).properties(height=225)
            st.altair_chart(chart, width="stretch")
            st.caption("Inclui recuperação, geração, retentativas e webhook, quando utilizados.")
            p95 = float(data["Latência (ms)"].quantile(.95))
            st.metric("P95 (estimativa no lote)", f"{p95:,.0f} ms")
            st.caption("Amostras pequenas não representam o desempenho em produção.")

def has_receipt(row):
    return (row.get("notificacao") == "HTTP_REAL" and row.get("http_status") == 200
            and row.get("n8n_protocolo") == ACK_PROTOCOL and bool(row.get("n8n_execucao_id")))

def show_receipt(row):
    if has_receipt(row):
        st.success("Triagem confirmada pelo n8n · HTTP 200")
        a, b = st.columns(2)
        a.write("**Destino:** " + ("Segurança da Informação" if row.get("n8n_destino") == "EQUIPE_DE_SEGURANCA" else "Central de Atendimento"))
        b.write("**Execução n8n:** " + str(row["n8n_execucao_id"]))
        with st.expander("Recibo de triagem"):
            st.write("Protocolo:", row["n8n_protocolo"])
            st.write("Ticket:", row["ticket"])
            st.write("Trace ID:", row["trace_id"])
            st.write("Lote:", row["batch_id"])
            st.write("Status:", row["n8n_status_triagem"])
            st.write("Ação:", row["n8n_acao"])
            st.write("Recebido em (UTC):", row["n8n_recebido_em"])
        st.caption("Confirma recebimento e triagem no n8n, não entrega a um service desk externo.")
    elif row.get("notificacao") == "RECIBO_INVALIDO":
        st.error("O webhook respondeu, mas o recibo de triagem não foi validado. O chamado permanece registrado localmente.")
    elif row.get("notificacao") == "HTTP_REAL":
        st.warning("Registro de versão anterior: POST aceito, sem recibo de triagem validado.")
    elif row.get("notificacao") == "FALHA_WEBHOOK":
        st.error("O webhook não confirmou o POST. O chamado permanece registrado localmente.")
    else:
        st.info("Registro local; nenhuma notificação externa enviada.")

def friendly_answer(row, *, allow_feedback=False):
    if row["status"] == AUTO:
        st.success("Atendimento concluído")
    elif row.get("ticket"):
        st.warning("Chamado registrado")
    else:
        st.error("Entrada rejeitada")
    # Texto externo pode conter marcação; remover imagens/links embutidos, sem HTML.
    reply = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", row["resposta"])
    st.markdown(reply, unsafe_allow_html=False)
    if is_admin:
        a,b,c = st.columns(3)
        a.metric("Fonte", row["doc_id"] or "—")
        b.metric("Latência", f"{row['latencia_ms']:.0f} ms")
        c.metric("Tentativas API", row["tentativas_api"])
        st.caption(f"{row['trace_id']} · {row['status']} · {row['modo']}")
    else:
        st.caption("Fonte: " + (row["doc_id"] or "Sem procedimento correspondente"))
    if row.get("ticket"):
        st.write(f"**Ticket:** {row['ticket']} · {TICKET_LABELS.get(row.get('situacao_chamado'), 'Aberto')}")
        if is_admin:
            show_receipt(row)
        elif row.get("notificacao") != "HTTP_REAL" or not has_receipt(row):
            st.caption("Registro disponível no sistema; triagem externa não confirmada.")
    if is_admin and row.get("metodo_recuperacao"):
        with st.expander("Rastreabilidade da recuperação"):
            st.write("Método:", METHODS.get(row["metodo_recuperacao"], row["metodo_recuperacao"]))
            if row.get("score_original") is not None:
                st.write(f"Score original (top-1): {row['score_original']:.4f}")
                st.write("Documento original:", row.get("doc_vetorial_original"))
            if row.get("score_expansao") is not None:
                st.write(f"Score após expansão: {row['score_expansao']:.4f}")
            if row.get("regra_recuperacao"):
                st.caption("Regra: " + row["regra_recuperacao"])
            if row.get("metodo_recuperacao") == "REGRA_DOMINIO":
                st.caption("A regra identifica uma intenção prevista na base; a similaridade não foi aumentada artificialmente.")
    if row.get("doc_id"):
        source = next((d for d in docs if d["doc_id"]==row["doc_id"]), None)
        if source:
            with st.expander("Ver procedimento de origem"):
                st.write(source["titulo"])
                st.caption(f"{source['doc_id']} · versão {source['versao']} · {source['departamento']}")
                st.write(source["conteudo_limpo"])
    if allow_feedback and row["status"] != INVALID:
        trace = row["trace_id"]
        feedback = row.get("feedback")
        if feedback:
            st.caption("Avaliação registrada: " + ("Útil" if feedback == "UTIL" else "Não útil"))
        st.caption("Esta orientação foi útil?")
        f1, f2 = st.columns(2)
        if f1.button("Útil", key=f"util_{trace}", width="stretch", disabled=feedback=="UTIL"):
            audit.feedback(trace, "UTIL")
            st.rerun()
        if f2.button("Não útil", key=f"nao_util_{trace}", width="stretch", disabled=feedback=="NAO_UTIL"):
            audit.feedback(trace, "NAO_UTIL")
            st.rerun()

def recent_table(rows):
    if not rows:
        st.info("Ainda não há atendimentos neste lote.")
        return
    st.dataframe([{"Trace ID":r["trace_id"], "Status":LABELS.get(r["status"],r["status"]), "Documento":r["doc_id"],
                   "Ticket":r["ticket"], "Latência (ms)":r["latencia_ms"]} for r in reversed(rows[-5:])],
                 hide_index=True, width="stretch")

if page == "Visão geral" and is_admin:
    st.markdown(HERO, unsafe_allow_html=True)
    rows = audit.rows()
    metrics(rows, audit.report("quality"))
    a,b,c = st.columns(3)
    a.button("Iniciar atendimento", type="primary", on_click=go, args=("Assistente IA",), width="stretch")
    b.button("Acompanhar chamados", on_click=go, args=("Chamados",), width="stretch")
    c.button("Ver testes e auditoria", on_click=go, args=("Painel de resultados",), width="stretch")
    with st.container(key="demo_shortcuts"):
        st.subheader("Demonstração guiada")
        st.caption("Prepare uma pergunta e confirme a consulta no Assistente IA. Não dispara API ou webhook automaticamente.")
        d1,d2,d3 = st.columns(3)
        d1.button("Férias · recuperação", icon=":material/event_available:", width="stretch",
                  on_click=prepare_example,args=(EXAMPLES[3],),key="demo_rh",
                  help="Demonstra a recuperação de uma pergunta curta sobre férias.")
        d2.button("Phishing · segurança", icon=":material/shield:", width="stretch",
                  on_click=prepare_example,args=(EXAMPLES[4],),key="demo_security",
                  help="Demonstra o escalonamento crítico e o chamado.")
        d3.button("Auxílio-creche · fora da base", icon=":material/support_agent:", width="stretch",
                  on_click=prepare_example,args=(EXAMPLES[5],),key="demo_outside",
                  help="Demonstra a decisão de não inventar uma resposta.")
    st.subheader("Pulso da operação")
    charts(rows)
    st.subheader("Atendimentos recentes")
    recent_table(rows)
    with st.expander("Contas e permissões"):
        st.dataframe([{"Usuário": a.username, "Perfil": "Administrador" if a.admin else "Usuário"} for a in accounts.values()],
                     hide_index=True, width="stretch")
        st.caption("O administrador configura as contas nos Secrets. Senhas e hashes não são exibidos.")

elif page == "Assistente IA":
    st.title("Assistente IA")
    if not is_admin:
        st.text("Olá, " + account.username + "! Como podemos ajudar?")
    st.caption("Cada pergunta é consultada independentemente. O histórico visual não é enviado como contexto ao modelo.")
    conversation, guide = st.columns([2.3, 1], gap="medium")
    with guide:
        st.markdown("""<div class="nova-guide"><h3>Guia de consulta</h3>
        <p><strong>RH</strong> · Reembolso, férias e banco de horas</p>
        <p><strong>TI</strong> · Senhas, MFA e VPN</p>
        <p><strong>Compras</strong> · Aprovação e cotações</p>
        <p><strong>Segurança</strong> · Incidentes e phishing</p></div>""", unsafe_allow_html=True)
        if ss.get("pending_example"):
            ss["example_choice"] = ss.pop("pending_example")
        examples = st.selectbox("Perguntas de exemplo", ["Escolher uma pergunta"] + EXAMPLES, key="example_choice")
        example_submit = st.button("Consultar exemplo", type="secondary", disabled=examples == "Escolher uma pergunta",width="stretch")
        st.button("Consultar catálogo", on_click=go,args=("Base de conhecimento",),width="stretch")
        st.caption("A IA consulta apenas o catálogo fictício. Incidentes críticos são escalonados.")
    history = ss[chat_key]
    with conversation:
        if not history:
            with st.chat_message("assistant", avatar=":material/support_agent:"):
                st.write("Olá! Qual procedimento você precisa consultar? Escreva sua dúvida ou escolha um exemplo no guia.")
        for entry in history:
            try:
                row = audit.get(entry["trace_id"])
            except KeyError:
                continue
            with st.chat_message("user", avatar=":material/person:"):
                st.text(entry["question"])
            with st.chat_message("assistant", avatar=":material/support_agent:"):
                friendly_answer(row, allow_feedback=True)
    question = st.chat_input("Digite sua pergunta sobre um procedimento…", max_chars=500)
    if example_submit or question is not None:
        question = examples if example_submit else question
        with st.spinner("Processando atendimento…"):
            row = workflow().run(question)
        history.append({"question": question, "trace_id": row["trace_id"]})
        # Histórico de texto fica apenas na memória desta sessão.
        ss[chat_key] = history[-30:]
        st.rerun()

elif page == "Chamados":
    st.title("Central de chamados" if is_admin else "Meus chamados")
    st.caption("Gerencie os chamados de todos os usuários." if is_admin else "Acompanhe somente os seus chamados; a equipe administrativa atualiza a situação.")
    st.button("Atualizar chamados", icon=":material/refresh:", help="Consultar novamente a situação dos chamados.")
    rows = [r for r in audit.rows() if r.get("ticket")]
    if is_admin:
        a,b,c,d,e = st.columns(5)
        b.metric("Críticos não resolvidos", sum(r.get("prioridade")=="ALTA" and r.get("situacao_chamado")!="RESOLVIDO" for r in rows), border=True)
        e.metric("Triagens confirmadas", sum(has_receipt(r) for r in rows), border=True, help="Recibos do n8n validados no lote ativo.")
    else:
        a,b,c,d = st.columns(4)
        b.metric("Abertos", sum(r.get("situacao_chamado")=="ABERTO" for r in rows), border=True)
    a.metric("Total de chamados", len(rows), border=True)
    c.metric("Em análise", sum(r.get("situacao_chamado")=="EM_ANALISE" for r in rows), border=True)
    d.metric("Resolvidos", sum(r.get("situacao_chamado")=="RESOLVIDO" for r in rows), border=True)
    st.subheader("Fila de atendimento")
    p1,p2,p3 = st.columns(3)
    priority = p1.selectbox("Prioridade", ["Todas","ALTA","NORMAL"])
    situation = p2.selectbox("Situação", ["Todas"] + list(TICKET_STATES), format_func=lambda x:TICKET_LABELS.get(x,x))
    needle = p3.text_input("Buscar ticket, Trace ID ou execução n8n" if is_admin else "Buscar pelo número do chamado")
    view = st.radio("Exibição", ["Quadro","Tabela"], horizontal=True, key="ticket_view")
    filtered = [r for r in rows if (priority=="Todas" or r.get("prioridade")==priority)
                and (situation=="Todas" or r.get("situacao_chamado")==situation)
                and (not needle or needle.casefold() in f"{r['ticket']} {r['trace_id']} {r.get('n8n_execucao_id') or ''}".casefold())]

    def choose_ticket(trace):
        ss["ticket_select"] = trace

    if ss.get("ticket_notice"):
        st.toast(ss.pop("ticket_notice"),icon=":material/check_circle:")
    if view == "Quadro":
        st.caption("Use os botões para mudar a situação." if is_admin else "Acompanhe as etapas do atendimento.")
        for lane, state in zip(st.columns(3, gap="medium"), TICKET_STATES):
            group = [r for r in filtered if (r.get("situacao_chamado") or "ABERTO")==state]
            group.sort(key=lambda r:(r.get("prioridade")!="ALTA",r.get("timestamp","")))
            with lane:
                with st.container(key=f"lane_{state}"):
                    st.subheader(f"{TICKET_LABELS[state]} · {len(group)}")
                    if not group:
                        st.caption("Nenhum chamado nesta coluna.")
                    for item in group:
                        trace = item["trace_id"]
                        prio = item.get("prioridade") or "NORMAL"
                        with st.container(key=f"card_{prio}_{trace}"):
                            st.markdown(f"**{LABELS.get(item['status'],item['status'])}**")
                            st.caption(f"{item['ticket']} · {trace}" if is_admin else item["ticket"])
                            if is_admin:
                                st.text("Solicitante: " + item["usuario"])
                            if prio=="ALTA":
                                st.markdown(":red-badge[Prioridade alta]")
                            else:
                                st.markdown(":gray-badge[Prioridade normal]")
                            st.caption("Segurança da Informação" if prio=="ALTA" else "Central de Atendimento")
                            if not is_admin:
                                st.caption("Triagem externa confirmada" if has_receipt(item) else "Triagem externa não confirmada")
                            elif has_receipt(item):
                                st.markdown(":green-badge[Triagem confirmada]")
                                st.caption(f"Execução n8n: {item['n8n_execucao_id']}")
                            elif item.get("notificacao")=="HTTP_REAL":
                                st.markdown(":gray-badge[POST aceito · sem recibo]")
                            elif item.get("notificacao")=="RECIBO_INVALIDO":
                                st.markdown(":red-badge[Recibo inválido]")
                            elif item.get("notificacao")=="FALHA_WEBHOOK":
                                st.markdown(":red-badge[Falha de webhook]")
                            else:
                                st.markdown(":gray-badge[Registro local]")
                            next_state = {"ABERTO":"EM_ANALISE","EM_ANALISE":"RESOLVIDO","RESOLVIDO":"ABERTO"}[state]
                            action = {"ABERTO":"Iniciar análise","EM_ANALISE":"Resolver","RESOLVIDO":"Reabrir"}[state]
                            if is_admin and st.button(action,key=f"move_{trace}",icon=":material/arrow_forward:",
                                      width="stretch",type="primary"):
                                audit.update_ticket(trace, next_state)
                                ss["ticket_notice"] = "Situação local atualizada: " + TICKET_LABELS[next_state]
                                st.rerun()
                            st.button("Ver detalhes",key=f"detail_{trace}",width="stretch",
                                      on_click=choose_ticket,args=(trace,))
    elif filtered:
        table = [{"Ticket":r["ticket"],"Prioridade":r.get("prioridade"),
                  "Situação":TICKET_LABELS.get(r.get("situacao_chamado"),"Aberto"),
                  **({"Usuário":r["usuario"],"Trace ID":r["trace_id"],"Origem":r["status"],
                      "Notificação":r["notificacao"],"HTTP":r["http_status"],"Execução n8n":r.get("n8n_execucao_id"),
                      "Modo":r["modo"]} if is_admin else {})} for r in filtered]
        st.dataframe(table, hide_index=True, width="stretch")
    if filtered:
        options = [r["trace_id"] for r in filtered]
        if ss.get("ticket_select") not in options:
            ss["ticket_select"] = options[0]
        selected = st.selectbox("Selecionar chamado", options, key="ticket_select",
                                format_func=lambda trace:audit.get(trace)["ticket"])
        detail = audit.get(selected)
        with st.container(border=True):
            st.subheader(detail["ticket"])
            st.caption(f"{TICKET_LABELS.get(detail.get('situacao_chamado'), 'Aberto')} · Prioridade {detail.get('prioridade','NORMAL')}")
            st.write("Fonte:", detail["doc_id"] or "Sem documento")
            if is_admin:
                st.caption(f"{detail['trace_id']} · {detail['status']}")
                st.write("Notificação:", detail["notificacao"])
                show_receipt(detail)
                st.text("Solicitante: " + detail["usuario"])
            if is_admin:
                with st.form(f"ticket_{selected}"):
                    initial = detail.get("situacao_chamado") or "ABERTO"
                    new = st.selectbox("Atualizar situação local", TICKET_STATES, index=TICKET_STATES.index(initial),
                                       format_func=lambda x:TICKET_LABELS[x])
                    if st.form_submit_button("Salvar situação", type="primary"):
                        audit.update_ticket(selected, new)
                        st.rerun()
            st.caption("Mudanças ficam registradas nos logs de auditoria do lote.")
            st.subheader("Histórico de movimentações")
            changes = [e for e in audit.events() if e["trace_id"]==selected and e["evento"]=="CHAMADO_ATUALIZADO_LOCAL"]
            if changes:
                for change in changes:
                    st.write(f"{TICKET_LABELS.get(change['anterior'],change['anterior'])} → {TICKET_LABELS.get(change['atual'],change['atual'])}")
                    st.caption(change["timestamp"][:19].replace("T"," ")+" UTC · "+change.get("ator", "—"))
            else:
                st.caption("Nenhuma alteração local desde a abertura.")
    else:
        st.info("Nenhum chamado corresponde aos filtros.")

elif page == "Base de conhecimento":
    st.title("Base de conhecimento")
    st.caption("Procedimentos fictícios versionados · ETL com limpeza e metadados.")
    a,b,c = st.columns(3)
    a.metric("Procedimentos",len(docs),border=True)
    b.metric("Áreas",len(set(d["departamento"] for d in docs)),border=True)
    c.metric("Criticidade alta",sum(d["criticidade"]=="ALTA" for d in docs),border=True)
    left,right = st.columns([2,1])
    find = left.text_input("Buscar procedimento, código ou termo")
    area = right.selectbox("Departamento", ["Todos"] + sorted({d["departamento"] for d in docs}))
    filtered = [d for d in docs if (area == "Todos" or d["departamento"]==area) and
                (not find or normalized(find) in normalized(f"{d['doc_id']} {d['titulo']} {d['conteudo_limpo']}"))]
    for d in filtered:
        with st.expander(f"{d['doc_id']} — {d['titulo']}"):
            st.caption(f"{d['departamento']} · {d['versao']} · Criticidade {d['criticidade']}")
            st.write(d["conteudo_limpo"])
    if not filtered:
        st.info("Nenhum procedimento encontrado.")
    if is_admin:
        st.download_button("Baixar catálogo tratado (JSON)",json.dumps(docs,ensure_ascii=False,indent=2),
                           "catalogo_conhecimento_curated.json","application/json")
    st.caption(f"No modo real: {EMBEDDING_MODEL} · FAISS IndexFlatIP · limiar vetorial {THRESHOLD:.2f} · expansão de consultas e regras de domínio auditáveis.")

elif page == "Painel de resultados" and is_admin:
    st.title("Painel de resultados")
    st.caption(f"Operação: {audit.batch} · " + store.description)
    rows = audit.rows()
    quality = audit.report("quality")
    resilience = audit.report("resilience")
    retrieval = audit.report("retrieval")
    metrics(rows,quality)
    tabs = st.tabs(["Qualidade","Auditoria","Resiliência","Recuperação","Exportação"])
    with tabs[0]:
        st.subheader("Avaliação de qualidade")
        st.caption("Sete cenários com status, documento, termos obrigatórios, retentativa, ticket e confirmação por recibo quando o webhook está configurado. "
                   "Os atendimentos de teste são registrados na conta administrativa. No modo real, podem consumir Gemini e gerar webhooks. A verificação é objetiva, não uma avaliação factual completa.")
        if st.button("Executar os 7 testes",type="primary"):
            with st.spinner("Executando a bateria de qualidade…"):
                audit.save_report("quality", evaluate(workflow(), expect_http=bool(live and url and token)))
            st.rerun()
        if quality:
            st.dataframe(quality,hide_index=True,width="stretch",
                         column_config={"termos_ok":st.column_config.CheckboxColumn("Termos"),
                                        "retentativa_ok":st.column_config.CheckboxColumn("Retentativa"),
                                        "ticket_ok":st.column_config.CheckboxColumn("Ticket"),
                                        "notificacao_ok":st.column_config.CheckboxColumn("Notificação")})
        else:
            st.info("Execute a bateria para obter o índice de conformidade.")
        charts(rows)
    with tabs[1]:
        st.subheader("Auditoria da execução")
        st.caption("Score ausente indica busca demonstrativa, regra crítica direta ou ausência de consulta. Scores de regra de domínio podem ficar abaixo do limiar vetorial. A primeira tentativa de falha 503 controlada não é uma chamada real.")
        statuses = st.multiselect("Filtrar por status", list(LABELS), format_func=lambda x:LABELS[x])
        visible = [r for r in rows if not statuses or r["status"] in statuses]
        if visible:
            cols = ["usuario","perfil","trace_id","status","doc_id","score","metodo_recuperacao","score_original","score_expansao","regra_recuperacao","ticket","prioridade","situacao_chamado","notificacao",
                    "http_status","n8n_execucao_id","n8n_destino","n8n_status_triagem","latencia_ms","tentativas_api","tentativas_geracao","feedback","modo"]
            st.dataframe([{k:r.get(k) for k in cols} for r in visible],hide_index=True,width="stretch",
                         column_config={"score":st.column_config.NumberColumn("Score",format="%.4f"),
                                        "latencia_ms":st.column_config.NumberColumn("Latência (ms)",format="%.2f")})
            traced = st.selectbox("Inspecionar eventos por Trace ID", [r["trace_id"] for r in visible])
            events = [e for e in audit.events() if e["trace_id"]==traced]
            st.subheader("Percurso do atendimento")
            states = {"RECEBIDO"}
            states.update(e.get("atual") for e in events if e["evento"]=="TRANSICAO")
            observed = audit.get(traced)
            stages = [
                ("Recebido", True),("Validado", "VALIDADO" in states),
                ("Base consultada", "BASE_CONSULTADA" in states),("Geração", "IA_RESPONDIDA" in states),
                ("Chamado",bool(observed.get("ticket"))),("Triagem n8n",has_receipt(observed)),("Finalizado",any(e["evento"]=="FINALIZADO" for e in events))
            ]
            # Apenas textos fixos e booleanos são interpolados no HTML.
            steps = [f'<span class="nova-flow-step {"nova-flow-done" if done else ""}">{name}{" ✓" if done else " —"}</span>' for name,done in stages]
            st.markdown('<div class="nova-flow">'+'<span class="nova-flow-arrow">›</span>'.join(steps)+'</div>',unsafe_allow_html=True)
            st.caption("✓ Etapa concluída ou observada. — Etapa não concluída ou não aplicável. A linha abaixo contém os eventos reais.")
            # Linha do tempo com componentes nativos; o JSONL continua íntegro.
            with st.container(border=True, key="timeline"):
                for event in events:
                    t, step = st.columns([1, 3.5], vertical_alignment="center")
                    t.caption(event["timestamp"][11:23] + " UTC")
                    kind = event["evento"]
                    if kind == "TRANSICAO":
                        step.write(f"**{event.get('anterior','')} → {event.get('atual','')}**")
                    elif kind == "TICKET":
                        step.write(f"**Chamado registrado** · {event.get('rota','')} · {event.get('modo','')}")
                    elif kind == "RECIBO_N8N_VALIDADO":
                        step.write(f"**Recibo n8n validado** · Execução {event.get('n8n_execucao_id','')} · {event.get('n8n_destino','')}")
                    elif kind == "RECIBO_N8N_INVALIDO":
                        step.write("**Recibo n8n não validado** · Chamado preservado localmente")
                    elif kind == "CHAMADO_ATUALIZADO_LOCAL":
                        step.write(f"**Situação local** · {event.get('anterior','')} → {event.get('atual','')}")
                    else:
                        step.write("**"+kind.replace("_"," ").capitalize()+"**")
            with st.expander("Tabela técnica dos eventos"):
                st.dataframe(events,hide_index=True,width="stretch")
        else:
            st.info("Nenhum registro para estes filtros.")
    with tabs[2]:
        st.subheader("Testes adicionais de resiliência")
        st.info("Simulação controlada, sem Gemini, sem FAISS e sem n8n reais. Os contadores indicam chamadas simuladas; esta bateria não altera os registros de atendimentos.")
        if st.button("Executar os 6 testes simulados",type="primary"):
            audit.save_report("resilience",evaluate_resilience(docs))
            st.rerun()
        if resilience:
            st.metric("Cenários aprovados",f"{sum(t['avaliacao']=='Aprovado' for t in resilience)}/{len(resilience)}")
            st.dataframe(resilience,hide_index=True,width="stretch")
    with tabs[3]:
        st.subheader("Laboratório de recuperação")
        st.caption("Compara o vetor original com a política híbrida em 16 perguntas fixas. Usa embeddings locais e não chama Gemini nem n8n. Não é uma avaliação da resposta final.")
        if not live:
            st.info("Habilite a IA real para avaliar o índice FAISS.")
        if st.button("Avaliar recuperação (16 perguntas)", type="primary", disabled=not live):
            try:
                with st.spinner("Comparando as duas estratégias…"):
                    audit.save_report("retrieval", evaluate_retrieval(semantic_index(), THRESHOLD))
                st.rerun()
            except Exception:
                st.error("Não foi possível inicializar ou avaliar o índice. Confira a instalação e o cache do modelo de embeddings.")
        if retrieval:
            baseline = sum(t["original_ok"] for t in retrieval)
            hybrid = sum(t["hibrido_ok"] for t in retrieval)
            r1,r2,r3 = st.columns(3)
            r1.metric("Vetorial original", f"{baseline}/{len(retrieval)}",border=True)
            r2.metric("Recuperação híbrida", f"{hybrid}/{len(retrieval)}",border=True)
            r3.metric("Variação de acerto", f"{(hybrid-baseline)/len(retrieval)*100:+.1f} p.p.",border=True)
            recovered = [t for t in retrieval if not t["original_ok"] and t["hibrido_ok"]]
            regressed = [t for t in retrieval if t["original_ok"] and not t["hibrido_ok"]]
            if recovered:
                st.success(f"{len(recovered)} consulta(s) corrigida(s) pela estratégia híbrida.")
                st.dataframe([{"Consulta":t["pergunta_teste"],"Documento":t["hibrido"],"Original":t["score_original"],"Final":t["score_final"],"Método":METHODS.get(t["metodo"],t["metodo"])} for t in recovered],hide_index=True,width="stretch")
            if regressed:
                st.warning(f"{len(regressed)} consulta(s) anteriormente correta(s) apresentou(aram) regressão.")
            st.dataframe(retrieval,hide_index=True,width="stretch")
            st.caption("Conjunto fixo de testes de desenvolvimento; não comprova desempenho em consultas desconhecidas.")
    with tabs[4]:
        st.subheader("Exportação de evidências")
        st.caption("O relatório reúne somente os dados do lote ativo, sem credenciais ou perguntas brutas. Revise as respostas antes de compartilhar.")
        if rows or quality or resilience or retrieval:
            st.download_button("Baixar todas as evidências (ZIP)",audit.bundle(docs,quality,resilience),
                               f"NovaServ_Evidencias_{audit.batch}.zip","application/zip",type="primary")
            c1,c2,c3 = st.columns(3)
            c1.download_button("CSV de atendimentos",audit.csv_bytes(),"registros_atendimento.csv","text/csv",width="stretch")
            c2.download_button("Logs JSONL",audit.jsonl_bytes(),"observabilidade_logs.jsonl","application/x-ndjson",width="stretch")
            c3.download_button("Banco SQLite",audit.db_bytes(),"atendimentos_novaserv.db","application/x-sqlite3",width="stretch")
            if quality:
                st.download_button("Avaliação JSON",json.dumps(quality,ensure_ascii=False,indent=2),"avaliacao_qualidade.json","application/json")
            if retrieval:
                st.download_button("Recuperação JSON",json.dumps(retrieval,ensure_ascii=False,indent=2),"avaliacao_recuperacao.json","application/json")
        else:
            st.info("Execute testes ou consultas para gerar evidências.")
    st.caption("Os registros da operação compartilhada não são apagados por sessão. Exporte as evidências para arquivamento.")
