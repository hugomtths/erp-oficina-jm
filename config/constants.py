"""Constantes, domínios fechados e regras operacionais da Oficina JM."""

# Perfis de Controle de Acesso (RBAC)
PERFIS_USUARIO = ("ADMIN", "ATENDENTE", "MECANICO")

# Permissões de acesso por módulo (alinhado à Decisão #6 do Plano de Ação)
PERMISSOES_MODULOS: dict[str, set[str]] = {
    "inicio": {"ADMIN", "ATENDENTE", "MECANICO"},
    "cadastros": {"ADMIN", "ATENDENTE"},
    "estoque": {"ADMIN", "ATENDENTE", "MECANICO"},
    "estoque_inventario": {"ADMIN"},
    "compras": {"ADMIN"},
    "ordens_servico": {"ADMIN", "ATENDENTE", "MECANICO"},
    "os_faturar": {"ADMIN", "ATENDENTE"},
    "vendas": {"ADMIN", "ATENDENTE"},
    "financeiro": {"ADMIN"},
    "usuarios_logs": {"ADMIN"},
    "dashboard_bi": {"ADMIN", "ATENDENTE"},
}

# Regras numéricas de negócio (Decisões #3, #5 e #8)
MARGEM_MINIMA_ALERTA_PCT = 20.0
DESCONTO_MAX_ATENDENTE_PCT = 10.0
PRAZO_GARANTIA_DIAS = 90

# Formas de pagamento
FORMAS_PAGAMENTO_VENDA = ("DINHEIRO", "PIX", "DEBITO", "CREDITO", "CREDIARIO")
FORMAS_PAGAMENTO_AVISTA = {"DINHEIRO", "PIX", "DEBITO"}
FORMAS_PAGAMENTO_COMPRA = ("BOLETO", "PIX", "TRANSFERENCIA", "CREDITO", "DEBITO", "DINHEIRO")

# Status de Ordens de Serviço e transições permitidas
OS_STATUS = (
    "ABERTA",
    "ORCAMENTO",
    "APROVADA",
    "EM_EXECUCAO",
    "CONCLUIDA",
    "FATURADA",
    "CANCELADA",
)

OS_TRANSICOES_VALIDAS: dict[str, tuple[str, ...]] = {
    "ABERTA": ("ORCAMENTO", "APROVADA", "CANCELADA"),
    "ORCAMENTO": ("APROVADA", "CANCELADA"),
    "APROVADA": ("EM_EXECUCAO", "CANCELADA"),
    "EM_EXECUCAO": ("CONCLUIDA", "CANCELADA"),
    "CONCLUIDA": ("FATURADA", "CANCELADA"),
    "FATURADA": (),
    "CANCELADA": (),
}

# Status de Compras, Vendas e Financeiro
COMPRA_STATUS = ("PEDIDO", "RECEBIDA", "CANCELADA")
VENDA_STATUS = ("ORCAMENTO", "CONCLUIDA", "CANCELADA")
CP_STATUS = ("ABERTA", "PAGA", "VENCIDA", "CANCELADA")
CR_STATUS = ("ABERTA", "RECEBIDA", "VENCIDA", "CANCELADA")

# Movimentações de Estoque
TIPOS_MOV_ESTOQUE = (
    "ENTRADA_COMPRA",
    "SAIDA_VENDA",
    "SAIDA_OS",
    "ESTORNO",
    "AJUSTE_INVENTARIO",
)

# Categorias financeiras padrão (correspondem a database/002_seed_base.sql)
CAT_FIN_VENDA_BALCAO = "Venda de Peças (Balcão)"
CAT_FIN_SERVICOS_OS = "Serviços de Oficina (OS)"
CAT_FIN_OS_MISTO = "Faturamento de OS (Misto)"
CAT_FIN_COMPRA_PECAS = "Compra de Peças / Fornecedores"
