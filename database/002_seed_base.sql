-- ==============================================================================
-- ERP & BI - OFICINA JM
-- Script 002: Carga Base Estrutural (Contas e Categorias Padronizadas)
-- Observação: Apenas cadastros de apoio estrutural. Dados operacionais reais
-- (clientes, motos, peças, compras, vendas, OS) serão gerados via telas do ERP.
-- ==============================================================================

BEGIN;

-- Contas Financeiras Padrão
INSERT INTO contas_financeiras (nome, tipo, saldo_inicial) VALUES
    ('Caixa Balcão', 'CAIXA', 0.00),
    ('Conta Bancária Principal', 'BANCO', 0.00),
    ('Conta PIX / Cartões', 'BANCO', 0.00)
ON CONFLICT (nome) DO NOTHING;

-- Categorias Financeiras Padrão (Receitas e Despesas)
INSERT INTO categorias_financeiras (nome, tipo) VALUES
    ('Venda de Peças (Balcão)', 'RECEITA'),
    ('Serviços de Oficina (OS)', 'RECEITA'),
    ('Peças Aplicadas em OS', 'RECEITA'),
    ('Faturamento de OS (Misto)', 'RECEITA'),
    ('Outras Receitas', 'RECEITA'),
    ('Compra de Peças / Fornecedores', 'DESPESA'),
    ('Aluguel e Infraestrutura', 'DESPESA'),
    ('Energia, Água e Internet', 'DESPESA'),
    ('Salários e Comissões', 'DESPESA'),
    ('Ferramentas e Insumos de Oficina', 'DESPESA'),
    ('Impostos e Taxas', 'DESPESA'),
    ('Outras Despesas Operacionais', 'DESPESA')
ON CONFLICT (nome, tipo) DO NOTHING;

-- Categorias de Itens (Peças de Motocicletas)
INSERT INTO categorias_item (nome, tipo) VALUES
    ('Motor e Cilindro', 'PECA'),
    ('Freios (Pastilhas, Lonas e Discos)', 'PECA'),
    ('Transmissão e Kit Relação', 'PECA'),
    ('Elétrica, Bateria e Ignição', 'PECA'),
    ('Suspensão e Direção', 'PECA'),
    ('Pneus e Câmaras', 'PECA'),
    ('Óleos e Lubrificantes', 'PECA'),
    ('Filtros e Velas', 'PECA'),
    ('Cabos e Comandos', 'PECA'),
    ('Acessórios e Carenagem', 'PECA')
ON CONFLICT (nome, tipo) DO NOTHING;

-- Categorias de Itens (Serviços de Oficina)
INSERT INTO categorias_item (nome, tipo) VALUES
    ('Revisão e Manutenção Preventiva', 'SERVICO'),
    ('Troca de Óleo e Filtros', 'SERVICO'),
    ('Motor e Câmbio', 'SERVICO'),
    ('Freios e Suspensão', 'SERVICO'),
    ('Elétrica e Injeção Eletrônica', 'SERVICO'),
    ('Transmissão e Relação', 'SERVICO'),
    ('Pneus e Alinhamento', 'SERVICO'),
    ('Diagnóstico Técnico', 'SERVICO')
ON CONFLICT (nome, tipo) DO NOTHING;

COMMIT;
