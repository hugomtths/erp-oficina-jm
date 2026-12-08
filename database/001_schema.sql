-- ==============================================================================
-- ERP & BI - OFICINA JM (Manutenção de Motocicletas & Comércio de Peças)
-- Script 001: Schema Relacional Completo, Integridade e Histórico Imutável
-- SGBD: PostgreSQL (Supabase)
-- ==============================================================================

BEGIN;

-- ------------------------------------------------------------------------------
-- FUNÇÕES AUXILIARES DE INTEGRIDADE E AUDITORIA
-- ------------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION fn_set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE FUNCTION fn_proteger_movimentacao_conciliada()
RETURNS TRIGGER AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        IF OLD.conciliado = TRUE THEN
            RAISE EXCEPTION 'Movimentação financeira conciliada (ID %) não pode ser removida.', OLD.id;
        END IF;
        RETURN OLD;
    END IF;

    IF TG_OP = 'UPDATE' THEN
        IF OLD.conciliado = TRUE THEN
            RAISE EXCEPTION 'Movimentação financeira conciliada (ID %) não pode ser alterada.', OLD.id;
        END IF;
        RETURN NEW;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ------------------------------------------------------------------------------
-- 1. SEGURANÇA, CONTROLE DE ACESSO (RBAC) E AUDITORIA
-- ------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS mecanicos (
    id              BIGSERIAL PRIMARY KEY,
    nome            VARCHAR(120) NOT NULL,
    telefone        VARCHAR(30),
    especialidade   VARCHAR(100),
    comissao_pct    NUMERIC(5,2) NOT NULL DEFAULT 0.00 CHECK (comissao_pct >= 0 AND comissao_pct <= 100),
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS usuarios (
    id              BIGSERIAL PRIMARY KEY,
    email_google    VARCHAR(255) NOT NULL UNIQUE,
    nome            VARCHAR(150) NOT NULL,
    perfil          VARCHAR(20) NOT NULL DEFAULT 'ATENDENTE'
                    CHECK (perfil IN ('ADMIN', 'ATENDENTE', 'MECANICO')),
    mecanico_id     BIGINT REFERENCES mecanicos(id) ON DELETE RESTRICT,
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    ultimo_login_at TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id              BIGSERIAL PRIMARY KEY,
    usuario_id      BIGINT REFERENCES usuarios(id) ON DELETE RESTRICT,
    modulo          VARCHAR(40) NOT NULL,
    entidade        VARCHAR(60) NOT NULL,
    registro_id     BIGINT,
    acao            VARCHAR(40) NOT NULL,
    payload_json    JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ------------------------------------------------------------------------------
-- 2. CADASTROS BASE (ENTIDADES CENTRAIS DO DOMÍNIO OFICINA JM)
-- ------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS clientes (
    id              BIGSERIAL PRIMARY KEY,
    nome            VARCHAR(150) NOT NULL,
    cpf_cnpj        VARCHAR(20) UNIQUE,
    telefone        VARCHAR(30) NOT NULL,
    email           VARCHAR(255),
    endereco        VARCHAR(255),
    observacoes     TEXT,
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS motos (
    id              BIGSERIAL PRIMARY KEY,
    cliente_id      BIGINT NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    placa           VARCHAR(10) NOT NULL UNIQUE,
    marca           VARCHAR(60) NOT NULL,
    modelo          VARCHAR(80) NOT NULL,
    ano             INTEGER CHECK (ano IS NULL OR (ano >= 1950 AND ano <= 2100)),
    cilindrada      INTEGER CHECK (cilindrada IS NULL OR cilindrada > 0),
    cor             VARCHAR(40),
    km_atual        INTEGER NOT NULL DEFAULT 0 CHECK (km_atual >= 0),
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS fornecedores (
    id              BIGSERIAL PRIMARY KEY,
    razao_social    VARCHAR(150) NOT NULL,
    nome_fantasia   VARCHAR(150),
    cnpj            VARCHAR(20) UNIQUE,
    telefone        VARCHAR(30),
    email           VARCHAR(255),
    endereco        VARCHAR(255),
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS categorias_item (
    id              BIGSERIAL PRIMARY KEY,
    nome            VARCHAR(80) NOT NULL,
    tipo            VARCHAR(20) NOT NULL CHECK (tipo IN ('PECA', 'SERVICO')),
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (nome, tipo)
);

CREATE TABLE IF NOT EXISTS pecas (
    id                  BIGSERIAL PRIMARY KEY,
    sku                 VARCHAR(40) NOT NULL UNIQUE,
    nome                VARCHAR(150) NOT NULL,
    categoria_id        BIGINT NOT NULL REFERENCES categorias_item(id) ON DELETE RESTRICT,
    marca               VARCHAR(80),
    localizacao_estoque VARCHAR(60) NOT NULL DEFAULT 'GERAL',
    unidade             VARCHAR(15) NOT NULL DEFAULT 'UN',
    custo_medio         NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (custo_medio >= 0),
    preco_venda         NUMERIC(12,2) NOT NULL CHECK (preco_venda >= 0),
    estoque_atual       INTEGER NOT NULL DEFAULT 0 CHECK (estoque_atual >= 0),
    estoque_minimo      INTEGER NOT NULL DEFAULT 5 CHECK (estoque_minimo >= 0),
    ativo               BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS servicos (
    id                  BIGSERIAL PRIMARY KEY,
    nome                VARCHAR(150) NOT NULL UNIQUE,
    categoria_id        BIGINT NOT NULL REFERENCES categorias_item(id) ON DELETE RESTRICT,
    descricao           TEXT,
    preco_padrao        NUMERIC(12,2) NOT NULL CHECK (preco_padrao >= 0),
    tempo_estimado_min  INTEGER NOT NULL DEFAULT 60 CHECK (tempo_estimado_min > 0),
    ativo               BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS contas_financeiras (
    id              BIGSERIAL PRIMARY KEY,
    nome            VARCHAR(100) NOT NULL UNIQUE,
    tipo            VARCHAR(20) NOT NULL CHECK (tipo IN ('CAIXA', 'BANCO')),
    saldo_inicial   NUMERIC(12,2) NOT NULL DEFAULT 0.00,
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS categorias_financeiras (
    id              BIGSERIAL PRIMARY KEY,
    nome            VARCHAR(100) NOT NULL,
    tipo            VARCHAR(20) NOT NULL CHECK (tipo IN ('RECEITA', 'DESPESA')),
    ativo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (nome, tipo)
);

-- ------------------------------------------------------------------------------
-- 3. MÓDULO COMPRAS
-- ------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS compras (
    id                  BIGSERIAL PRIMARY KEY,
    fornecedor_id       BIGINT NOT NULL REFERENCES fornecedores(id) ON DELETE RESTRICT,
    numero_nf           VARCHAR(50),
    data_compra         DATE NOT NULL DEFAULT CURRENT_DATE,
    data_recebimento    DATE,
    status              VARCHAR(20) NOT NULL DEFAULT 'PEDIDO'
                        CHECK (status IN ('PEDIDO', 'RECEBIDA', 'CANCELADA')),
    forma_pagamento     VARCHAR(20) NOT NULL DEFAULT 'BOLETO'
                        CHECK (forma_pagamento IN ('DINHEIRO', 'PIX', 'DEBITO', 'CREDITO', 'BOLETO', 'TRANSFERENCIA')),
    parcelas            INTEGER NOT NULL DEFAULT 1 CHECK (parcelas >= 1 AND parcelas <= 24),
    valor_total         NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    observacao          TEXT,
    usuario_id          BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS compra_itens (
    id              BIGSERIAL PRIMARY KEY,
    compra_id       BIGINT NOT NULL REFERENCES compras(id) ON DELETE CASCADE,
    peca_id         BIGINT NOT NULL REFERENCES pecas(id) ON DELETE RESTRICT,
    quantidade      INTEGER NOT NULL CHECK (quantidade > 0),
    custo_unitario  NUMERIC(12,2) NOT NULL CHECK (custo_unitario >= 0),
    subtotal        NUMERIC(12,2) NOT NULL CHECK (subtotal >= 0)
);

-- ------------------------------------------------------------------------------
-- 4. MÓDULO ESTOQUE (HISTÓRICO IMUTÁVEL APPEND-ONLY + INVENTÁRIO)
-- ------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
    id                      BIGSERIAL PRIMARY KEY,
    peca_id                 BIGINT NOT NULL REFERENCES pecas(id) ON DELETE RESTRICT,
    tipo                    VARCHAR(30) NOT NULL
                            CHECK (tipo IN ('ENTRADA_COMPRA', 'SAIDA_VENDA', 'SAIDA_OS', 'ESTORNO', 'AJUSTE_INVENTARIO')),
    direcao                 VARCHAR(10) NOT NULL CHECK (direcao IN ('ENTRADA', 'SAIDA')),
    quantidade              INTEGER NOT NULL CHECK (quantidade > 0),
    saldo_anterior          INTEGER NOT NULL CHECK (saldo_anterior >= 0),
    saldo_posterior         INTEGER NOT NULL CHECK (saldo_posterior >= 0),
    custo_unitario_momento  NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (custo_unitario_momento >= 0),
    origem_tipo             VARCHAR(30) NOT NULL
                            CHECK (origem_tipo IN ('COMPRA', 'VENDA', 'OS', 'INVENTARIO', 'ESTORNO')),
    origem_id               BIGINT,
    motivo                  TEXT,
    data_movimento          DATE NOT NULL DEFAULT CURRENT_DATE,
    usuario_id              BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inventarios (
    id              BIGSERIAL PRIMARY KEY,
    data_inventario DATE NOT NULL DEFAULT CURRENT_DATE,
    observacao      TEXT NOT NULL,
    status          VARCHAR(20) NOT NULL DEFAULT 'CONCLUIDO'
                    CHECK (status IN ('CONCLUIDO')),
    usuario_id      BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inventario_itens (
    id              BIGSERIAL PRIMARY KEY,
    inventario_id   BIGINT NOT NULL REFERENCES inventarios(id) ON DELETE CASCADE,
    peca_id         BIGINT NOT NULL REFERENCES pecas(id) ON DELETE RESTRICT,
    saldo_sistema   INTEGER NOT NULL CHECK (saldo_sistema >= 0),
    saldo_contado   INTEGER NOT NULL CHECK (saldo_contado >= 0),
    diferenca       INTEGER NOT NULL,
    movimentacao_id BIGINT REFERENCES movimentacoes_estoque(id) ON DELETE RESTRICT
);

-- ------------------------------------------------------------------------------
-- 5. MÓDULO OPERACIONAL (ORDENS DE SERVIÇO DE MOTOS)
-- ------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS ordens_servico (
    id                      BIGSERIAL PRIMARY KEY,
    numero_os               VARCHAR(30) NOT NULL UNIQUE,
    cliente_id              BIGINT NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    moto_id                 BIGINT NOT NULL REFERENCES motos(id) ON DELETE RESTRICT,
    mecanico_id             BIGINT REFERENCES mecanicos(id) ON DELETE RESTRICT,
    status                  VARCHAR(20) NOT NULL DEFAULT 'ABERTA'
                            CHECK (status IN ('ABERTA', 'ORCAMENTO', 'APROVADA', 'EM_EXECUCAO', 'CONCLUIDA', 'FATURADA', 'CANCELADA')),
    data_abertura           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    data_aprovacao          TIMESTAMPTZ,
    data_inicio_execucao    TIMESTAMPTZ,
    data_conclusao          TIMESTAMPTZ,
    km_entrada              INTEGER NOT NULL DEFAULT 0 CHECK (km_entrada >= 0),
    problema_relatado       TEXT NOT NULL,
    diagnostico             TEXT,
    valor_servicos          NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_servicos >= 0),
    valor_pecas             NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_pecas >= 0),
    desconto                NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (desconto >= 0),
    justificativa_desconto  TEXT,
    valor_total             NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_total >= 0),
    eh_garantia             BOOLEAN NOT NULL DEFAULT FALSE,
    os_origem_garantia_id   BIGINT REFERENCES ordens_servico(id) ON DELETE RESTRICT,
    usuario_id              BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (NOT eh_garantia OR os_origem_garantia_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS os_servicos (
    id                      BIGSERIAL PRIMARY KEY,
    os_id                   BIGINT NOT NULL REFERENCES ordens_servico(id) ON DELETE CASCADE,
    servico_id              BIGINT NOT NULL REFERENCES servicos(id) ON DELETE RESTRICT,
    quantidade              INTEGER NOT NULL DEFAULT 1 CHECK (quantidade > 0),
    valor_unitario_momento  NUMERIC(12,2) NOT NULL CHECK (valor_unitario_momento >= 0),
    subtotal                NUMERIC(12,2) NOT NULL CHECK (subtotal >= 0),
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS os_pecas (
    id                      BIGSERIAL PRIMARY KEY,
    os_id                   BIGINT NOT NULL REFERENCES ordens_servico(id) ON DELETE CASCADE,
    peca_id                 BIGINT NOT NULL REFERENCES pecas(id) ON DELETE RESTRICT,
    quantidade              INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_momento  NUMERIC(12,2) NOT NULL CHECK (preco_unitario_momento >= 0),
    custo_unitario_momento  NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (custo_unitario_momento >= 0),
    subtotal                NUMERIC(12,2) NOT NULL CHECK (subtotal >= 0),
    baixado_estoque         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS os_historico_status (
    id              BIGSERIAL PRIMARY KEY,
    os_id           BIGINT NOT NULL REFERENCES ordens_servico(id) ON DELETE CASCADE,
    status_anterior VARCHAR(20),
    status_novo     VARCHAR(20) NOT NULL
                    CHECK (status_novo IN ('ABERTA', 'ORCAMENTO', 'APROVADA', 'EM_EXECUCAO', 'CONCLUIDA', 'FATURADA', 'CANCELADA')),
    observacao      TEXT,
    data_evento     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    usuario_id      BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ------------------------------------------------------------------------------
-- 6. MÓDULO VENDAS (BALCÃO + FATURAMENTO UNIFICADO DE OS)
-- ------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS vendas (
    id                      BIGSERIAL PRIMARY KEY,
    numero_venda            VARCHAR(30) NOT NULL UNIQUE,
    cliente_id              BIGINT NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    tipo_origem             VARCHAR(15) NOT NULL CHECK (tipo_origem IN ('BALCAO', 'OS')),
    os_id                   BIGINT UNIQUE REFERENCES ordens_servico(id) ON DELETE RESTRICT,
    status                  VARCHAR(20) NOT NULL DEFAULT 'ORCAMENTO'
                            CHECK (status IN ('ORCAMENTO', 'CONCLUIDA', 'CANCELADA')),
    data_venda              DATE NOT NULL DEFAULT CURRENT_DATE,
    forma_pagamento         VARCHAR(20) NOT NULL DEFAULT 'PIX'
                            CHECK (forma_pagamento IN ('DINHEIRO', 'PIX', 'DEBITO', 'CREDITO', 'CREDIARIO')),
    parcelas                INTEGER NOT NULL DEFAULT 1 CHECK (parcelas >= 1 AND parcelas <= 12),
    valor_bruto             NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_bruto >= 0),
    desconto                NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (desconto >= 0),
    justificativa_desconto  TEXT,
    valor_liquido           NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_liquido >= 0),
    observacao              TEXT,
    usuario_id              BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK ((tipo_origem = 'OS' AND os_id IS NOT NULL) OR (tipo_origem = 'BALCAO' AND os_id IS NULL))
);

CREATE TABLE IF NOT EXISTS venda_itens (
    id                      BIGSERIAL PRIMARY KEY,
    venda_id                BIGINT NOT NULL REFERENCES vendas(id) ON DELETE CASCADE,
    tipo_item               VARCHAR(15) NOT NULL CHECK (tipo_item IN ('PECA', 'SERVICO')),
    peca_id                 BIGINT REFERENCES pecas(id) ON DELETE RESTRICT,
    servico_id              BIGINT REFERENCES servicos(id) ON DELETE RESTRICT,
    quantidade              INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario_momento  NUMERIC(12,2) NOT NULL CHECK (preco_unitario_momento >= 0),
    custo_unitario_momento  NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (custo_unitario_momento >= 0),
    subtotal                NUMERIC(12,2) NOT NULL CHECK (subtotal >= 0),
    CHECK (
        (tipo_item = 'PECA' AND peca_id IS NOT NULL AND servico_id IS NULL) OR
        (tipo_item = 'SERVICO' AND servico_id IS NOT NULL AND peca_id IS NULL)
    )
);

-- ------------------------------------------------------------------------------
-- 7. MÓDULO FINANCEIRO (CONTAS A PAGAR, CONTAS A RECEBER, FLUXO E CONCILIAÇÃO)
-- ------------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS contas_pagar (
    id                  BIGSERIAL PRIMARY KEY,
    fornecedor_id       BIGINT REFERENCES fornecedores(id) ON DELETE RESTRICT,
    compra_id           BIGINT REFERENCES compras(id) ON DELETE RESTRICT,
    categoria_id        BIGINT NOT NULL REFERENCES categorias_financeiras(id) ON DELETE RESTRICT,
    numero_parcela      VARCHAR(15) NOT NULL DEFAULT '1/1',
    descricao           VARCHAR(200) NOT NULL,
    data_emissao        DATE NOT NULL DEFAULT CURRENT_DATE,
    data_vencimento     DATE NOT NULL,
    data_pagamento      DATE,
    valor_original      NUMERIC(12,2) NOT NULL CHECK (valor_original > 0),
    valor_pago          NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_pago >= 0),
    status              VARCHAR(20) NOT NULL DEFAULT 'ABERTA'
                        CHECK (status IN ('ABERTA', 'PAGA', 'VENCIDA', 'CANCELADA')),
    usuario_id          BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS contas_receber (
    id                  BIGSERIAL PRIMARY KEY,
    cliente_id          BIGINT NOT NULL REFERENCES clientes(id) ON DELETE RESTRICT,
    venda_id            BIGINT REFERENCES vendas(id) ON DELETE RESTRICT,
    os_id               BIGINT REFERENCES ordens_servico(id) ON DELETE RESTRICT,
    categoria_id        BIGINT NOT NULL REFERENCES categorias_financeiras(id) ON DELETE RESTRICT,
    numero_parcela      VARCHAR(15) NOT NULL DEFAULT '1/1',
    descricao           VARCHAR(200) NOT NULL,
    data_emissao        DATE NOT NULL DEFAULT CURRENT_DATE,
    data_vencimento     DATE NOT NULL,
    data_recebimento    DATE,
    valor_original      NUMERIC(12,2) NOT NULL CHECK (valor_original >= 0),
    valor_recebido      NUMERIC(12,2) NOT NULL DEFAULT 0.00 CHECK (valor_recebido >= 0),
    status              VARCHAR(20) NOT NULL DEFAULT 'ABERTA'
                        CHECK (status IN ('ABERTA', 'RECEBIDA', 'VENCIDA', 'CANCELADA')),
    usuario_id          BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS conciliacoes_financeiras (
    id                  BIGSERIAL PRIMARY KEY,
    conta_financeira_id BIGINT NOT NULL REFERENCES contas_financeiras(id) ON DELETE RESTRICT,
    data_inicio         DATE NOT NULL,
    data_fim            DATE NOT NULL,
    saldo_sistema       NUMERIC(12,2) NOT NULL,
    saldo_informado     NUMERIC(12,2) NOT NULL,
    diferenca           NUMERIC(12,2) NOT NULL,
    status              VARCHAR(20) NOT NULL CHECK (status IN ('CONCILIADO', 'COM_DIVERGENCIA')),
    observacao          TEXT,
    usuario_id          BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (data_fim >= data_inicio)
);

CREATE TABLE IF NOT EXISTS movimentacoes_financeiras (
    id                  BIGSERIAL PRIMARY KEY,
    conta_financeira_id BIGINT NOT NULL REFERENCES contas_financeiras(id) ON DELETE RESTRICT,
    categoria_id        BIGINT NOT NULL REFERENCES categorias_financeiras(id) ON DELETE RESTRICT,
    tipo                VARCHAR(10) NOT NULL CHECK (tipo IN ('ENTRADA', 'SAIDA')),
    data_movimento      DATE NOT NULL DEFAULT CURRENT_DATE,
    valor               NUMERIC(12,2) NOT NULL CHECK (valor > 0),
    forma_pagamento     VARCHAR(20) NOT NULL
                        CHECK (forma_pagamento IN ('DINHEIRO', 'PIX', 'DEBITO', 'CREDITO', 'CREDIARIO', 'BOLETO', 'TRANSFERENCIA')),
    origem_tipo         VARCHAR(30) NOT NULL
                        CHECK (origem_tipo IN ('CONTA_PAGAR', 'CONTA_RECEBER', 'DESPESA_AVULSA', 'RECEITA_AVULSA', 'ESTORNO')),
    origem_id           BIGINT,
    conciliado          BOOLEAN NOT NULL DEFAULT FALSE,
    conciliacao_id      BIGINT REFERENCES conciliacoes_financeiras(id) ON DELETE RESTRICT,
    descricao           VARCHAR(255) NOT NULL,
    usuario_id          BIGINT NOT NULL REFERENCES usuarios(id) ON DELETE RESTRICT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ------------------------------------------------------------------------------
-- TRIGGERS DE UPDATED_AT E PROTEÇÃO DE CONCILIAÇÃO
-- ------------------------------------------------------------------------------

DO $$
DECLARE
    tbl TEXT;
BEGIN
    FOREACH tbl IN ARRAY ARRAY[
        'mecanicos', 'usuarios', 'clientes', 'motos', 'fornecedores',
        'pecas', 'servicos', 'contas_financeiras', 'compras',
        'ordens_servico', 'vendas', 'contas_pagar', 'contas_receber'
    ]
    LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_updated_at ON %I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION fn_set_updated_at();',
            tbl, tbl
        );
    END LOOP;
END;
$$;

DROP TRIGGER IF EXISTS trg_proteger_mov_fin_conciliada ON movimentacoes_financeiras;
CREATE TRIGGER trg_proteger_mov_fin_conciliada
    BEFORE UPDATE OR DELETE ON movimentacoes_financeiras
    FOR EACH ROW EXECUTE FUNCTION fn_proteger_movimentacao_conciliada();

-- ------------------------------------------------------------------------------
-- ÍNDICES ESTRATÉGICOS (DESEMPENHO TRANSACIONAL + CONSULTAS ANALÍTICAS DA 2ª VA)
-- ------------------------------------------------------------------------------

CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_logs_modulo ON audit_logs(modulo, entidade);

CREATE INDEX IF NOT EXISTS idx_motos_cliente ON motos(cliente_id);
CREATE INDEX IF NOT EXISTS idx_pecas_categoria ON pecas(categoria_id);
CREATE INDEX IF NOT EXISTS idx_pecas_estoque_baixo ON pecas(estoque_atual, estoque_minimo) WHERE ativo = TRUE;

CREATE INDEX IF NOT EXISTS idx_compras_fornecedor_data ON compras(fornecedor_id, data_compra DESC);
CREATE INDEX IF NOT EXISTS idx_compra_itens_compra ON compra_itens(compra_id);
CREATE INDEX IF NOT EXISTS idx_compra_itens_peca ON compra_itens(peca_id);

CREATE INDEX IF NOT EXISTS idx_mov_est_peca_data ON movimentacoes_estoque(peca_id, data_movimento DESC);
CREATE INDEX IF NOT EXISTS idx_mov_est_tipo_data ON movimentacoes_estoque(tipo, data_movimento DESC);
CREATE INDEX IF NOT EXISTS idx_mov_est_origem ON movimentacoes_estoque(origem_tipo, origem_id);

CREATE INDEX IF NOT EXISTS idx_os_status_data ON ordens_servico(status, data_abertura DESC);
CREATE INDEX IF NOT EXISTS idx_os_cliente_moto ON ordens_servico(cliente_id, moto_id);
CREATE INDEX IF NOT EXISTS idx_os_mecanico ON ordens_servico(mecanico_id);
CREATE INDEX IF NOT EXISTS idx_os_hist_os_data ON os_historico_status(os_id, data_evento);
CREATE INDEX IF NOT EXISTS idx_os_pecas_os ON os_pecas(os_id);
CREATE INDEX IF NOT EXISTS idx_os_servicos_os ON os_servicos(os_id);

CREATE INDEX IF NOT EXISTS idx_vendas_data_status ON vendas(data_venda DESC, status);
CREATE INDEX IF NOT EXISTS idx_vendas_origem ON vendas(tipo_origem, data_venda DESC);
CREATE INDEX IF NOT EXISTS idx_vendas_cliente ON vendas(cliente_id);
CREATE INDEX IF NOT EXISTS idx_venda_itens_venda ON venda_itens(venda_id);
CREATE INDEX IF NOT EXISTS idx_venda_itens_peca ON venda_itens(peca_id) WHERE peca_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_venda_itens_servico ON venda_itens(servico_id) WHERE servico_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_cp_status_venc ON contas_pagar(status, data_vencimento);
CREATE INDEX IF NOT EXISTS idx_cp_compra ON contas_pagar(compra_id);
CREATE INDEX IF NOT EXISTS idx_cr_status_venc ON contas_receber(status, data_vencimento);
CREATE INDEX IF NOT EXISTS idx_cr_venda ON contas_receber(venda_id);
CREATE INDEX IF NOT EXISTS idx_cr_cliente ON contas_receber(cliente_id);

CREATE INDEX IF NOT EXISTS idx_mov_fin_conta_data ON movimentacoes_financeiras(conta_financeira_id, data_movimento DESC);
CREATE INDEX IF NOT EXISTS idx_mov_fin_conciliado ON movimentacoes_financeiras(conta_financeira_id, conciliado);
CREATE INDEX IF NOT EXISTS idx_mov_fin_tipo_data ON movimentacoes_financeiras(tipo, data_movimento DESC);

COMMIT;
