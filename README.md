# ERP & BI — Oficina JM

Sistema Integrado de Gestão (**ERP Simplificado**) e Inteligência de Negócios (**BI / Dashboard**) desenvolvido para a **Oficina JM** (manutenção preventiva/corretiva de motocicletas e comércio de peças), no contexto da disciplina **Sistemas de Informação e Tecnologias (UFAPE — 2026.2)**.

- **Sistema publicado (Web):** https://erp-oficina-jm.streamlit.app/
- **Documentação Técnica (1ª VA):** [docs/Documentacao_Tecnica_1VA_Oficina_JM.pdf](docs/Documentacao_Tecnica_1VA_Oficina_JM.pdf)
- **MER e Dicionário de Dados:** [docs/mer-e-dicionario-dados.md](docs/mer-e-dicionario-dados.md)

---

## Stack Tecnológica
- **Linguagem e Interface Web:** Python 3.11 + Streamlit
- **Banco de Dados:** PostgreSQL hospedado no Supabase (SQLAlchemy Core + `psycopg` v3)
- **Autenticação:** Conta Google (OAuth 2.0 / OIDC nativo via `st.login("google")`) + controle de acesso por perfil (RBAC)
- **Versionamento, Deploy e Manutenção:** GitHub + Streamlit Community Cloud + GitHub Actions (Keep-Alive do Supabase)

---

## Módulos Implementados (1ª VA)
- **Autenticação, Usuários e Auditoria (`ADMIN`, `ATENDENTE`, `MECANICO`):** login obrigatório via Google, gestão de perfis/status e trilha completa `audit_logs`.
- **Cadastros Base:** CRUD com busca, ordenação alfabética, filtro de ativos/inativos e *soft-delete* para Clientes, Motocicletas, Fornecedores, Peças, Serviços, Mecânicos, Contas e Categorias.
- **Estoque e Inventário:** posição atual com alertas (`CRITICO` / `ATENCAO` / `OK`), custo médio ponderado, extrato *append-only* (`movimentacoes_estoque`) e inventário físico com ajuste rastreado.
- **Compras:** pedidos multi-item a fornecedores com recebimento atômico (atualiza estoque, recalcula custo médio e gera Contas a Pagar).
- **Operacional (Ordens de Serviço):** abertura vinculada a Cliente/Moto/Mecânico, máquina de estados com histórico temporal (`os_historico_status`), baixa automática de peças em `EM_EXECUCAO`, garantia de 90 dias, faturamento unificado e comprovante `.txt`.
- **Vendas (Balcão e Faturamento de OS):** orçamentos de balcão, conversão em venda, controle de limite de desconto por perfil, comprovantes e estorno rastreado.
- **Financeiro e Conciliação:** Contas a Pagar, Contas a Receber (à vista e parcelado), Fluxo de Caixa (Realizado/Previsto) e Conciliação com bloqueio imutável via trigger no PostgreSQL.
- **Dashboard BI (2ª VA):** rota e camada `analytics/` preparadas para consumir diretamente a base histórica real populada pelo ERP.

---

## Arquitetura de Pastas
```text
erp-oficina-jm/
├── .github/workflows/
│   └── supabase-keepalive.yml    # Rotina agendada (a cada 2 dias) contra pausa do Supabase
├── .streamlit/
│   ├── config.toml               # Tema visual e configurações do Streamlit
│   └── secrets.example.toml      # Modelo de credenciais (sem segredos reais)
├── app.py                        # Ponto de entrada, autenticação Google e navegação RBAC
├── config/                       # Conexão PostgreSQL (db.py), auth/RBAC e constantes
├── database/
│   ├── 001_schema.sql            # DDL completo (26 tabelas, CHECKs, índices e triggers)
│   ├── 002_seed_base.sql         # Carga estrutural básica (contas e categorias)
│   ├── apply_migrations.py       # Aplicador idempotente dos scripts SQL no Supabase
│   ├── gerar_massa_5_meses.py    # Geração de massa histórica de 5 meses via serviços do ERP
│   └── keep_alive.py             # Consultas leves (read-only) executadas pelo GitHub Actions
├── repositories/                 # Acesso a dados parametrizado (SQLAlchemy + psycopg3)
├── services/                     # Regras de negócio, validadores e transações atômicas
├── ui/                           # Telas Streamlit por módulo
├── analytics/                    # Camada reservada para views SQL e Dashboard BI (2ª VA)
├── docs/                         # Plano de ação, MER, Documentação Técnica (PDF) e roteiros
└── requirements.txt              # Dependências Python do projeto
```

---

## Orientações para Execução Local

### 1. Criar ambiente virtual e instalar dependências (Python 3.11)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Configurar credenciais (Google OAuth + Supabase)
Copie `.streamlit/secrets.example.toml` para `.streamlit/secrets.toml` (este arquivo é ignorado pelo Git) e preencha:
- `[auth]` e `[auth.google]`: `redirect_uri`, `cookie_secret`, `client_id` e `client_secret` do Google Cloud OAuth 2.0.
- `[database]`: `url` de conexão PostgreSQL (Session Pooler do Supabase).
- `[app]`: lista `admin_emails` com os e-mails Google que terão perfil `ADMIN`.

### 3. Criar estrutura do banco de dados (Migrations)
Com `[database].url` configurado em `.streamlit/secrets.toml`, execute o aplicador idempotente (que aplica `database/001_schema.sql` e `database/002_seed_base.sql`):
```powershell
python database/apply_migrations.py
```
*(Opcionalmente, os arquivos `database/001_schema.sql` e `database/002_seed_base.sql` também podem ser executados diretamente no SQL Editor do Supabase.)*

### 4. (Opcional) Popular base histórica de 5 meses
Para gerar uma massa realista de operações passando integralmente pela camada `services/`:
```powershell
python database/gerar_massa_5_meses.py
```

### 5. Executar a aplicação
```powershell
streamlit run app.py
```
Acesse no navegador em `http://localhost:8501`.

---

## Rotina Automatizada de Keep-Alive do Supabase (GitHub Actions)
Para evitar a suspensão automática por inatividade do plano gratuito do Supabase, o repositório inclui:
- **Workflow:** `.github/workflows/supabase-keepalive.yml` (execução automática via `cron: "0 11 */2 * *"` a cada 2 dias, além de suporte a disparo manual via `workflow_dispatch`).
- **Script:** `database/keep_alive.py` (executa consultas leves *read-only* com SSL obrigatório, sem alterar dados de negócio).

Para habilitar no GitHub, cadastre a string de conexão do banco como secret de repositório com o nome `SUPABASE_DB_URL` em **Settings → Secrets and variables → Actions**.
