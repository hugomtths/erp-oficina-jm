# Plano de Ação Completo – ERP e BI da Oficina JM

**Disciplina:** Sistemas de Informação e Tecnologias (UFAPE – Bacharelado em Ciência da Computação, 2026.2)  
**Professor:** Dr. Assuero Fonseca Ximenes  
**Documento de Referência:** `docs/Estrutura do projeto SI 2026-2.pdf`  
**Domínio:** **Oficina JM** — Oficina de Manutenção e Reparo de Motocicletas + Comércio de Peças e Acessórios  

---

## Visão Geral da Arquitetura e Fluxo Ponta a Ponta

```mermaid
flowchart TD
    A["Oficina JM (Negócio)"] --> B["Processos Padronizados (OS de Motos + Venda de Peças)"]
    B --> C["Camada de Autenticação (Google OAuth + RBAC)"]
    C --> D["Módulos ERP Integrados (Streamlit + Python)"]
    subgraph ERP["1ª VA - ERP Simplificado"]
        D1["Cadastro (Base)"]
        D2["Compras"]
        D3["Estoque"]
        D4["Operacional (OS)"]
        D5["Vendas (Balcão/Faturamento)"]
        D6["Financeiro (CP, CR, Fluxo, Conciliação)"]
        D1 --> D2 & D3 & D4 & D5
        D2 --> D3 & D6
        D4 --> D3 & D5 & D6
        D5 --> D3 & D6
    end
    D --> ERP
    ERP --> E["PostgreSQL no Supabase (Dados Transacionais + Histórico Imutável)"]
    subgraph BI["2ª VA - Módulo Analítico"]
        F1["Views / Consultas SQL Agregadas"]
        F2["KPIs Operacionais, Estoque e Financeiros"]
        F3["Dashboard Interativo Integrado"]
        F4["Análise, Padrões e Recomendações"]
        F1 --> F2 --> F3 --> F4
    end
    E --> BI
```

---

## Fase 1 – Definição de Negócio, Processos e Decisões Operacionais (Oficina JM)

### Objetivo
Contextualizar a **Oficina JM**, mapear e padronizar os processos de manutenção/reparo de motos e comércio de peças, definir o fluxo de informações entre setores e registrar formalmente as regras operacionais adotadas segundo as melhores práticas de ERP e BI.

### Checklist de Tarefas Acionáveis
- [ ] **Formalizar o escopo organizacional da Oficina JM:** descrever área de atuação (manutenção preventiva/corretiva de motocicletas + varejo de peças/acessórios no balcão), estrutura de papéis (Gerente/Proprietário, Atendente/Vendedor, Mecânico) e problemas operacionais que o ERP solucionará.
- [ ] **Mapear os 4 macroprocessos de negócio (fluxo de ponta a ponta):**
  - **Macroprocesso A – Aquisição e Reposição (Compras → Estoque → Financeiro):** pedido ao fornecedor → recebimento da mercadoria → entrada automática no estoque (com recálculo de custo médio e atualização de localização) → geração automática de Conta a Pagar.
  - **Macroprocesso B – Venda de Peças no Balcão (Vendas → Estoque → Financeiro):** orçamento/pedido de cliente → validação de disponibilidade → confirmação da venda → baixa automática no estoque → geração automática de Conta a Receber (ou liquidação imediata no Fluxo de Caixa) → emissão de comprovante.
  - **Macroprocesso C – Manutenção e Reparo de Motos (Operacional/OS → Estoque → Vendas/Faturamento → Financeiro):** abertura de Ordem de Serviço (cliente + moto + relato + mecânico) → diagnóstico e orçamento (mão de obra + peças) → aprovação do cliente → entrada em execução e consumo de peças (baixa automática no estoque) → conclusão e faturamento unificado da OS → geração automática de Conta a Receber / Fluxo de Caixa → emissão de comprovante.
  - **Macroprocesso D – Gestão e Conciliação Financeira (Financeiro):** acompanhamento de vencimentos (CP/CR) → baixa/liquidação de pagamentos e recebimentos → registro de despesas operacionais fixas (aluguel, energia, etc.) → consolidação do Fluxo de Caixa (Realizado e Previsto) → **Conciliação** entre movimentações registradas no ERP e saldo real de caixa/conta bancária.
- [ ] **Desenhar a Matriz de Integração entre Módulos:** documentar explicitamente qual módulo dispara qual evento e quais tabelas são impactadas (eliminando qualquer risco de módulo isolado).
- [ ] **Consolidar o catálogo de regras de negócio** alinhado às 8 definições operacionais registradas abaixo.

### Decisões Operacionais Adotadas para a Oficina JM (Melhores Práticas)

As decisões abaixo padronizam as regras de negócio da **Oficina JM** e orientam diretamente a modelagem do banco (Fase 3), a implementação dos serviços (Fases 4 e 5) e os KPIs do BI (Fase 7):

| # | Tema Operacional | Decisão Adotada (Melhor Prática) | Impacto no ERP e no BI |
| :-: | :--- | :--- | :--- |
| **1** | **Faturamento de OS vs. Venda Balcão** | **Faturamento unificado** no módulo de `Vendas` com coluna `tipo_origem = 'OS' \| 'BALCAO'` (e `os_id` opcional) e itens segregados em `venda_itens` por `tipo_item = 'PECA' \| 'SERVICO'`. | Padroniza comprovantes, evita duplicidade de lógica financeira e permite no BI separar exatamente *Receita/Margem de Peças (Balcão)*, *Peças (OS)* e *Serviços (Mão de Obra)*. |
| **2** | **Baixa de peças na OS e cancelamento** | **Baixa automática ao entrar em `EM_EXECUCAO`** (e imediatamente ao adicionar novas peças em OS já em execução). Em `ABERTA`/`ORCAMENTO` há apenas verificação consultiva de saldo. Cancelamento após baixa dispara **estorno automático** (`tipo = 'ESTORNO'`) em `movimentacoes_estoque`. | Impede vender no balcão uma peça já alocada na bancada, mantém o saldo físico real sincronizado e preserva histórico imutável (append-only). |
| **3** | **Política de estoque negativo e alertas** | **Bloqueio estrito de estoque negativo** na camada `services/` e no PostgreSQL (`CHECK (estoque_atual >= 0)`). Alertas automáticos baseados em `estoque_minimo`: `CRITICO` (`= 0`) e `ATENCAO` (`<= estoque_minimo`). | Garante consistência absoluta de dados (restrição eliminatória 9.2.6) e alimenta KPIs de ruptura e reposição na 2ª VA. |
| **4** | **Formas de pagamento e parcelamento** | Suporte a **Dinheiro, PIX, Débito, Crédito e Crediário/A Prazo**. À vista (`DINHEIRO`, `PIX`, `DEBITO`) gera `contas_receber` já liquidada (`RECEBIDA`) + entrada imediata no Fluxo de Caixa. A prazo (`CREDITO`, `CREDIARIO`) gera `N` parcelas `ABERTA` com vencimentos mensais escalonados, entrando no caixa na baixa efetiva. | Reflete a operação real, alimenta Fluxo de Caixa Realizado e Previsto e viabiliza indicadores reais de inadimplência e aging na 2ª VA. |
| **5** | **Precificação e política de descontos** | Preço de venda cadastrado por peça com alerta de margem quando o novo `custo_medio` ponderado (atualizado na Compra) reduzir a margem abaixo de **20%**. Limite de desconto: até **10%** para `ATENDENTE`; acima de 10% somente `ADMIN` com justificativa obrigatória. Itens salvam `preco_unitario_momento` e `custo_unitario_momento`. | Protege a margem da oficina, demonstra regras de negócio reais na 1ª VA e garante cálculo fiel de Margem Bruta histórica na 2ª VA. |
| **6** | **Perfis de acesso (RBAC + Google OAuth)** | Perfis vinculados ao e-mail Google em `usuarios.perfil`: **`ADMIN`** (acesso total, incluindo Financeiro, Conciliação, Inventário, Usuários e BI), **`ATENDENTE`** (Cadastros, Vendas, abertura/faturamento de OS, consulta de Estoque) e **`MECANICO`** (OS atribuídas, diagnóstico/status, apontamento de peças/serviços e consulta de Estoque). E-mails configurados em `st.secrets` (incluindo avaliador) recebem `ADMIN`. | Cumpre integralmente o módulo *Autenticação e Controle de Acesso* (Seção 9.1) com restrição real por perfil e rastreabilidade via `usuario_id`. |
| **7** | **Conciliação financeira** | Conciliação por **Conta Financeira (`CAIXA` \| `BANCO`) e Período**: o usuário seleciona lançamentos não conciliados (`conciliado = FALSE`), informa o `saldo_informado` real (extrato/gaveta), e o ERP apura `diferenca = saldo_informado - saldo_sistema`. Fecha lote em `conciliacoes_financeiras` (`CONCILIADO` ou `COM_DIVERGENCIA` com justificativa) e trava edição retroativa dos lançamentos conciliados. | Atende diretamente ao requisito de *Conciliação* previsto na estrutura oficial do projeto (pág. 3) e fortalece o peso do Financeiro (2,0 pts). |
| **8** | **Garantia e retorno de OS** | Suporte à flag `eh_garantia` (padrão `FALSE`) e vínculo `os_origem_garantia_id` (FK para `ordens_servico.id`), aplicável em retornos dentro do prazo padrão de **90 dias**. Permite zerar mão de obra com justificativa obrigatória, mantendo baixa rastreável de eventuais peças repostas e contabilizando o custo real da garantia. | Eleva o realismo operacional da oficina e habilita o KPI estratégico de **Taxa de Retrabalho / Garantia** por mecânico e por tipo de serviço na 2ª VA. |

### Dependências
- Leitura completa do documento `docs/Estrutura do projeto SI 2026-2.pdf`.

### Entregáveis Esperados
- Escopo organizacional e fluxogramas dos 4 macroprocessos da Oficina JM.
- Matriz de Integração entre Módulos (rascunho base para a Documentação Técnica da 1ª VA).
- Registro definitivo das 8 decisões operacionais acima.

### Critérios de Validação
- Todos os módulos mínimos da Seção 9.1 (Cadastro, Compras, Vendas, Estoque, Operacional, Financeiro, Autenticação, Integração e BI) estão mapeados aos processos reais da Oficina JM.
- Nenhuma operação financeira ou de estoque ocorre isolada dos processos mapeados.

---

## Fase 2 – Setup da Infraestrutura Obrigatória e Deploy Contínuo

### Objetivo
Provisionar e validar toda a stack tecnológica obrigatória (Seção 4.1) antes de codificar os módulos funcionais, garantindo deploy contínuo com login Google e conectividade ao PostgreSQL no Supabase.

### Checklist de Tarefas Acionáveis
- [ ] **Estruturar repositório GitHub:**
  - Inicializar Git no workspace local e vincular ao repositório remoto no GitHub.
  - Configurar `.gitignore` (`.venv/`, `.streamlit/secrets.toml`, `.env`, `__pycache__/`, arquivos temporários).
  - Definir estratégia de branches (`main` conectada ao Streamlit Community Cloud; branches por módulo/feature).
- [ ] **Provisionar banco PostgreSQL no Supabase:**
  - Criar projeto no Supabase (região `sa-east-1` recomendada).
  - Obter string de conexão PostgreSQL via Connection Pooler compatível com IPv4/Streamlit Community Cloud.
  - Validar conectividade via cliente SQL ou SQL Editor do Supabase.
- [ ] **Configurar Autenticação via Conta Google (Obrigatória):**
  - Configurar OAuth 2.0 no Google Cloud Console (Tela de consentimento + Client ID / Client Secret).
  - Registrar **Authorized Redirect URIs** para desenvolvimento local (`http://localhost:8501/oauth2callback`) e produção (`https://<app-oficina-jm>.streamlit.app/oauth2callback`).
  - Integrar login Google no Streamlit (via OIDC nativo `st.login("google")` com `[auth]` em `secrets.toml`, ou Google OAuth via Supabase Auth), contemplando a lista de e-mails `ADMIN` em `secrets.toml`.
- [ ] **Configurar ambiente Python local:**
  - Criar ambiente virtual (`.venv`) com Python 3.11 ou 3.12.
  - Criar `requirements.txt` com dependências fixadas (`streamlit`, `psycopg[binary]` ou `psycopg2-binary`, `sqlalchemy`, `pandas`, `plotly`, `authlib` se usar OIDC nativo).
  - Criar `.streamlit/secrets.toml` local (ignorado pelo Git) e `.streamlit/secrets.example.toml` (versionado como referência).
- [ ] **Publicar esqueleto funcional ("Walking Skeleton") no Streamlit Community Cloud:**
  - Criar `app.py` mínimo com tela de login Google → exibição do usuário logado → teste `SELECT NOW()` no PostgreSQL do Supabase.
  - Conectar o repositório no Streamlit Community Cloud, configurar `Secrets` e testar a URL pública pela Internet.

### Dependências
- Fase 1 concluída.

### Entregáveis Esperados
- Repositório GitHub configurado e sincronizado.
- Instância PostgreSQL ativa no Supabase.
- Aplicação esqueleto publicada no Streamlit Community Cloud (URL pública funcional) com login Google e conexão validada ao banco.

### Critérios de Validação
- Acesso externo em aba anônima abre a URL pública, exige autenticação via conta Google, identifica corretamente o usuário e confirma leitura/escrita no Supabase mesmo com a máquina local desligada.

---

## Fase 3 – Arquitetura de Software e Modelagem Relacional/Histórica (MER + DDL)

### Objetivo
Definir a arquitetura em camadas (Seção 5) e modelar o banco de dados relacional no PostgreSQL (Seções 4.1, 9.2.4 e 9.3) com integridade referencial rigorosa e preservação de histórico imutável para viabilizar a 2ª VA.

### Checklist de Tarefas Acionáveis
- [ ] **Criar estrutura de diretórios com separação clara de responsabilidades:**
  - `app.py`: entrada principal, autenticação obrigatória, controle de perfil RBAC e roteamento (`st.navigation`).
  - `config/`: conexão com PostgreSQL (`db.py`), autenticação/sessão (`auth.py`) e constantes/enums de domínio.
  - `database/`: scripts SQL versionados (`001_schema.sql`, `002_seed_base.sql`, `003_views_bi.sql`).
  - `repositories/`: acesso a dados (queries parametrizadas SQL e gerenciamento explícito de transações `BEGIN/COMMIT/ROLLBACK`).
  - `services/`: **regras de negócio e orquestração de integração entre módulos** (nenhuma tela UI executa SQL diretamente).
  - `ui/`: telas e componentes visuais Streamlit (formulários, tabelas, filtros, comprovantes).
  - `analytics/`: reservado para consultas agregadas, cálculos de KPIs e gráficos da 2ª VA.
  - `docs/`: documentação técnica, diagramas MER e relatórios das VAs.
- [ ] **Construir o Modelo Entidade-Relacionamento (MER) da Oficina JM:**
  - **Segurança & Auditoria:**
    - `usuarios` (`id`, `email_google` UNIQUE, `nome`, `perfil` [`ADMIN`|`ATENDENTE`|`MECANICO`], `mecanico_id` nullable, `ativo`, `created_at`, `updated_at`)
    - `audit_logs` (`id`, `usuario_id`, `modulo`, `entidade`, `registro_id`, `acao`, `payload_json`, `created_at`)
  - **Cadastros Base:**
    - `clientes` (`id`, `nome`, `cpf_cnpj` UNIQUE, `telefone`, `email`, `ativo`, `created_at`, `updated_at`)
    - `motos` (`id`, `cliente_id`, `placa` UNIQUE, `marca`, `modelo`, `ano`, `cilindrada`, `km_atual`, `ativo`, `created_at`, `updated_at`)
    - `fornecedores` (`id`, `razao_social`, `cnpj` UNIQUE, `telefone`, `email`, `ativo`, `created_at`, `updated_at`)
    - `categorias_item` (`id`, `nome` UNIQUE, `tipo` [`PECA`|`SERVICO`], `ativo`)
    - `pecas` (`id`, `sku` UNIQUE, `nome`, `categoria_id`, `localizacao_estoque`, `unidade`, `custo_medio`, `preco_venda`, `estoque_atual`, `estoque_minimo`, `ativo`, `created_at`, `updated_at`)
    - `servicos` (`id`, `nome`, `categoria_id`, `descricao`, `preco_padrao`, `tempo_estimado_min`, `ativo`, `created_at`, `updated_at`)
    - `mecanicos` (`id`, `nome`, `especialidade`, `comissao_pct`, `ativo`, `created_at`, `updated_at`)
    - `contas_financeiras` (`id`, `nome` UNIQUE, `tipo` [`CAIXA`|`BANCO`], `saldo_inicial`, `ativo`, `created_at`)
    - `categorias_financeiras` (`id`, `nome` UNIQUE, `tipo` [`RECEITA`|`DESPESA`], `ativo`)
  - **Compras:**
    - `compras` (`id`, `fornecedor_id`, `numero_nf`, `data_compra`, `data_recebimento`, `status` [`PEDIDO`|`RECEBIDA`|`CANCELADA`], `forma_pagamento`, `parcelas`, `valor_total`, `observacao`, `usuario_id`, `created_at`)
    - `compra_itens` (`id`, `compra_id`, `peca_id`, `quantidade`, `custo_unitario`, `subtotal`)
  - **Estoque (Append-Only):**
    - `movimentacoes_estoque` (`id`, `peca_id`, `tipo` [`ENTRADA_COMPRA`|`SAIDA_VENDA`|`SAIDA_OS`|`ESTORNO`|`AJUSTE_INVENTARIO`], `quantidade`, `saldo_anterior`, `saldo_posterior`, `custo_unitario_momento`, `origem_tipo`, `origem_id`, `motivo`, `usuario_id`, `created_at`)
    - `inventarios` (`id`, `data_inventario`, `observacao`, `status`, `usuario_id`, `created_at`) e `inventario_itens` (`id`, `inventario_id`, `peca_id`, `saldo_sistema`, `saldo_contado`, `diferenca`, `movimentacao_id`)
  - **Operacional (Ordens de Serviço):**
    - `ordens_servico` (`id`, `numero_os` UNIQUE, `cliente_id`, `moto_id`, `mecanico_id`, `status` [`ABERTA`|`ORCAMENTO`|`APROVADA`|`EM_EXECUCAO`|`CONCLUIDA`|`FATURADA`|`CANCELADA`], `data_abertura`, `data_aprovacao`, `data_inicio_execucao`, `data_conclusao`, `km_entrada`, `problema_relatado`, `diagnostico`, `valor_servicos`, `valor_pecas`, `desconto`, `justificativa_desconto`, `valor_total`, `eh_garantia`, `os_origem_garantia_id`, `usuario_id`, `created_at`)
    - `os_servicos` (`id`, `os_id`, `servico_id`, `quantidade`, `valor_unitario_momento`, `subtotal`)
    - `os_pecas` (`id`, `os_id`, `peca_id`, `quantidade`, `preco_unitario_momento`, `custo_unitario_momento`, `subtotal`, `baixado_estoque` BOOLEAN)
    - `os_historico_status` (`id`, `os_id`, `status_anterior`, `status_novo`, `observacao`, `usuario_id`, `created_at`)
  - **Vendas (Comercial & Faturamento Unificado):**
    - `vendas` (`id`, `numero_venda` UNIQUE, `cliente_id`, `tipo_origem` [`BALCAO`|`OS`], `os_id` nullable UNIQUE, `status` [`ORCAMENTO`|`CONCLUIDA`|`CANCELADA`], `data_venda`, `forma_pagamento` [`DINHEIRO`|`PIX`|`DEBITO`|`CREDITO`|`CREDIARIO`], `parcelas`, `valor_bruto`, `desconto`, `justificativa_desconto`, `valor_liquido`, `usuario_id`, `created_at`)
    - `venda_itens` (`id`, `venda_id`, `tipo_item` [`PECA`|`SERVICO`], `peca_id` nullable, `servico_id` nullable, `quantidade`, `preco_unitario_momento`, `custo_unitario_momento`, `subtotal`)
  - **Financeiro:**
    - `contas_pagar` (`id`, `fornecedor_id` nullable, `compra_id` nullable, `categoria_id`, `numero_parcela`, `descricao`, `data_emissao`, `data_vencimento`, `data_pagamento`, `valor_original`, `valor_pago`, `status` [`ABERTA`|`PAGA`|`VENCIDA`|`CANCELADA`], `usuario_id`, `created_at`)
    - `contas_receber` (`id`, `cliente_id`, `venda_id` nullable, `os_id` nullable, `categoria_id`, `numero_parcela`, `descricao`, `data_emissao`, `data_vencimento`, `data_recebimento`, `valor_original`, `valor_recebido`, `status` [`ABERTA`|`RECEBIDA`|`VENCIDA`|`CANCELADA`], `usuario_id`, `created_at`)
    - `conciliacoes_financeiras` (`id`, `conta_financeira_id`, `data_inicio`, `data_fim`, `saldo_sistema`, `saldo_informado`, `diferenca`, `status` [`CONCILIADO`|`COM_DIVERGENCIA`], `observacao`, `usuario_id`, `created_at`)
    - `movimentacoes_financeiras` (`id`, `conta_financeira_id`, `categoria_id`, `tipo` [`ENTRADA`|`SAIDA`], `data_movimento`, `valor`, `forma_pagamento`, `origem_tipo`, `origem_id`, `conciliado` BOOLEAN DEFAULT FALSE, `conciliacao_id` nullable, `descricao`, `usuario_id`, `created_at`)
- [ ] **Aplicar restrições de integridade e histórico no DDL PostgreSQL:**
  - Usar `PRIMARY KEY`, `FOREIGN KEY` com `ON DELETE RESTRICT` em tabelas transacionais, `UNIQUE` e `CHECK` (`quantidade > 0`, `valor >= 0`, `estoque_atual >= 0`, `desconto >= 0`).
  - Garantir snapshots (`preco_unitario_momento`, `custo_unitario_momento`) em `os_pecas`, `os_servicos` e `venda_itens`.
  - Garantir soft-delete (`ativo = FALSE`) em cadastros e imutabilidade em movimentações de estoque e financeiras (estornos sempre geram novos registros reversos).
  - Criar índices em chaves estrangeiras e colunas de data (`created_at`, `data_venda`, `data_abertura`, `data_vencimento`, `data_movimento`) para desempenho das consultas analíticas.
- [ ] **Aplicar scripts DDL e carga básica de categorias/contas no Supabase** e gerar o diagrama MER visual para `docs/`.

### Dependências
- Fases 1 e 2 concluídas.

### Entregáveis Esperados
- Estrutura de camadas criada no repositório GitHub.
- Diagrama MER completo e Dicionário de Dados.
- Scripts `database/001_schema.sql` e `database/002_seed_base.sql` executados no Supabase.

### Critérios de Validação
- Todas as tabelas transacionais possuem datas de evento, `created_at` e `usuario_id`.
- Restrições de banco bloqueiam registros órfãos, quantidades `<= 0` e saldo de estoque negativo mesmo fora da UI.
- Camadas `ui/`, `services/` e `repositories/` respeitam separação estrita de responsabilidades.

---

## Fase 4 – 1ª VA: Núcleo Base (Autenticação, Cadastros e Estoque)

### Objetivo
Implementar a fundação operacional do ERP: autenticação Google com RBAC, CRUD completo de todas as entidades cadastrais e módulo de Estoque com localização, histórico imutável e inventário.

### Checklist de Tarefas Acionáveis
- [ ] **Módulo Autenticação e Controle de Acesso:**
  - Bloquear globalmente qualquer rota no `app.py` sem sessão autenticada via Google.
  - Sincronizar/provisionar o usuário na tabela `usuarios` no login e atribuir perfil RBAC (`ADMIN`, `ATENDENTE`, `MECANICO`).
  - Restringir exibição e acesso às páginas conforme perfil (ex.: `MECANICO` não acessa Financeiro/Conciliação/Compras).
  - Exibir na sidebar usuário logado, perfil e logout; propagar `usuario_id` em todas as chamadas de serviço e registrar eventos relevantes em `audit_logs`.
- [ ] **Navegação Estruturada e Padrões de UX:**
  - Organizar menu lateral por grupos: *Cadastros*, *Operações (Compras, Estoque, Ordens de Serviço, Vendas)*, *Financeiro (CP, CR, Fluxo de Caixa, Conciliação)*, *Administração (Usuários/Logs)* e *Dashboard BI (2ª VA)*.
  - Criar utilitários de formatação (R$, datas BR, badges de status e alertas padronizados).
- [ ] **Módulo Cadastro (CRUD Completo):**
  - Implementar criação, listagem com busca/filtros, edição e inativação lógica (`ativo = FALSE`) para:
    - Clientes e Motos (vinculadas ao cliente);
    - Fornecedores;
    - Peças/Produtos (SKU, categoria, localização na prateleira/corredor, estoque mínimo, preço de venda e alerta de margem);
    - Catálogo de Serviços de Oficina;
    - Mecânicos;
    - Contas e Categorias Financeiras;
    - Gestão de Perfis de Usuários (restrita a `ADMIN`).
  - Implementar validações de unicidade (CPF/CNPJ, placa, SKU) e obrigatoriedade em `services/`.
- [ ] **Módulo Estoque:**
  - Tela de **Posição Atual de Estoque** (saldo disponível, localização física, custo médio, valor total imobilizado e badges `CRITICO`/`ATENCAO`/`OK` conforme `estoque_minimo`).
  - Tela de **Extrato de Movimentações** (histórico completo filtrável por peça, tipo de movimento, usuário e intervalo de datas).
  - Tela de **Inventário / Ajuste Controlado** (registra contagem física em `inventarios`/`inventario_itens`, calcula divergência e grava movimento `AJUSTE_INVENTARIO` com motivo obrigatório — proibida edição direta do saldo).
  - Implementar `EstoqueService.registrar_movimentacao(...)` operando dentro de transação SQL para consumo pelos módulos da Fase 5.

### Dependências
- Fase 3 concluída.

### Entregáveis Esperados
- Autenticação Google + RBAC integrada a todas as telas.
- CRUD completo de todas as entidades cadastrais funcionando no Streamlit Cloud.
- Módulo de Estoque operacional com histórico imutável, localização física e inventário.

### Critérios de Validação
- Nenhuma tela do ERP é acessível sem login Google; perfis sem permissão não visualizam nem executam ações restritas.
- Inativar cadastro usado em operações preserva integridade referencial.
- Toda alteração de quantidade de peça produz registro rastreável em `movimentacoes_estoque`.

---

## Fase 5 – 1ª VA: Módulos Transacionais Integrados (Compras, Operacional/OS, Vendas e Financeiro)

### Objetivo
Implementar todas as operações transacionais da Oficina JM garantindo **impacto real, atômico e sincronizado entre módulos** e consolidando o módulo Financeiro completo (peso 2,0 na 1ª VA).

### Checklist de Tarefas Acionáveis
- [ ] **Módulo Compras (Integração: Cadastro → Compras → Estoque + Financeiro):**
  - Criar Pedido de Compra (fornecedor, data, NF, forma de pagamento/parcelas, múltiplos itens com quantidade e custo unitário).
  - Implementar ação transacional **"Confirmar Recebimento da Compra"**:
    1. Atualiza status para `RECEBIDA` e registra `data_recebimento`;
    2. Chama `EstoqueService` para registrar `ENTRADA_COMPRA`, somar saldo e recalcular `custo_medio` ponderado (disparando aviso caso a margem de venda da peça caia abaixo de 20%);
    3. Chama `FinanceiroService` para gerar automaticamente a(s) parcela(s) em `contas_pagar` vinculadas ao `compra_id`.
  - Implementar cancelamento seguro (bloqueando cancelamento de compra já paga ou exigindo estorno explícito).
- [ ] **Módulo Operacional – Ordens de Serviço de Motos (Integração: Cadastro → OS → Estoque + Vendas + Financeiro):**
  - Abertura de OS vinculada a Cliente, Moto e Mecânico (com opção de marcar como **Garantia/Retorno** vinculando `os_origem_garantia_id` em até 90 dias).
  - Adição/edição de **Serviços** e **Peças** (com verificação de disponibilidade e regra de limite de desconto por perfil: até 10% `ATENDENTE`, >10% somente `ADMIN` com justificativa).
  - Fluxo de estados controlado (`ABERTA` → `ORCAMENTO` → `APROVADA` → `EM_EXECUCAO` → `CONCLUIDA` → `FATURADA` | `CANCELADA`) gravando **toda transição em `os_historico_status`** com timestamp e `usuario_id`.
  - Ao entrar em **`EM_EXECUCAO`** (ou incluir peça durante execução): baixar automaticamente as peças no Estoque (`SAIDA_OS`) com snapshot de preço/custo.
  - Ao **`CANCELAR`** OS com peças já baixadas: executar estorno automático no Estoque (`ESTORNO`).
  - Ao **`FATURAR`** OS concluída (transação atômica):
    1. Cria registro unificado em `vendas` (`tipo_origem = 'OS'`, `os_id`) e `venda_itens` (separando `PECA` e `SERVICO`);
    2. Gera `contas_receber` (parcelado ou liquidado à vista com entrada imediata em `movimentacoes_financeiras`);
    3. Disponibiliza **Comprovante da OS / Faturamento** formatado para conferência/impressão.
- [ ] **Módulo Vendas – Balcão e Gestão Comercial (Integração: Cadastro → Vendas → Estoque + Financeiro):**
  - Registro de **Orçamento de Balcão** (não baixa estoque nem gera financeiro) e conversão em **Venda Confirmada** (`tipo_origem = 'BALCAO'`).
  - Validação estrita de estoque disponível e regra de limite de desconto por perfil (10% / `ADMIN`).
  - Ao confirmar venda (transação atômica):
    1. Baixa automática no Estoque (`SAIDA_VENDA`) com snapshot de preço/custo;
    2. Geração automática em `contas_receber` (e entrada imediata em `movimentacoes_financeiras` quando `DINHEIRO`/`PIX`/`DEBITO`);
    3. Emissão de **Comprovante de Venda** e consulta ao histórico unificado de vendas (`BALCAO` + `OS`).
  - Implementação de **Estorno/Cancelamento de Venda** (repondo estoque via `ESTORNO` e cancelando/estornando lançamento financeiro se não conciliado).
- [ ] **Módulo Financeiro Completo (2,0 pontos dedicados na 1ª VA):**
  - **Contas a Pagar:** listagem filtrável, detecção automática de títulos `VENCIDA`, cadastro de despesas operacionais avulsas (aluguel, energia, internet, ferramentas) e liquidação (**Registrar Pagamento** → cria `SAIDA` em `movimentacoes_financeiras`).
  - **Contas a Receber:** listagem filtrável por cliente/status/origem (`OS` vs. `BALCAO`), detecção de inadimplência (`VENCIDA`) e liquidação (**Registrar Recebimento** → cria `ENTRADA` em `movimentacoes_financeiras`).
  - **Fluxo de Caixa:** visão por conta financeira e período exibindo Entradas, Saídas, Saldo Realizado e Projeção Prevista (considerando CP/CR em aberto).
  - **Conciliação Financeira:** seleção de Conta Financeira e período, listagem de movimentações não conciliadas, conferência contra `saldo_informado`, cálculo de `diferenca`, gravação em `conciliacoes_financeiras` (`CONCILIADO` ou `COM_DIVERGENCIA` com justificativa) e travamento (`conciliado = TRUE`) impedindo alterações retroativas.
- [ ] **Testes de Atomicidade e Integração entre Módulos:**
  - Validar rollback total em cenários de falha simulada (ex.: venda com 2 itens onde o 2º item não tem saldo → nenhuma peça baixada e nenhum lançamento financeiro criado).

### Dependências
- Fase 4 concluída.

### Entregáveis Esperados
- Módulos Compras, Operacional (OS), Vendas e Financeiro (CP, CR, Fluxo de Caixa e Conciliação) integrados e publicados no Streamlit Community Cloud.
- Comprovantes, estornos e travas de integridade operando sem erros críticos.

### Critérios de Validação
- Compra recebida atualiza saldo/custo médio no Estoque e cria Conta a Pagar na mesma transação.
- OS em execução e Venda de Balcão reduzem o Estoque; Faturamento/Venda gera Conta a Receber (e entrada no Caixa se à vista) automaticamente.
- Estoque negativo é impossível em qualquer fluxo.
- Saldo do Fluxo de Caixa fecha matematicamente com todas as movimentações liquidadas; lançamentos conciliados não podem ser editados.

---

## Fase 6 – 1ª VA: Massa de Dados Real, Exercícios 1 e 2, Documentação Técnica e Entrega

### Objetivo
Popular o banco através do próprio sistema com histórico realista e suficiente para análises temporais na 2ª VA, concluir os Exercícios 1 e 2, produzir a Documentação Técnica da 1ª VA e validar a apresentação oficial.

### Checklist de Tarefas Acionáveis
- [ ] **Gerar massa de dados real e consistente através do ERP (Seção 9.3):**
  - Cadastrar base coerente da Oficina JM (ex.: 15–25 clientes, 20–30 motos, 5–8 fornecedores, 25–40 peças em categorias/localizações distintas, 10–15 serviços de oficina, 3–4 mecânicos).
  - Registrar operações pelo próprio sistema distribuídas ao longo de 3 a 6 meses (selecionando a data de competência do evento no formulário e preservando `created_at` de auditoria):
    - Compras recebidas em meses diferentes (com variação de custos e fornecedores);
    - Vendas de balcão e orçamentos (incluindo conversões e cancelamentos);
    - Ordens de Serviço cobrindo todo o ciclo de status, tempos de execução distintos entre mecânicos e casos reais de retorno em garantia;
    - Despesas fixas mensais, liquidações de CP/CR, títulos vencidos propositais (inadimplência real), peças propositalmente abaixo do estoque mínimo e conciliações mensais fechadas.
- [ ] **Alocar e entregar Exercícios 1 e 2 da disciplina (2,0 pontos na 1ª VA):**
  - Reservar espaço dedicado no cronograma para resolução, revisão e submissão dos **Exercícios 1 e 2** dentro dos prazos da 1ª VA.
- [ ] **Elaborar a Documentação Técnica da 1ª VA (2,0 pontos — Seções 9.4.2 e 9.5):**
  Incluir obrigatoriamente os **6 tópicos exigidos**:
  1. **Descrição do sistema:** contextualização da Oficina JM, objetivos e escopo implementado;
  2. **Descrição dos módulos:** identificação de cada módulo, papel e relações entre módulos;
  3. **Modelo de dados:** diagrama MER completo + explicação das entidades, relacionamentos e restrições de integridade;
  4. **Integração entre módulos:** mapeamento de conexões, operações multi-módulo e fluxo de dados ponta a ponta;
  5. **Regras de negócio:** catálogo das regras (incluindo as 8 decisões da Fase 1), justificativa das validações e aderência à oficina;
  6. **Arquitetura:** justificativa técnica das camadas (`ui`, `services`, `repositories`, `database`) e da infraestrutura obrigatória.
- [ ] **Auditoria técnica e ensaio da Apresentação da 1ª VA (Seção 9.5):**
  - Rodar queries de auditoria no Supabase validando: `SUM(movimentacoes_estoque)` == `estoque_atual` e aderência total entre faturamento e lançamentos financeiros.
  - Ensaiar demonstração ao vivo na URL pública do Streamlit Cloud cobrindo os 6 itens da apresentação: Login Google → Navegação → CRUD → Compra (Estoque + CP) → OS completa (Estoque + Venda + CR + Comprovante) → Venda Balcão → Financeiro (Baixa + Fluxo de Caixa + Conciliação).

### Dependências
- Fase 5 concluída.

### Entregáveis Esperados
- ERP da Oficina JM em produção no Streamlit Community Cloud com massa de dados histórica real no Supabase.
- Exercícios 1 e 2 entregues.
- Documentação Técnica da 1ª VA finalizada em `docs/`.

### Critérios de Validação
- Todos os 6 itens de *Apresentação do Sistema* e os 6 itens de *Documento Técnico* (Seção 9.5) cumpridos integralmente.
- Zero erros críticos, zero módulos isolados e consistência 100% auditada no PostgreSQL.

---

## Pontos Críticos de Integração 1ª VA → 2ª VA (Prevenção de Retrabalho no BI)

Para que a construção do BI na 2ª VA ocorra sem refatoração de banco ou recriação de dados, estes **7 pontos** precisam permanecer íntegros desde a 1ª VA:

1. **Proibição de sobrescrita histórica:** alterações futuras em `pecas.preco_venda` ou `pecas.custo_medio` nunca podem alterar vendas/OS passadas — uso obrigatório de `preco_unitario_momento` e `custo_unitario_momento` nos itens para cálculo fiel de Margem Bruta.
2. **Temporalidade dupla:** manter sempre a data de negócio (`data_venda`, `data_abertura`, `data_conclusao`, `data_vencimento`, `data_movimento`) separada de `created_at`, viabilizando séries temporais, lead time e aging.
3. **Log de transições da OS (`os_historico_status`):** indispensável para medir tempo médio em cada etapa e identificar gargalos operacionais.
4. **Rastreabilidade de origem (`origem_tipo` + `origem_id`):** garante no BI a separação exata entre *Receita de Peças (Balcão)*, *Receita de Peças (OS)*, *Receita de Serviços*, *CMV* e *Despesas Fixas*.
5. **Proibição de dados externos ou simulados na 2ª VA (Seção 10.3.1):** toda a riqueza analítica (sazonalidade, rupturas, inadimplência, produtividade por mecânico, garantias) deve existir no PostgreSQL gerada legitimamente pelas telas do ERP na Fase 6.
6. **Domínios padronizados (FKs e CHECKs):** evitar campos de texto livre em categorias, formas de pagamento e status para garantir agrupamentos (`GROUP BY`) limpos no BI.
7. **Extensibilidade no mesmo aplicativo:** o módulo `analytics/` pluga diretamente na navegação existente da 1ª VA compartilhando autenticação e pool de conexão do Supabase.

---

## Fase 7 – 2ª VA: Modelagem Analítica e Construção do Módulo de BI / Dashboard

### Objetivo
Incorporar o módulo analítico (BI / Dashboard) integrado à navegação do ERP existente, conectado **exclusivamente** ao PostgreSQL populado na 1ª VA, com KPIs auditados, filtros interativos e atualização em tempo real.

### Checklist de Tarefas Acionáveis
- [ ] **Implementar Modelagem Analítica via SQL Views (`database/003_views_bi.sql`):**
  - `vw_bi_faturamento_detalhado`: receitas, descontos, CMV e margem bruta segregados por período, origem (`OS` vs. `BALCAO`) e tipo de item (`PECA` vs. `SERVICO`).
  - `vw_bi_fluxo_caixa_mensal`: entradas, saídas, saldo mensal/acumulado e composição de despesas por categoria.
  - `vw_bi_inadimplencia_cr`: títulos em aberto, vencidos, dias em atraso (aging) e taxa de inadimplência.
  - `vw_bi_desempenho_os`: volume por status, lead time médio por etapa (`os_historico_status`), taxa de aprovação de orçamentos, produtividade/receita por mecânico e índice de retorno em garantia.
  - `vw_bi_estoque_curva_abc`: ranking Pareto (Curva ABC) de peças por faturamento/margem, giro de estoque e lista de itens em ruptura (`CRITICO`/`ATENCAO`).
  - `vw_bi_compras_fornecedores`: volume financeiro comprado por fornecedor e evolução do custo médio de peças-chave.
- [ ] **Consolidar o Catálogo de KPIs da Oficina JM (2,0 pontos na 2ª VA):**
  - **Financeiro:** Faturamento Bruto/Líquido, Receita Serviços vs. Peças (%), Margem Bruta (R$ e %), Resultado de Caixa Mensal, Ticket Médio (Geral, OS e Balcão), Taxa de Inadimplência (%) e Total Vencido.
  - **Operacional (Oficina):** Volume de OS por Status, Lead Time Médio de OS (abertura → conclusão), Taxa de Conversão de Orçamentos (%), Produtividade e Faturamento por Mecânico, Taxa de Retorno/Garantia (%).
  - **Estoque & Compras:** Capital Imobilizado em Estoque (R$), Peças Abaixo do Mínimo / Ruptura, Curva ABC (Top Peças), Concentração de Compras por Fornecedor.
- [ ] **Implementar camada de consultas analíticas (`analytics/queries.py` e `analytics/kpis.py`):**
  - Ler diretamente das views do Supabase (zero arquivos externos/CSVs/dados mockados).
  - Invalidar cache (`st.cache_data.clear()`) após cada operação transacional no ERP para comprovar atualização em tempo real.
- [ ] **Construir o Dashboard Interativo integrado ao ERP (`ui/dashboard.py`):**
  - Organizar em abas gerenciais: *Visão Executiva*, *Financeiro*, *Operacional (Oficina)* e *Estoque & Compras*.
  - Disponibilizar filtros dinâmicos (Período, Origem OS/Balcão, Mecânico, Categoria de Peça) com tratamento elegante para períodos sem dados.
  - Implementar visualizações Plotly adequadas a cada análise: cards `st.metric` com variação temporal, linhas/áreas de evolução mensal, barras comparativas (Peças vs. Serviços; Mecânicos), gráfico Pareto/ABC e tabelas de ação imediata (peças em ruptura e títulos vencidos).
- [ ] **Executar Teste de Integração em Tempo Real:**
  - Registrar uma venda ou faturar uma OS no ERP → abrir o Dashboard → validar atualização imediata nos KPIs e gráficos.

### Dependências
- Fase 6 concluída.

### Entregáveis Esperados
- Script `database/003_views_bi.sql` implantado no Supabase.
- Módulo Dashboard BI integrado e publicado no Streamlit Community Cloud.

### Critérios de Validação
- 100% dos KPIs coincidem exatamente com conferência SQL direta no banco transacional.
- Zero uso de fontes externas ou simuladas.
- Navegação fluida entre ERP e Dashboard sem erros críticos.

---

## Fase 8 – 2ª VA: Análise Gerencial, Recomendações, Exercício 3, Documentação Analítica e Entrega Final

### Objetivo
Realizar a interpretação gerencial obrigatória dos dados (Seção 10.2.3), propor decisões de negócio fundamentadas para a Oficina JM, entregar o Exercício 3 e finalizar a Documentação Analítica e a Apresentação da 2ª VA.

### Checklist de Tarefas Acionáveis
- [ ] **Realizar Análise e Interpretação Obrigatória dos Resultados (1,0 ponto + insumo da documentação):**
  - Interpretar os dados reais da Oficina JM respondendo perguntas gerenciais:
    - *Financeiro:* qual linha gera mais receita vs. maior margem (Serviços ou Peças)? Existe descasamento de caixa ou aumento de inadimplência no crediário?
    - *Operacional:* em qual status as OS ficam represadas? Há disparidade de produtividade ou taxa de garantia entre mecânicos?
    - *Estoque e Compras:* quais peças classe A estão em risco de ruptura? Há capital imobilizado em itens sem giro? Algum fornecedor elevou custos comprimindo a margem?
  - Documentar explicitamente **padrões, tendências e desvios/problemas** observados nos gráficos reais.
- [ ] **Formular Recomendações Acionáveis para Tomada de Decisão:**
  - Vincular cada problema/padrão identificado a uma ação concreta e mensurável (ex.: ajuste de estoque mínimo para itens classe A, exigência de sinal em OS de alto valor para reduzir inadimplência, revisão de tabela de preços para peças com compressão de margem, treinamento/balanceamento de OS entre mecânicos, evoluções no processo/ERP).
- [ ] **Alocar e entregar Exercício 3 da disciplina (2,0 pontos na 2ª VA):**
  - Reservar espaço dedicado no cronograma para resolução, revisão e submissão do **Exercício 3** dentro do prazo da 2ª VA.
- [ ] **Elaborar a Documentação Analítica da 2ª VA (2,0 pontos — Seções 10.3.3 e 10.4):**
  Incluir obrigatoriamente os **3 capítulos exigidos**:
  1. **Descrição dos indicadores:** definição de cada KPI, fórmula/origem SQL, explicação do que mede e relação com a Oficina JM;
  2. **Análise dos resultados:** interpretação fundamentada dos dados (com capturas de tela reais do dashboard publicado), problemas/padrões/tendências identificados e impacto no desempenho da oficina;
  3. **Recomendações:** ações propostas baseadas nos dados, sugestões de melhoria para processos/sistema e justificativa das decisões.
- [ ] **Preparar e ensaiar Apresentação Final da 2ª VA (Seção 10.4):**
  - Roteiro ao vivo no Streamlit Cloud cobrindo os 6 itens exigidos: Dashboard funcional → Prova de integração direta com a 1ª VA (inserir 1 operação real ao vivo e mostrar o KPI mudar) → KPIs → Visualizações → Navegação → Interpretação gerencial e recomendações.

### Dependências
- Fase 7 concluída.

### Entregáveis Esperados
- Sistema completo (ERP + BI integrado) em produção no Streamlit Community Cloud.
- Exercício 3 entregue.
- Documentação Analítica da 2ª VA finalizada em `docs/`.
- Apresentação da 2ª VA ensaiada e validada.

### Critérios de Validação
- Todos os itens de *Apresentação do Dashboard* e *Documento de Análise* (Seção 10.4) atendidos integralmente.
- Cada recomendação está ancorada em indicadores e evidências reais do banco da 1ª VA, fechando o ciclo **Operações → Dados → Decisão**.

---

## Matriz Final de Validação, Restrições Eliminatórias e Rubricas

### 1. Verificação de Restrições Eliminatórias (Seções 9.2.6 e 10.3.1)
Qualquer falha nos itens abaixo bloqueia a entrega até correção:

- [ ] **Zero módulos isolados:** todos os módulos consomem `Cadastro`, respeitam `Autenticação` e propagam efeitos entre si.
- [ ] **Impacto real entre operações:** Compras, Vendas e OS atualizam Estoque e Financeiro automaticamente na mesma transação.
- [ ] **Consistência absoluta dos dados:** saldos de Estoque e Financeiro fecham exatamente com os extratos de movimentações; histórico preservado sem sobrescrita.
- [ ] **Aderência total ao contexto:** telas, regras e KPIs representam fielmente a **Oficina JM** (manutenção de motos + comércio de peças).
- [ ] **Zero dados externos/simulados no BI:** dashboard consulta exclusivamente o PostgreSQL populado na 1ª VA.
- [ ] **Infraestrutura obrigatória ativa:** Python + Streamlit + PostgreSQL (Supabase) + Login Google + GitHub + URL pública no Streamlit Community Cloud.

### 2. Checklist Alinhado às Rubricas de Pontuação

| Avaliação | Critério (PDF) | Peso | Evidência de Aceite no Plano |
| :--- | :--- | :---: | :--- |
| **1ª VA** | Sistema funcional e UX | **3,0** | Navegação limpa, Login Google + RBAC, CRUD completo, fluxo integrado OS/Vendas/Compras/Estoque sem erros críticos (Fases 4–6) |
| **1ª VA** | Módulo financeiro | **2,0** | Contas a Pagar, Contas a Receber, Fluxo de Caixa e Conciliação alimentados automaticamente pelas operações (Fase 5) |
| **1ª VA** | Banco de dados | **1,0** | MER normalizado no PostgreSQL/Supabase, FKs/CHECKs, transações atômicas e histórico/timestamps sem sobrescrita (Fase 3) |
| **1ª VA** | Documentação técnica | **2,0** | 6 seções obrigatórias: Descrição, Módulos, MER, Integração, Regras de Negócio e Arquitetura (Fase 6) |
| **1ª VA** | Exercícios 1 e 2 | **2,0** | Espaço reservado e entrega validada dos Exercícios 1 e 2 (Fase 6) |
| **2ª VA** | Dashboard funcional e UX | **3,0** | Módulo BI integrado à navegação, conectado direto ao Supabase, filtros funcionais e atualização em tempo real (Fase 7) |
| **2ª VA** | Indicadores (KPIs) | **2,0** | Views SQL e KPIs aderentes à Oficina JM (Financeiro, OS, Estoque/Compras) com cálculos auditados (Fase 7) |
| **2ª VA** | Análise dos dados | **1,0** | Identificação concreta de padrões, desvios e proposição de melhorias fundamentadas (Fase 8) |
| **2ª VA** | Documentação analítica | **2,0** | 3 capítulos obrigatórios: Descrição dos Indicadores, Análise dos Resultados e Recomendações (Fase 8) |
| **2ª VA** | Exercício 3 | **2,0** | Espaço reservado e entrega validada do Exercício 3 (Fase 8) |
