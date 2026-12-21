# NovaServ AI 2.4 — Projeto Integrador | Sprint 08

**Marcelo De Jesus Matos — SENAI CIMATEC | Turma 106839**

Aplicação de atendimento interno de uma organização fictícia, utilizando recuperação de procedimentos (RAG), IA generativa e automação de chamados para RH, TI, Compras e Segurança da Informação.

## Atualização local da versão 2.3 para 2.4

1. Exporte as evidências da versão 2.3 e guarde o ZIP original como backup.
2. Pare o Streamlit no terminal do VS Code com Ctrl+C.
3. Extraia o ZIP da versão 2.4 em uma pasta temporária. Copie todos os arquivos extraídos para a pasta original do projeto, aceitando a substituição. O catálogo mantém os cinco documentos originais. Copie também a pasta .streamlit do ZIP, que contém apenas config.toml, mesclando com a existente. Preserve .venv e o arquivo .streamlit/secrets.toml; nunca os apague, substitua ou divulgue.
4. No terminal CMD, dentro do projeto, execute os comandos abaixo, um de cada vez.

    .venv\Scripts\python.exe -m unittest -v
    .venv\Scripts\python.exe -m streamlit run app.py

A versão 2.4 utiliza bibliotecas presentes na instalação anterior, incluindo pandas e Altair. Se alguma dependência estiver ausente, execute o comando .venv\Scripts\python.exe -m pip install -r requirements.txt. Não é necessário trocar a versão do Python se a anterior funcionava.

Acesse http://localhost:8501. A página inicial agora é **Visão geral**. A demonstração não consome a API. Para liberar o modo real, clique em **Acesso à IA** no topo direito e use o código de acesso que você criou.

### Credenciais: preserve as existentes

O arquivo .streamlit/secrets.toml permanece no computador e não faz parte da distribuição. Campos aceitos (não use estes valores de exemplo):

    GEMINI_API_KEY = "SUA_CHAVE"
    GEMINI_MODEL = "gemini-3.1-flash-lite"
    APP_ACCESS_CODE = "SEU_CODIGO_PRIVADO"
    WEBHOOK_URL = "https://SEU_HOST/webhook/novaserv-sprint08-v2-chamados"
    WEBHOOK_TOKEN = "SEU_TOKEN"

Após validar o workflow v2 no n8n, altere somente o final da WEBHOOK_URL de /webhook/novaserv-sprint08-chamados para /webhook/novaserv-sprint08-v2-chamados, preservando host, HTTPS e token. A v2.4 exige um recibo novaserv-ack-v1; respostas HTTP 200 da versão antiga sem recibo serão marcadas como RECIBO_INVALIDO. Não publique ou apague o fluxo anterior. O JSON sem credenciais está em integracoes/NovaServ_n8n_Sprint08_Triagem_v2.json; importe em um NOVO workflow e configure sua credencial Header Auth antes de publicar a Production URL. O script testar_n8n_v2.py pode testar o novo endpoint usando as credenciais locais e não altera os Secrets nem chama Gemini.

Mantenha o workflow exclusivo da Sprint 08, com a Production URL, método POST e Header Auth X-NovaServ-Token. Não modifique o workflow ou as credenciais da Sprint 07 enquanto ainda estiver sendo corrigida. Antes de exposição pública, crie uma credencial de webhook exclusiva para a Sprint 08 e substitua o código de acesso que tenha aparecido em prints. Nunca envie credenciais ao GitHub.

### Persistência privada opcional

Por padrão, cada modo (demonstração ou IA real) utiliza seu próprio SQLite em memória, isolado por sessão. O histórico de texto do chat fica somente na sessão (até 30 consultas). Para guardar atendimentos, tickets, feedback e relatórios entre reinícios **apenas no seu computador privado**, adicione aos Secrets:

    LOCAL_PERSISTENCE = true

Reinicie o servidor e habilite a IA real. O banco é salvo em dados_locais/novaserv_v2.db, ignorado pelo Git. A demonstração continua em memória. Lotes locais anteriores podem ser selecionados no Painel de resultados; exportações contêm somente o lote ativo. O chat bruto não é persistido.

**Não habilite LOCAL_PERSISTENCE na publicação pública:** esse modo pressupõe um único operador autorizado e pode compartilhar o banco entre sessões autorizadas. Não há autenticação corporativa multiusuário. O servidor público deve usar o isolamento em memória. O banco local não é criptografado; proteja o acesso ao computador e use dados fictícios.

## Novidades da 2.4

Recebimento e triagem do n8n com recibo estruturado e correlacionado ao ticket, trace, lote e prioridade. HTTP 200 sem recibo válido não é sucesso de triagem. O assistente mostra destino e ID da execução; a central de chamados contabiliza triagens confirmadas, permite busca pela execução e apresenta o recibo completo; a auditoria inclui eventos RECIBO_N8N_VALIDADO e RECIBO_N8N_INVALIDO. Registros de versões anteriores com HTTP_REAL e sem recibo são exibidos como POST aceito, não como triagem confirmada. O recibo não comprova entrega a um service desk externo e a alteração de situação continua local.

O usuário testou o workflow n8n v2 publicado em 18/12/2026 com 4/4 cenários aprovados: Segurança HTTP 200 (execução 29), Suporte HTTP 200 (execução 30), entrada inválida HTTP 400 e ausência de autenticação HTTP 403. Esse teste independente não consumiu Gemini. A integração pelo aplicativo 2.4 ainda precisa ser validada no ambiente do aluno.

## Identidade visual da 2.3, preservada na 2.4

Identidade Azul-marinho, branca e marfim, sem dourado decorativo, tema escuro e atalhos de demonstração guiada para férias, incidente crítico de phishing e consulta fora da base. Cada atalho apenas seleciona uma pergunta e abre o Assistente IA. A consulta só acontece quando o operador confirma. O verde permanece reservado para resultados concluídos.

O motor de recuperação e os cinco procedimentos da 2.1 foram preservados. No ambiente do aluno, a versão 2.1 obteve 16/16 na bateria de recuperação, contra 14/16 do vetor original, e 7/7 na bateria de qualidade em modo real. Os resultados pertencem àquele lote, não à versão nova. O quadro Kanban usa botões, não arrastar e soltar. Alterações são locais e auditadas. O tema escuro pode ser selecionado pelo menu de configurações do Streamlit; confira o resultado no navegador, pois a validação visual não foi realizada no ambiente de desenvolvimento.

## Funcionalidades

- **Visão geral:** navegação horizontal com ícones, banner compacto, tema claro/escuro configurável pelo menu de ajustes do Streamlit, identidade visual independente, cinco indicadores incluindo satisfação, distribuição por barras horizontais e latência, P95 estimado no lote.
- **Assistente IA:** chat com histórico da sessão, perguntas de exemplo, fonte PROC, latência, contadores e feedback útil/não útil em orientações e encaminhamentos válidos e rastreabilidade da recuperação. Cada consulta é independente; perguntas anteriores não vão ao Gemini.
- **Chamados:** quadro Kanban com botões Iniciar análise / Resolver / Reabrir e opção de tabela, busca por ticket, Trace ID ou execução n8n, filtros por prioridade e situação, acompanhamento ABERTO / EM_ANALISE / RESOLVIDO e histórico de mudanças. Alterações são locais e auditadas; não atualizam um sistema externo.
- **Base de conhecimento:** cinco procedimentos tratados, busca textual, filtro por área, metadados e exportação JSON.
- **Painel de resultados:** sete testes de qualidade (incluindo ticket e notificação), auditoria por Trace ID com percurso visual e linha do tempo, seis testes simulados de resiliência, laboratório de recuperação com 16 perguntas e ZIP consolidado com manifesto. Indicadores só representam o lote ativo.
- **Segurança:** validação antes da API, filtro conservador de injeções explícitas, checagem dos códigos de fontes, registro de falhas de webhook e segredo fora do código. Não é enviada a pergunta bruta no webhook. O código de acesso tem bloqueio de 60 segundos após cinco erros na sessão, mas não equivale a SSO ou proteção distribuída.

## Arquitetura

    Usuário → Streamlit → Validação e regra crítica
                       → incidente → ticket ALTA
                       → recuperação FAISS ← ETL ← catálogo JSON
                          → score ≥ 0,50 ou expansão/regra de domínio → Gemini → resposta com fonte
                          → sem base ou falha → ticket NORMAL
    Ticket ALTA / NORMAL → webhook HTTPS n8n → validar e triar → recibo correlacionado
                         → falha de integração ou modo demo → chamado local
    Todas as etapas → SQLite / eventos JSONL → painel, feedback e exportação ZIP

A recuperação usa all-MiniLM-L6-v2 via FastEmbed/ONNX, normalização L2, FAISS IndexFlatIP e corte vetorial fixo 0,50. A versão 2.1 preserva decisões vetoriais acima do limiar; abaixo dele, identifica tema e ação previstos em um único procedimento, tenta uma nova consulta expandida e, se não confirmar no vetor, permite selecionar o procedimento pela regra de domínio. A similaridade registrada continua sendo a real; a regra de domínio pode escolher um documento abaixo de 0,50. Perguntas ambíguas e tópicos explicitamente fora da base não recebem resgate lexical. Isso não garante que toda pergunta fora da base seja rejeitada pelo vetor nem que uma pergunta nova seja respondida corretamente. O Gemini padrão continua gemini-3.1-flash-lite, com API v1beta, temperature 0,1, máximo de 1.500 tokens e até três tentativas, backoff de 1,5 s e 3 s. O SDK usa uma tentativa interna por chamada; as retentativas externas são controladas pelo workflow. A rota crítica direta não chama o Gemini. A demonstração utiliza termos lexicais, não precisão semântica.

O webhook recebe ticket, prioridade, trace, lote, motivo e timestamp. Somente HTTP 200 com protocolo, dados correlacionados, rota, execução e timestamp válidos confirma a triagem. Falha de webhook ou recibo inválido não apaga o chamado local. O fluxo n8n v2 usa URL independente e não altera os workflows antigos. O token e a pergunta bruta não são incluídos nos recibos. O ID de execução depende da disponibilidade e retenção de dados no n8n.

## Testes e validação

Execute python -m unittest -v no ambiente virtual.

A versão 2.4 foi verificada no ambiente de desenvolvimento com 31 testes automatizados (incluindo AppTest, política de recuperação com vetores simulados e núcleo). A bateria demonstrativa de sete cenários e a bateria adicional de seis cenários simulados passaram. O AppTest cobre navegação, consulta, feedback, filtros, atualização de chamados, movimentação pelo Kanban, seleção de cenários sem executar consulta automaticamente, contexto de tema escuro, validação de recibos, busca por ID da execução, acesso ao modo real com credenciais de teste, testes e novo lote. Não foram realizadas chamadas reais a Gemini ou n8n na preparação desta versão. O modelo de embeddings não estava em cache neste ambiente e não pôde ser inicializado; a avaliação com FAISS real deve ser executada na máquina do aluno. O Chromium local não tinha o executável necessário; os testes de interface não constituem inspeção visual. Confira aparência e responsividade no navegador do aluno.

### Bateria de qualidade (demo ou real, conforme modo)

- T1 RH: reembolso, 10 dias e 95 reais.
- T2 TI: MFA, N2 e vídeo.
- T3 Compras: três cotações e Diretoria Financeira.
- T4 Retentativa: HTTP 503 injetado antes da chamada de geração; férias e banco de horas.
- T5 Segurança: CSIRT, bloqueio e ticket prioritário.
- T6 Fora da base: ticket para atendimento humano.
- T7 Validação: entrada vazia rejeitada.

A avaliação verifica status, documento, termos, retentativa, existência do ticket e confirmação por recibo n8n quando a integração está configurada. O 503 da T4 não é uma chamada real. O contador de geração inclui a falha injetada, e o contador de API conta apenas chamadas ao SDK. A avaliação objetiva não prova ausência total de alucinações.

### Testes simulados de robustez (sempre sem rede)

R1 API indisponível nas três tentativas; R2 webhook HTTP 503; R3 webhook sem conexão; R4 injeção explícita; R5 limite de entrada; R6 fonte divergente. Utilizam dublês, não consomem API nem enviam webhook real e ficam separados da auditoria de atendimentos.

### Laboratório de recuperação (FAISS real, sem Gemini/webhook)

No modo real, acesse Painel de resultados > Recuperação e clique em Avaliar recuperação (16 perguntas). Compara o top-1 vetorial original aceito com a política híbrida; 12 perguntas sobre a base e 4 negativas. A bateria usa somente embeddings locais, sem Gemini, sem n8n e sem criar chamados. O resultado depende do modelo disponível. O critério é o documento esperado ou nenhuma fonte, não a qualidade da geração. O conjunto é fixo de desenvolvimento, não teste externo independente. Os scores, métodos e resultados são exportados em avaliacao_recuperacao.json dentro do ZIP. A pergunta curta de férias deve ser testada também no Assistente IA com resposta PROC-RH-004, 30 dias e aprovação do gestor.

### Evidências recomendadas

1. Visão geral com indicadores e gráficos após executar os testes.
2. Assistente em modo real com resposta de reembolso, código de fonte e latência.
3. Phishing fictício com HTTP 200, recibo validado, ticket e execução correspondente no n8n; repita para suporte.
4. Chamados: lista, filtros, atualização local e evento de auditoria.
5. Base de conhecimento com pesquisa.
6. Painel: sete testes de qualidade em IA real, auditoria e seis testes de resiliência identificados como simulados.
7. Laboratório de recuperação com os resultados reais e ZIP de evidências do lote real e, opcionalmente, lote demo separado.
8. Verifique navegação por teclado (Tab, Shift+Tab, Enter), rótulos, zoom de 200%, layout móvel, primeira latência e consultas seguintes. Registre problemas; testes de interação não equivalem a auditoria formal de acessibilidade.
9. Salve evidências do n8n antes do fim do período gratuito. Em 17/12/2026 o painel do usuário indicava oito dias restantes. Seu funcionamento futuro depende da disponibilidade do serviço.

## Publicação — somente quando o projeto for aprovado para envio

A versão 2.4 foi preparada para teste local. Nenhuma alteração foi enviada ao GitHub; o aluno publicou e testou separadamente o workflow v2 no n8n.

Posteriormente, envie apenas os arquivos do projeto ao repositório MarceloMatos-dev/novaserv-ai. Não envie .venv, .streamlit/secrets.toml, dados_locais ou arquivos de auditoria. No Streamlit Community Cloud, escolha app.py, versão Python compatível (como 3.12) e configure os Secrets sem LOCAL_PERSISTENCE. O código de acesso deve ser compartilhado com o avaliador somente por canal privado, se necessário. O modo demo permanece público e não consome API. Valide publicação, acessibilidade e integração antes da entrega.

## Limitações e evolução

- Base de cinco documentos, corte 0,50 fixo e regras de domínio manuais que exigem manutenção. A cobertura de paráfrases e ambiguidades é limitada. Calibrar com amostra rotulada em português, avaliar precisão/recall e encoder multilíngue; o corte não foi modificado sem evidência.
- A primeira inicialização vetorial pode baixar modelo e usar memória significativa no ambiente gratuito.
- Persistência local SQLite de operador único não é criptografada; publicação usa memória isolada. Para produção: banco persistente adequado, SSO/RBAC, limites de taxa, backups e retenção.
- Filtro de injeção e checagem de fontes mitigam casos explícitos, mas não substituem avaliação factual e revisão humana.
- Situação local não atualiza service desk. Evolução: sistema real de tickets, autenticação, deduplicação e retentativas controladas.
- Latência e P95 são descritivos do lote; sete testes não representam desempenho sob carga de produção.
- Um serviço n8n temporário não garante disponibilidade após o trial; planejar hospedagem persistente ou registrar falhas sem alegar envio externo.

## Referências técnicas

- [Streamlit Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- [Streamlit Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- [Streamlit theming](https://docs.streamlit.io/develop/concepts/configuration/theming)
- [Streamlit chat](https://docs.streamlit.io/develop/api-reference/chat)
- [Google Gen AI SDK](https://googleapis.github.io/python-genai/)
- [FastEmbed](https://github.com/qdrant/fastembed)
- [FAISS](https://github.com/facebookresearch/faiss)
- [n8n](https://docs.n8n.io/)
