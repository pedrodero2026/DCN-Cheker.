# Verificador de alinhamento às DCNs de Medicina (TAI)

Aplicação web em que o usuário cria uma conta, envia um exercício ou prova (**PDF ou DOCX**) e uma IA
(**Google Gemini**) verifica, questão por questão, se o conteúdo corresponde às **Diretrizes Curriculares
Nacionais do curso de Medicina**. Cada análise fica salva no histórico do usuário.

## Como rodar

**Windows** (Prompt de Comando, dentro da pasta do projeto):

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload
```

**Linux e macOS:**

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

Preencha `GEMINI_API_KEY` e `SECRET_KEY` no `.env`.

Abra http://localhost:8000. O banco (`data/app.db`) é criado sozinho na primeira execução.
Sem chave do Gemini, use `MOCK_AI=1` no `.env` para testar tudo com um relatório simulado.

## Testes

```bash
pytest -q        # 52 testes: cadastro, login, segurança, análises, histórico, exclusão, limites
```

## Banco de dados

SQLite por padrão; para PostgreSQL basta definir `DATABASE_URL` (o endereço `postgresql://...` do provedor é aceito como vem).
As tabelas são criadas na inicialização; para evoluir o esquema no futuro, use Alembic.

| Tabela | Conteúdo |
|---|---|
| `users` | nome, e-mail (único, em minúsculas), hash Argon2 da senha |
| `analyses` | uma por documento enviado: nome, tipo, nota 0–100, parecer geral, recomendações, data |
| `question_results` | uma por questão: status, eixo da DCN, nível cognitivo, competências, justificativa, sugestão |

Relações: um usuário tem várias análises; uma análise tem várias questões. Excluir uma análise apaga
suas questões (`ON DELETE CASCADE`). **O arquivo enviado não é guardado**, só o resultado.

## API

| Método e rota | O que faz |
|---|---|
| `POST /api/auth/register` | cria a conta e já inicia a sessão |
| `POST /api/auth/login` · `POST /api/auth/logout` | entra · sai |
| `GET /api/auth/me` | usuário da sessão atual |
| `POST /api/analyses` | envia o arquivo (campo `file`), analisa com a IA e salva |
| `GET /api/analyses` | histórico do usuário |
| `GET /api/analyses/{id}` | relatório completo |
| `DELETE /api/analyses/{id}` | exclui a análise |
| `GET /api/saude` | verifica se a aplicação e o banco respondem |

Documentação interativa em http://localhost:8000/docs.

## Segurança

- Senhas com **Argon2**; a senha nunca é gravada nem devolvida.
- Sessão por **JWT em cookie HttpOnly** (`SameSite=Lax`): o JavaScript da página não lê o cookie.
- Login com mensagem única ("e-mail ou senha incorretos") e **bloqueio após 5 falhas** em 15 min.
- Cada usuário só acessa as próprias análises (a de outra pessoa responde 404).
- Limite de **30 análises por dia por usuário** (protege o custo da API de IA).
- Em produção: HTTPS, `COOKIE_SECURE=1` e `SECRET_KEY` longa e secreta.

## Publicação (Render + Neon, planos gratuitos)

O arquivo `render.yaml` (na raiz do repositório) descreve o serviço. No Render: *New → Blueprint*, escolha o
repositório e informe `DATABASE_URL` (endereço do banco criado no Neon) e `GEMINI_API_KEY`. `SECRET_KEY` é gerada
automaticamente e `COOKIE_SECURE=1` já vem configurado. Comando de início:
`uvicorn app.main:app --host 0.0.0.0 --port $PORT`. O plano gratuito dorme após ~15 minutos sem acesso
(o primeiro acesso depois disso leva cerca de 1 minuto). Confira em `/api/saude`.

## Fontes da DCN

A DCN vigente de Medicina é a **Resolução CNE/CES nº 3, de 30/09/2025**, que revogou a de 2014.
`app/dcn/medicina_2025.md` é só um **resumo estruturado**. Para o TAI, coloque o **PDF oficial**
(DOU 01/10/2025, Seção 1, p. 35) nessa pasta: a aplicação usa tudo o que estiver lá.

## Privacidade

O **texto do documento é enviado ao Google Gemini** para análise. Na camada gratuita da API, o Google
pode usar os dados para melhorar seus produtos; para provas sigilosas, use uma chave com faturamento
ativado (consulte os termos vigentes do Google) e avise os usuários.

## Estrutura

```
app/
  main.py            aplicação FastAPI (serve a API e o front)
  config.py          configurações (.env)
  database.py        conexão com o banco
  models.py          tabelas
  security.py        senha, sessão, limite de login
  services.py        salva o relatório da IA e o serializa para o front
  analyzer.py        prompt + chamada ao Gemini (e modo de teste)
  extractor.py       PDF/DOCX -> texto
  routers/           auth.py e analyses.py
static/              front: index.html, styles.css, app.js
tests/               testes automatizados
```

## Limitações e próximos passos

- **Recuperação de senha** ainda não existe (exige envio de e-mail); a tela explica isso.
- PDFs escaneados (só imagem) não são lidos; seria preciso OCR.
- Documentos muito longos são truncados (`MAX_DOC_CHARS`), e o relatório avisa.
- O limite de tentativas de login fica em memória (vale por processo).
- Só Medicina está configurada; o seletor de curso já está pronto para outras DCNs.
