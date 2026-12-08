# Modelo Entidade-Relacionamento (MER) e Dicionário de Dados – Oficina JM

**SGBD:** PostgreSQL (hospedado no Supabase)  
**Scripts de Origem:** `database/001_schema.sql` e `database/002_seed_base.sql`  
**Total de Tabelas:** 26 tabelas normalizadas com integridade referencial, controle de histórico imutável e suporte direto à camada de BI (2ª VA).

---

## 1. Diagrama Entidade-Relacionamento (MER)

```mermaid
erDiagram
    MECANICOS ||--o{ USUARIOS : "pode_vincular"
    USUARIOS ||--o{ AUDIT_LOGS : "registra"

    CLIENTES ||--o{ MOTOS : "possui"
    CATEGORIAS_ITEM ||--o{ PECAS : "classifica"
    CATEGORIAS_ITEM ||--o{ SERVICOS : "classifica"

    FORNECEDORES ||--o{ COMPRAS : "fornece"
    USUARIOS ||--o{ COMPRAS : "registra"
    COMPRAS ||--|{ COMPRA_ITENS : "contem"
    PECAS ||--o{ COMPRA_ITENS : "adquirida_em"

    PECAS ||--o{ MOVIMENTACOES_ESTOQUE : "movimenta"
    USUARIOS ||--o{ MOVIMENTACOES_ESTOQUE : "executa"
    USUARIOS ||--o{ INVENTARIOS : "realiza"
    INVENTARIOS ||--|{ INVENTARIO_ITENS : "confere"
    PECAS ||--o{ INVENTARIO_ITENS : "conferida_em"
    MOVIMENTACOES_ESTOQUE ||--o| INVENTARIO_ITENS : "ajusta"

    CLIENTES ||--o{ ORDENS_SERVICO : "solicita"
    MOTOS ||--o{ ORDENS_SERVICO : "atendida_em"
    MECANICOS ||--o{ ORDENS_SERVICO : "executa"
    ORDENS_SERVICO ||--o{ ORDENS_SERVICO : "garantia_de"
    ORDENS_SERVICO ||--o{ OS_SERVICOS : "inclui"
    SERVICOS ||--o{ OS_SERVICOS : "aplicado_em"
    ORDENS_SERVICO ||--o{ OS_PECAS : "consome"
    PECAS ||--o{ OS_PECAS : "aplicada_em"
    ORDENS_SERVICO ||--|{ OS_HISTORICO_STATUS : "rastreia"

    CLIENTES ||--o{ VENDAS : "compra"
    ORDENS_SERVICO ||--o| VENDAS : "faturada_em"
    VENDAS ||--|{ VENDA_ITENS : "contem"
    PECAS ||--o{ VENDA_ITENS : "vendida_em"
    SERVICOS ||--o{ VENDA_ITENS : "faturado_em"

    FORNECEDORES ||--o{ CONTAS_PAGAR : "credor"
    COMPRAS ||--o{ CONTAS_PAGAR : "gera"
    CATEGORIAS_FINANCEIRAS ||--o{ CONTAS_PAGAR : "classifica"

    CLIENTES ||--o{ CONTAS_RECEBER : "devedor"
    VENDAS ||--o{ CONTAS_RECEBER : "gera"
    ORDENS_SERVICO ||--o{ CONTAS_RECEBER : "vincula"
    CATEGORIAS_FINANCEIRAS ||--o{ CONTAS_RECEBER : "classifica"

    CONTAS_FINANCEIRAS ||--o{ MOVIMENTACOES_FINANCEIRAS : "recebe"
    CATEGORIAS_FINANCEIRAS ||--o{ MOVIMENTACOES_FINANCEIRAS : "classifica"
    CONTAS_FINANCEIRAS ||--o{ CONCILIACOES_FINANCEIRAS : "concilia"
    CONCILIACOES_FINANCEIRAS ||--o{ MOVIMENTACOES_FINANCEIRAS : "trava_lote"
```

---

## 2. Dicionário de Entidades por Módulo

### 2.1 Segurança, RBAC e Auditoria
| Tabela | Finalidade | Regras e Integridade |
| :--- | :--- | :--- |
| `usuarios` | Usuários autenticados via conta Google e perfil RBAC (`ADMIN`, `ATENDENTE`, `MECANICO`). | `email_google` UNIQUE; FK opcional para `mecanicos`. |
| `mecanicos` | Cadastro dos mecânicos da oficina com especialidade e comissão (%). | `comissao_pct` entre 0 e 100; soft-delete (`ativo`). |
| `audit_logs` | Trilha de auditoria append-only de eventos relevantes por módulo e usuário. | Payload em `JSONB`; imutável com `created_at`. |

### 2.2 Cadastros Base
| Tabela | Finalidade | Regras e Integridade |
| :--- | :--- | :--- |
| `clientes` | Clientes de manutenção (OS) e balcão de peças. | `cpf_cnpj` UNIQUE; soft-delete (`ativo`). |
| `motos` | Motocicletas pertencentes aos clientes (placa, marca, modelo, ano, km). | `placa` UNIQUE; `cliente_id` obrigatório (`ON DELETE RESTRICT`). |
| `fornecedores` | Distribuidores e fornecedores de peças/insumos. | `cnpj` UNIQUE; soft-delete (`ativo`). |
| `categorias_item` | Classificação padronizada para `PECA` e `SERVICO`. | `UNIQUE (nome, tipo)` evita fragmentação no BI. |
| `pecas` | Catálogo de peças com SKU, localização física, custo médio, preço e saldos. | `sku` UNIQUE; `CHECK (estoque_atual >= 0)` bloqueia saldo negativo no SGBD. |
| `servicos` | Catálogo de mão de obra/serviços da oficina com tempo estimado e preço padrão. | `nome` UNIQUE; `tempo_estimado_min > 0`. |
| `contas_financeiras` | Contas de movimentação (`CAIXA` ou `BANCO`) com saldo inicial. | `nome` UNIQUE; base para Fluxo de Caixa e Conciliação. |
| `categorias_financeiras` | Plano de contas simplificado (`RECEITA` ou `DESPESA`). | `UNIQUE (nome, tipo)` padroniza agrupamentos financeiros no BI. |

### 2.3 Compras
| Tabela | Finalidade | Regras e Integridade |
| :--- | :--- | :--- |
| `compras` | Pedidos e recebimentos de peças de fornecedores (`PEDIDO`, `RECEBIDA`, `CANCELADA`). | Gera entrada em `movimentacoes_estoque`, recálculo de `custo_medio` e títulos em `contas_pagar`. |
| `compra_itens` | Itens de peça adquiridos em cada compra (`quantidade`, `custo_unitario`, `subtotal`). | `quantidade > 0`; `custo_unitario >= 0`. |

### 2.4 Estoque (Append-Only e Inventário)
| Tabela | Finalidade | Regras e Integridade |
| :--- | :--- | :--- |
| `movimentacoes_estoque` | Histórico imutável de toda entrada/saída (`ENTRADA_COMPRA`, `SAIDA_VENDA`, `SAIDA_OS`, `ESTORNO`, `AJUSTE_INVENTARIO`). | Registra `saldo_anterior`, `saldo_posterior`, `custo_unitario_momento`, `origem_tipo`, `origem_id` e `usuario_id`. |
| `inventarios` | Cabeçalho das conferências físicas de estoque realizadas. | Exige `observacao` obrigatória e rastreia `usuario_id`. |
| `inventario_itens` | Diferenças apuradas por peça (`saldo_sistema`, `saldo_contado`, `diferenca`). | Vincula-se à movimentação de ajuste gerada (`movimentacao_id`). |

### 2.5 Operacional (Ordens de Serviço de Motos)
| Tabela | Finalidade | Regras e Integridade |
| :--- | :--- | :--- |
| `ordens_servico` | Ciclo completo de manutenção de motocicletas (`ABERTA` → `ORCAMENTO` → `APROVADA` → `EM_EXECUCAO` → `CONCLUIDA` → `FATURADA` \| `CANCELADA`). | Suporta garantia/retorno (`eh_garantia`, `os_origem_garantia_id`), timestamps de etapas e controle de desconto. |
| `os_servicos` | Serviços de mão de obra aplicados à OS. | Grava snapshot `valor_unitario_momento`. |
| `os_pecas` | Peças utilizadas na OS com controle `baixado_estoque`. | Grava snapshots `preco_unitario_momento` e `custo_unitario_momento`; baixa ocorre em `EM_EXECUCAO`. |
| `os_historico_status` | Log temporal de todas as mudanças de status da OS. | Base direta na 2ª VA para Lead Time e detecção de gargalos por etapa. |

### 2.6 Vendas (Balcão + Faturamento Unificado de OS)
| Tabela | Finalidade | Regras e Integridade |
| :--- | :--- | :--- |
| `vendas` | Orçamentos, vendas de balcão e faturamento unificado de OS (`tipo_origem = 'BALCAO' \| 'OS'`). | `CHECK` garante que `OS` possui `os_id` único e `BALCAO` possui `os_id IS NULL`. |
| `venda_itens` | Itens faturados segregados em `PECA` ou `SERVICO`. | Snapshots `preco_unitario_momento` e `custo_unitario_momento` para cálculo fiel de Margem Bruta na 2ª VA. |

### 2.7 Financeiro (CP, CR, Fluxo de Caixa e Conciliação)
| Tabela | Finalidade | Regras e Integridade |
| :--- | :--- | :--- |
| `contas_pagar` | Obrigações com fornecedores (oriundas de Compras) e despesas operacionais avulsas. | Controle de parcelas (`1/3`, `2/3`...), vencimento e status (`ABERTA`, `PAGA`, `VENCIDA`, `CANCELADA`). |
| `contas_receber` | Recebíveis gerados por Vendas de Balcão e OS faturadas. | À vista nasce `RECEBIDA`; a prazo (`CREDITO`/`CREDIARIO`) nasce `ABERTA` por parcela. |
| `movimentacoes_financeiras` | Extrato real do Fluxo de Caixa (`ENTRADA` e `SAIDA`) por conta financeira. | Trigger `trg_proteger_mov_fin_conciliada` bloqueia `UPDATE`/`DELETE` após `conciliado = TRUE`. |
| `conciliacoes_financeiras` | Fechamentos de conciliação comparando `saldo_sistema` vs. `saldo_informado` por conta e período. | Apura `diferenca` e registra status `CONCILIADO` ou `COM_DIVERGENCIA`. |

---

## 3. Garantias de Integridade e Preservação Histórica (Preparação para 2ª VA)

1. **Zero sobrescrita de preços/custos históricos:** todas as tabelas de itens (`os_pecas`, `os_servicos`, `venda_itens`, `movimentacoes_estoque`) armazenam snapshots monetários do momento da transação.
2. **Estornos sem exclusão:** cancelamentos de vendas ou OS não apagam histórico; geram lançamentos reversos (`ESTORNO`) preservando rastreabilidade completa.
3. **Proteção em nível de SGBD:** `CHECK (estoque_atual >= 0)`, `ON DELETE RESTRICT` em entidades referenciadas e trigger que impede alteração de movimentações financeiras já conciliadas.
4. **Temporalidade completa:** toda operação armazena data de competência do negócio (`data_compra`, `data_venda`, `data_abertura`, `data_conclusao`, `data_vencimento`, `data_movimento`) + timestamp técnico (`created_at`), com índices prontos para consultas agregadas da 2ª VA.
