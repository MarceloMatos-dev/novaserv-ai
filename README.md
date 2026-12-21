# NovaServ AI 2.5 — Projeto Integrador | Sprint 08

**Marcelo De Jesus Matos — SENAI CIMATEC | Turma 106839**

Aplicação de atendimento corporativo fictício com recuperação de procedimentos (RAG), Gemini e automação de chamados com n8n. A versão 2.5 mantém a identidade visual azul-marinho e acrescenta autenticação e autorização de dois perfis.

## O que mudou

- Entrada única com usuário e senha; o perfil é determinado pelo servidor, nunca pelo visitante.
- Usuário: Assistente IA, base de conhecimento, feedback e acompanhamento somente dos próprios chamados. Não pode mudar o status dos chamados, visualizar o painel administrativo ou exportar dados da operação.
- Administrador: visão geral, atendimentos, gestão de chamados de todos os usuários (iniciar análise, resolver e reabrir), auditoria com solicitante e autor da alteração, testes, indicadores, exportações e lista de contas configuradas.
- Senhas protegidas com PBKDF2-HMAC-SHA256, 600.000 iterações e salt aleatório por conta; não existem senhas padrão. Limite de tentativas compartilhado no processo. Sessão validada a cada interação (30 minutos de inatividade ou 8 horas no total); sair limpa a sessão e o histórico visual.
- Contas cadastradas fora do código; sem cadastro público. A lista administrativa não mostra senhas nem permite alterar contas pela interface.
- Registros compartilhados com identificação de usuário. Demonstração e IA real permanecem separadas. A 2.5 inicia banco novo porque registros antigos não possuem dono autenticado. O banco anterior e o relatório original continuam intactos.
- Não é possível apagar o lote compartilhado pela interface; evita que um operador descarte os registros de outros. Testes executados pelo administrador entram na operação selecionada com autoria administrativa.
- O workflow n8n v2 e o catálogo originais permanecem compatíveis.

## 1. Atualizar no computador

Antes de substituir arquivos, guarde uma cópia da v2.4. No VS Code, pare o Streamlit com Ctrl+C. Verifique a branch. Partindo da branch de implantação que já funciona na Vercel:

    git switch deploy-vercel
    git status
    git switch -c login-v25

Crie a branch apenas se ainda não existir e se não houver alterações locais pendentes. Extraia o ZIP numa pasta temporária. Copie os arquivos para a raiz da pasta do projeto original, substituindo os que já existem. Mescle a pasta .streamlit e preserve seu arquivo privado .streamlit/secrets.toml, a pasta .venv e .git. O ZIP contém config.toml, não contém secrets.toml. Preserve também dados_locais e os backups privados.

No terminal CMD do VS Code execute um comando por vez:

    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe configurar_usuarios.py

O configurador pede um login de usuário e outro de administrador. Defina duas senhas distintas, com pelo menos 12 caracteres. Digite-as somente no terminal; não compartilhe suas senhas reais. O terminal não exibe caracteres enquanto a senha é digitada. O configurador imprime uma linha TOML contendo apenas o JSON com hashes e perfis, além do JSON para Vercel. Copie a linha TOML para seu .streamlit/secrets.toml (uma única entrada NOVASERV_ACCOUNTS), sem apagar as outras credenciais. Cada execução gera novos salts; execute apenas quando desejar criar ou substituir contas.

Adicione também:

    NOVASERV_REAL_ENABLED = false

O antigo APP_ACCESS_CODE não é utilizado pela 2.5; o login já controla o acesso. Deixe as credenciais antigas no arquivo privado enquanto precisar voltar à 2.4. LOCAL_PERSISTENCE também não controla o banco novo.

Rode os testes e inicie a aplicação:

    .venv\Scripts\python.exe -m unittest -v
    .venv\Scripts\python.exe -m streamlit run app.py

Abra http://localhost:8501 no navegador. Sem contas válidas, o sistema bloqueia todo o acesso.

## 2. Testar os dois perfis antes de publicar

1. Tente entrar com a senha incorreta; a aplicação deve rejeitar.
2. Entre como usuário. Consulte: "Com quanto tempo de antecedência devo solicitar minhas férias?" Confira a fonte PROC-RH-004.
3. Consulte "Cliquei em um link de phishing" e "Como solicitar auxílio-creche?". Confira os dois tickets em Meus chamados. Não deve existir botão Iniciar análise, Resolver ou Painel de resultados.
4. Em uma janela privativa ou outro navegador, entre como administrador. Na Central de chamados, confira os tickets criados pelo usuário. Inicie análise e resolva um deles.
5. Volte à janela do usuário e clique Atualizar chamados. Verifique se a alteração está visível.
6. Saia da conta; confirme que não restam telas acessíveis. Para testar mais usuários, configure contas adicionais com identificadores únicos e hashes gerados pelo configurador; o JSON aceita múltiplas entradas. Nunca escolha o perfil por um seletor de login.
7. No administrador, execute os sete testes de qualidade e seis cenários de resiliência em demonstração. Os sete testes de qualidade podem criar tickets na operação demo; identifique-os pela conta administrativa. O laboratório vetorial exige o modo real.

## 3. Dados: armazenamento compartilhado

Por padrão, SQLite em dados_locais/novaserv_v25.db, persistente no computador. O Dockerfile da Vercel define NOVASERV_DATA_DIR=/tmp/novaserv-v25: temporário e restrito à instância do contêiner. Sessões na mesma instância compartilham registros, mas reinício, implantação ou escala podem criar instâncias sem os dados anteriores. Não use o SQLite temporário como banco definitivo da publicação.

Para operação multiusuário consistente na Vercel, configure um PostgreSQL gerenciado com um banco/usuário exclusivos para o projeto e sua URL TLS em NOVASERV_DATABASE_URL (variável secreta, nunca no código). As tabelas ns25_records, ns25_events e ns25_reports são criadas automaticamente; o acesso ao banco deve permitir essa criação. O armazenamento usa consultas parametrizadas, filtros de dono no servidor e transações nas mudanças de status. A URL PostgreSQL é opcional para testar no PC. O adaptador PostgreSQL foi implementado, mas não foi validado contra um servidor PostgreSQL real nesta preparação. Validar antes de usar dados confiáveis ou publicar o sistema com IA real.

Sem PostgreSQL, mantenha apenas dados fictícios. O SQLite local não é criptografado. O chat bruto fica na sessão, mas as respostas, identificadores de usuário e eventos são armazenados; revise exportações antes de compartilhar. A mudança de status é local ao sistema NovaServ, não altera um ticket externo.

## 4. Vercel (depois dos testes locais)

A versão 2.4 está implantada em deploy-vercel. Não envie diretamente à branch de produção antes de validar a 2.5. O Dockerfile.vercel atualizado inclui acesso.py e registros.py e mantém a porta 80.

- Em Vercel > projeto novaserv-ai > Variáveis de ambiente, crie NOVASERV_ACCOUNTS com somente o JSON gerado pelo configurador (sem nome TOML e sem aspas externas).
- Crie NOVASERV_REAL_ENABLED com valor false. Configure NOVASERV_DATABASE_URL se desejar armazenamento persistente entre instâncias; use valores de produção apenas em ambiente autorizado.
- Antes de qualquer commit, verifique git status e git check-ignore -v .streamlit/secrets.toml. Não envie o arquivo de segredos, .venv, dados_locais, .env, evidências sensíveis nem bancos.
- Faça commit e push da branch login-v25. Teste a implantação de preview com ambas as contas, isolada da produção e com credenciais próprias do preview. Nunca use banco de produção no preview.
- Após aprovar, integre as mudanças à deploy-vercel ou altere a branch de produção com cuidado. Valide novamente o site https://novaserv-ai.vercel.app.
- Não distribua a senha administrativa. Compartilhe a conta de apresentação com o avaliador por canal privado e use somente dados fictícios.

A aplicação na Vercel usa Streamlit em contêiner. Sessões podem terminar por desconexão ou limites de execução da hospedagem; entrar novamente recupera os chamados do banco compartilhado, mas não o histórico visual do chat.

## 5. IA real e n8n (após autenticação e armazenamento)

Credenciais locais e na Vercel, somente em ambiente privado/autorizado:

    GEMINI_API_KEY = "SUA_CHAVE"
    GEMINI_MODEL = "gemini-3.1-flash-lite"
    WEBHOOK_URL = "https://SEU_HOST/webhook/novaserv-sprint08-v2-chamados"
    WEBHOOK_TOKEN = "SEU_TOKEN"
    NOVASERV_REAL_ENABLED = true

GEMINI_API_KEY e a flag true habilitam o modo real para usuários autenticados. O administrador pode alternar entre grupos de dados demo/real. Não ative a flag se não quiser consumir cotas externas. As tentativas de login não são chamadas ao Gemini. O n8n exige token e HTTPS configurados corretamente; sem integração, o registro permanece local.

Use o workflow existente em integracoes/NovaServ_n8n_Sprint08_Triagem_v2.json com a credencial Header Auth X-NovaServ-Token e Production URL. Não é necessário importar novamente se o fluxo já funciona. A confirmação exige o recibo novaserv-ack-v1 correlacionado; HTTP 200 sem recibo válido não comprova triagem. O script testar_n8n_v2.py continua disponível.

## Arquitetura

    Login -> Validação de credenciais -> Perfil autenticado
             | Usuário: consulta + próprios chamados
             | Administrador: gestão + auditoria + testes + exportação
    Assistente -> validação -> regra crítica ou recuperação (FAISS)
               -> Gemini quando habilitado / catálogo no demo
               -> ticket quando necessário -> webhook n8n -> recibo
    Registros -> SQLite local ou PostgreSQL compartilhado
              -> filtros por usuário e modo; alterações de status só administrador

O núcleo de recuperação continua usando all-MiniLM-L6-v2 via FastEmbed/ONNX, FAISS IndexFlatIP, limiar 0,50, expansão de consulta e regras auditáveis. O catálogo continua fictício. A demonstração usa palavras-chave. O Gemini tem até três tentativas conforme política original; não se alegue precisão universal.

## Testes e limites

A versão 2.5 passou 34 testes automatizados locais (núcleo, recuperação com vetores simulados, autenticação, permissões, sessões distintas, interface Streamlit, histórico de mudança e recibo simulado). Nenhuma chamada real ao Gemini/n8n foi realizada durante o desenvolvimento da 2.5. A avaliação com FAISS real, a conexão PostgreSQL real, a implantação da nova versão e a inspeção visual em navegador do aluno ainda precisam ser verificadas. A 2.4 passou os três testes online em demonstração e mostrou os respectivos chamados.

Esta é uma autenticação de protótipo acadêmico, não uma solução de identidade corporativa completa: sem MFA, sem recuperação automática de senha, sem cadastro público ou gestão de contas via interface, limite de tentativas por processo (não distribuído), sem garantia de persistência no contêiner e sem auditoria formal de segurança. Para uso real, adotar provedor de identidade, limites de requisição/consumo distribuídos, políticas de retenção e backups, monitoramento, revisão de segurança e banco persistente. Não inserir dados reais ou sensíveis.

## Referências

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [Streamlit Secrets](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- [Psycopg](https://www.psycopg.org/psycopg3/docs/)
- [Vercel Containers](https://vercel.com/docs)
- [Google Gen AI SDK](https://googleapis.github.io/python-genai/)
- [FastEmbed](https://github.com/qdrant/fastembed)
- [FAISS](https://github.com/facebookresearch/faiss)
- [n8n](https://docs.n8n.io/)
