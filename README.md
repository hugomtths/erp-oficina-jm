# ERP & BI — Oficina JM

Sistema Integrado de Gestão (**ERP Simplificado**) e Inteligência de Negócios (**BI / Dashboard**) desenvolvido para a **Oficina JM** (manutenção/reparo de motocicletas e venda de peças), no contexto da disciplina **Sistemas de Informação e Tecnologias (UFAPE — 2026.2)**.

## Stack Tecnológica Obrigatória
- **Linguagem e Interface Web:** Python 3.11 + Streamlit
- **Banco de Dados:** PostgreSQL hospedado no Supabase
- **Autenticação:** Conta Google (OAuth 2.0 / OIDC nativo do Streamlit)
- **Versionamento e Deploy:** GitHub + Streamlit Community Cloud

## Arquitetura de Pastas
```text
erp-oficina-jm/
├── app.py                  # Ponto de entrada, autenticação Google e navegação
├── config/                 # Conexão PostgreSQL (db.py) e autenticação/RBAC (auth.py)
├── database/               # Scripts SQL versionados (DDL, seeds base, views BI)
├── repositories/           # Acesso a dados e transações SQL
├── services/               # Regras de negócio e orquestração entre módulos
├── ui/                     # Interfaces Streamlit por módulo
├── analytics/              # Consultas agregadas, KPIs e gráficos da 2ª VA
├── docs/                   # Plano de ação, MER e documentações das VAs
├── .streamlit/             # Tema e modelo de segredos (secrets.example.toml)
└── requirements.txt
```

## Execução Local
1. Crie e ative o ambiente virtual com Python 3.11:
   ```powershell
   py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
2. Copie `.streamlit/secrets.example.toml` para `.streamlit/secrets.toml` e preencha suas credenciais do Google OAuth e Supabase.
3. Execute a aplicação:
   ```powershell
   streamlit run app.py
   ```
