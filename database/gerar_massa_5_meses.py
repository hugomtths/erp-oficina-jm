"""
Gera 5 meses de operação realista da Oficina JM (Jul/2026 a Dez/2026) utilizando
EXCLUSIVAMENTE os serviços transacionais reais do ERP (sem burlar regras de negócio).
"""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import random
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from repositories import cadastro_repo, estoque_repo, financeiro_repo, os_repo, usuario_repo, venda_repo
from repositories.base import fetch_all, fetch_one
from services import (
    cadastro_service,
    compra_service,
    estoque_service,
    financeiro_service,
    os_service,
    venda_service,
)


def _dt(d: date, hora: int = 9, minuto: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, hora, minuto, tzinfo=timezone.utc)


def _obter_admin_id() -> int:
    users = usuario_repo.list_usuarios()
    admins = [u for u in users if u["perfil"] == "ADMIN" and u["ativo"]]
    if admins:
        return int(admins[0]["id"])
    raise RuntimeError(
        "Nenhum usuário ADMIN encontrado na tabela `usuarios`. "
        "Faça login uma vez no app com sua conta Google antes de rodar a carga."
    )


def _verificar_base_limpa() -> None:
    row = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM compras) AS compras,
            (SELECT COUNT(*) FROM ordens_servico) AS os,
            (SELECT COUNT(*) FROM vendas) AS vendas;
        """
    )
    assert row is not None
    if row["compras"] > 0 or row["os"] > 0 or row["vendas"] > 0:
        raise RuntimeError(
            f"A base já possui dados operacionais ({row}). "
            "Execução abortada para evitar duplicação."
        )


def gerar_dados_5_meses() -> None:
    _verificar_base_limpa()
    admin_id = _obter_admin_id()
    rng = random.Random(202602)
    hoje = date.today()  # 2026-12-08 no ambiente atual

    print(f"Iniciando geração de massa realista de 5 meses (Admin ID={admin_id}, ref={hoje})...")

    # Mapas auxiliares de categorias e contas
    cats_peca = {c["nome"]: c["id"] for c in cadastro_repo.list_categorias_item("PECA")}
    cats_serv = {c["nome"]: c["id"] for c in cadastro_repo.list_categorias_item("SERVICO")}
    cats_desp = {c["nome"]: c["id"] for c in cadastro_repo.list_categorias_financeiras("DESPESA")}
    contas = {c["nome"]: c["id"] for c in cadastro_repo.list_contas_financeiras()}

    conta_caixa = contas["Caixa Balcão"]
    conta_banco = contas["Conta Bancária Principal"]
    conta_pix = contas["Conta PIX / Cartões"]

    # ------------------------------------------------------------------
    # 1. CADASTROS BASE (Fornecedores, Mecânicos, Peças, Serviços, Clientes, Motos)
    # ------------------------------------------------------------------
    fornecedores_spec = [
        ("MotoPeças Nordeste Distribuidora Ltda", "MotoPeças NE", "12.345.678/0001-10", "(87) 3761-1020", "vendas@motopecasne.com.br"),
        ("Agreste Duas Rodas Atacado S.A.", "Agreste Moto", "23.456.789/0001-21", "(87) 3762-4410", "pedidos@agrestemoto.com.br"),
        ("LubriMax Comércio de Lubrificantes Ltda", "LubriMax", "34.567.890/0001-32", "(81) 3322-8800", "comercial@lubrimax.com.br"),
        ("FreioTech & Transmissão Brasil Ltda", "FreioTech", "45.678.901/0001-43", "(81) 3441-5520", "contato@freiotech.com.br"),
        ("ElétricaMoto Componentes PE Ltda", "ElétricaMoto", "56.789.012/0001-54", "(87) 3763-9100", "sac@eletricamoto.com.br"),
    ]
    fornecedores = []
    for razao, fant, cnpj, tel, email in fornecedores_spec:
        f = cadastro_service.salvar_fornecedor(
            admin_id, razao_social=razao, nome_fantasia=fant, cnpj=cnpj, telefone=tel, email=email
        )
        fornecedores.append(f)

    mecanicos_spec = [
        ("José Roberto Silva", "(87) 99911-2201", "Motor e Revisão Geral", 12.0),
        ("Marcos Vinícius Alves", "(87) 99911-2202", "Elétrica e Injeção Eletrônica", 12.0),
        ("Rafael Santana Costa", "(87) 99911-2203", "Freios, Suspensão e Transmissão", 10.0),
        ("Lucas Ferreira Lima", "(87) 99911-2204", "Manutenção Geral e Preventiva", 8.0),
    ]
    mecanicos = []
    for nome, tel, esp, com in mecanicos_spec:
        m = cadastro_service.salvar_mecanico(
            admin_id, nome=nome, telefone=tel, especialidade=esp, comissao_pct=com
        )
        mecanicos.append(m)

    # (sku, nome, categoria, marca, loc, un, custo_base, preco_venda, est_min)
    pecas_spec = [
        ("OLE-001", "Óleo Motor 10W30 Semissintético 1L", "Óleos e Lubrificantes", "Mobil", "PRAT-A1", "LT", 24.00, 44.00, 12),
        ("OLE-002", "Óleo Motor 20W50 Mineral 1L", "Óleos e Lubrificantes", "Yamalube", "PRAT-A1", "LT", 21.00, 38.00, 10),
        ("OLE-003", "Fluido de Freio DOT 4 500ml", "Óleos e Lubrificantes", "Bosch", "PRAT-A2", "UN", 16.00, 32.00, 6),
        ("FIL-001", "Filtro de Óleo CG/Bros 160", "Filtros e Velas", "Vedamotors", "PRAT-A3", "UN", 9.50, 22.00, 10),
        ("FIL-002", "Filtro de Ar CG 160 / Fan", "Filtros e Velas", "Authomix", "PRAT-A3", "UN", 14.00, 32.00, 8),
        ("VEL-001", "Vela de Ignição NGK CPR8EA-9", "Filtros e Velas", "NGK", "PRAT-A4", "UN", 15.00, 34.00, 10),
        ("FRE-001", "Pastilha de Freio Dianteira CG/Titan 160", "Freios (Pastilhas, Lonas e Discos)", "Cobreq", "PRAT-B1", "PAR", 19.00, 45.00, 10),
        ("FRE-002", "Lona de Freio Traseira CG/Biz", "Freios (Pastilhas, Lonas e Discos)", "Diafrag", "PRAT-B1", "PAR", 16.50, 38.00, 8),
        ("FRE-003", "Disco de Freio Dianteiro Bros 160", "Freios (Pastilhas, Lonas e Discos)", "Scud", "PRAT-B2", "UN", 68.00, 135.00, 4),
        ("REL-001", "Kit Relação Aço 1045 CG 160", "Transmissão e Kit Relação", "Riffel", "PRAT-B3", "KIT", 78.00, 155.00, 8),
        ("REL-002", "Kit Relação Aço 1045 Bros 160", "Transmissão e Kit Relação", "Riffel", "PRAT-B3", "KIT", 88.00, 175.00, 6),
        ("REL-003", "Kit Relação com Retentor Fazer 250", "Transmissão e Kit Relação", "DID", "PRAT-B4", "KIT", 145.00, 275.00, 4),
        ("ELE-001", "Bateria Selada 5Ah Moto 125/160", "Elétrica, Bateria e Ignição", "Moura", "PRAT-C1", "UN", 125.00, 220.00, 5),
        ("ELE-002", "Bateria Selada 6Ah Moto 250/300", "Elétrica, Bateria e Ignição", "Heliar", "PRAT-C1", "UN", 155.00, 275.00, 4),
        ("ELE-003", "Lâmpada Farol LED H4 6000K", "Elétrica, Bateria e Ignição", "Philips", "PRAT-C2", "UN", 28.00, 62.00, 6),
        ("ELE-004", "Relé de Partida Universal Honda/Yamaha", "Elétrica, Bateria e Ignição", "Magnetron", "PRAT-C2", "UN", 22.00, 52.00, 5),
        ("PNE-001", "Pneu Traseiro 90/90-18 Street", "Pneus e Câmaras", "Pirelli", "PRAT-D1", "UN", 155.00, 265.00, 5),
        ("PNE-002", "Pneu Dianteiro 80/100-18 Street", "Pneus e Câmaras", "Pirelli", "PRAT-D1", "UN", 125.00, 220.00, 5),
        ("PNE-003", "Câmara de Ar Aro 18 Reforçada", "Pneus e Câmaras", "Levorin", "PRAT-D2", "UN", 21.00, 44.00, 8),
        ("MOT-001", "Kit Cilindro Pistão e Anéis CG 160", "Motor e Cilindro", "Metal Leve", "PRAT-C3", "KIT", 185.00, 340.00, 3),
        ("SUS-001", "Retentor de Bengala (Par) CG/Factor", "Suspensão e Direção", "Corteco", "PRAT-C4", "PAR", 22.00, 54.00, 6),
        ("SUS-002", "Rolamento Roda 6301-2RS", "Suspensão e Direção", "NSK", "PRAT-C4", "UN", 14.00, 34.00, 8),
        ("CAB-001", "Cabo de Embreagem CG 160", "Cabos e Comandos", "Grua", "PRAT-B4", "UN", 15.00, 36.00, 6),
        ("CAB-002", "Cabo de Acelerador A/B Bros 160", "Cabos e Comandos", "Grua", "PRAT-B4", "UN", 22.00, 48.00, 5),
    ]
    pecas: dict[str, dict] = {}
    custo_base_map: dict[str, float] = {}
    for sku, nome, cat, marca, loc, un, custo_b, preco_v, est_min in pecas_spec:
        p, _ = cadastro_service.salvar_peca(
            admin_id,
            sku=sku,
            nome=nome,
            categoria_id=cats_peca[cat],
            preco_venda=preco_v,
            estoque_minimo=est_min,
            marca=marca,
            localizacao_estoque=loc,
            unidade=un,
            custo_medio_inicial=custo_b,
        )
        pecas[sku] = p
        custo_base_map[sku] = custo_b

    servicos_spec = [
        ("Troca de Óleo e Inspeção Básica", "Troca de Óleo e Filtros", 35.00, 25),
        ("Revisão Preventiva 125/160cc", "Revisão e Manutenção Preventiva", 140.00, 120),
        ("Revisão Completa 250/300cc", "Revisão e Manutenção Preventiva", 220.00, 180),
        ("Troca de Kit Relação", "Transmissão e Relação", 65.00, 50),
        ("Troca de Pastilha / Lona de Freio", "Freios e Suspensão", 45.00, 35),
        ("Sangria e Manutenção de Freio Hidráulico", "Freios e Suspensão", 60.00, 45),
        ("Diagnóstico de Injeção Eletrônica (Scanner)", "Elétrica e Injeção Eletrônica", 90.00, 60),
        ("Reparo Elétrico / Troca de Bateria e Relé", "Elétrica e Injeção Eletrônica", 75.00, 50),
        ("Troca de Retentor de Bengala", "Freios e Suspensão", 110.00, 90),
        ("Troca de Pneu e Câmara + Balanceamento", "Pneus e Alinhamento", 55.00, 40),
        ("Regulagem de Válvulas e Cabos", "Motor e Câmbio", 85.00, 60),
        ("Retífica Parcial / Troca de Kit Cilindro", "Motor e Câmbio", 320.00, 240),
    ]
    servicos: dict[str, dict] = {}
    for nome, cat, preco, tempo in servicos_spec:
        s = cadastro_service.salvar_servico(
            admin_id, nome=nome, categoria_id=cats_serv[cat], preco_padrao=preco, tempo_estimado_min=tempo
        )
        servicos[nome] = s

    clientes_spec = [
        ("Anderson Bezerra da Silva", "101.202.303-44", "(87) 99801-1101"),
        ("Bruno Henrique Cavalcanti", "202.303.404-55", "(87) 99801-1102"),
        ("Camila Rodrigues Moura", "303.404.505-66", "(87) 99801-1103"),
        ("Diego Augusto Tenório", "404.505.606-77", "(87) 99801-1104"),
        ("Eduardo Felipe Barros", "505.606.707-88", "(87) 99801-1105"),
        ("Fernanda Beatriz Lins", "606.707.808-99", "(87) 99801-1106"),
        ("Gabriel Monteiro Peixoto", "707.808.909-10", "(87) 99801-1107"),
        ("Heloísa Cristina Duarte", "808.909.010-21", "(87) 99801-1108"),
        ("Igor Nascimento Gomes", "909.010.121-32", "(87) 99801-1109"),
        ("Juliana Almeida Rocha", "112.223.334-43", "(87) 99801-1110"),
        ("Kleber Batista de Souza", "223.334.445-54", "(87) 99801-1111"),
        ("Larissa Vitória Melo", "334.445.556-65", "(87) 99801-1112"),
        ("Matheus Henrique Ramos", "445.556.667-76", "(87) 99801-1113"),
        ("Natália Soares Ferreira", "556.667.778-87", "(87) 99801-1114"),
        ("Otávio Luís Carvalho", "667.778.889-98", "(87) 99801-1115"),
        ("Patrícia Menezes Costa", "778.889.990-09", "(87) 99801-1116"),
        ("Rodrigo Azevedo Pinto", "889.990.001-11", "(87) 99801-1117"),
        ("MotoExpress Entregas Rápidas ME", "67.890.123/0001-65", "(87) 3761-9900"),
    ]
    clientes = []
    for nome, doc, tel in clientes_spec:
        c = cadastro_service.salvar_cliente(admin_id, nome=nome, telefone=tel, cpf_cnpj=doc)
        clientes.append(c)

    motos_spec = [
        (0, "PEQ1A21", "Honda", "CG 160 Titan", 2023, 160, "Vermelha", 18500),
        (1, "PEQ2B32", "Honda", "NXR 160 Bros", 2022, 160, "Preta", 26400),
        (2, "PEQ3C43", "Honda", "Biz 125", 2024, 125, "Branca", 9200),
        (3, "PEQ4D54", "Yamaha", "FZ25 Fazer", 2023, 250, "Azul", 21300),
        (4, "PEQ5E65", "Honda", "CG 160 Fan", 2021, 160, "Prata", 34100),
        (5, "PEQ6F76", "Yamaha", "Factor 150", 2022, 150, "Preta", 24800),
        (6, "PEQ7G87", "Honda", "CB 300F Twister", 2024, 300, "Dourada", 11400),
        (7, "PEQ8H98", "Yamaha", "NMAX 160", 2023, 160, "Cinza", 14200),
        (8, "PEQ9J09", "Honda", "XRE 300", 2022, 300, "Verde", 29500),
        (9, "KLM1A10", "Honda", "Pop 110i", 2023, 110, "Branca", 16000),
        (10, "KLM2B21", "Yamaha", "XTZ 250 Lander", 2023, 250, "Azul", 19800),
        (11, "KLM3C32", "Honda", "CG 160 Start", 2022, 160, "Preta", 31200),
        (12, "KLM4D43", "Honda", "NXR 160 Bros", 2024, 160, "Vermelha", 8400),
        (13, "KLM5E54", "Yamaha", "Crosser 150", 2023, 150, "Cinza", 17300),
        (14, "KLM6F65", "Honda", "CG 160 Titan", 2021, 160, "Azul", 42000),
        (15, "KLM7G76", "Honda", "PCX 160", 2024, 160, "Prata", 7600),
        (16, "KLM8H87", "Yamaha", "FZ15 Fazer", 2023, 150, "Preta", 15900),
        (17, "MTR1A01", "Honda", "CG 160 Start", 2022, 160, "Preta", 54000),
        (17, "MTR2B02", "Honda", "CG 160 Start", 2022, 160, "Vermelha", 49800),
        (17, "MTR3C03", "Honda", "CG 160 Fan", 2023, 160, "Preta", 38700),
        (17, "MTR4D04", "Yamaha", "Factor 150", 2023, 150, "Branca", 41200),
    ]
    motos = []
    for cli_idx, placa, marca, modelo, ano, cc, cor, km in motos_spec:
        mt = cadastro_service.salvar_moto(
            admin_id,
            cliente_id=clientes[cli_idx]["id"],
            placa=placa,
            marca=marca,
            modelo=modelo,
            ano=ano,
            cilindrada=cc,
            cor=cor,
            km_atual=km,
        )
        motos.append(mt)

    print("  -> Cadastros base criados (18 clientes, 21 motos, 5 fornecedores, 24 peças, 12 serviços, 4 mecânicos).")

    # ------------------------------------------------------------------
    # 2. OPERAÇÃO MÊS A MÊS (JULHO/2026 A DEZEMBRO/2026)
    # ------------------------------------------------------------------
    meses_config = [
        # (ano, mes, ultimo_dia, qtd_os, qtd_vendas_balcao, fator_custo_inflacao)
        (2026, 7, 31, 9, 7, 1.00),
        (2026, 8, 31, 10, 8, 1.01),
        (2026, 9, 30, 11, 9, 1.02),
        (2026, 10, 31, 13, 10, 1.05),
        (2026, 11, 30, 14, 11, 1.08),
        (2026, 12, min(hoje.day, 8), 5, 4, 1.09),
    ]

    # Templates de pacotes típicos de OS (serviços, peças, relato, diagnostico)
    pacotes_os = [
        (["Troca de Óleo e Inspeção Básica"], [("OLE-001", 1), ("FIL-001", 1)], "Troca de óleo periódica", "Óleo e filtro substituídos, nível conferido"),
        (["Revisão Preventiva 125/160cc"], [("OLE-001", 1), ("FIL-001", 1), ("FIL-002", 1), ("VEL-001", 1)], "Revisão dos 15.000 km", "Revisão completa de filtros, vela e aperto geral"),
        (["Troca de Kit Relação"], [("REL-001", 1), ("OLE-002", 1)], "Corrente estalando e coroa gasta", "Kit relação substituído e corrente lubrificada"),
        (["Troca de Pastilha / Lona de Freio", "Sangria e Manutenção de Freio Hidráulico"], [("FRE-001", 1), ("FRE-002", 1), ("OLE-003", 1)], "Freio chiando e perdendo pressão", "Pastilhas, lona e fluido DOT 4 trocados"),
        (["Diagnóstico de Injeção Eletrônica (Scanner)", "Reparo Elétrico / Troca de Bateria e Relé"], [("ELE-001", 1), ("ELE-004", 1)], "Moto falhando na partida pela manhã", "Bateria sem carga e relé oxidado substituídos"),
        (["Troca de Pneu e Câmara + Balanceamento"], [("PNE-001", 1), ("PNE-003", 1)], "Pneu traseiro careca e furando", "Pneu traseiro e câmara reforçada instalados"),
        (["Troca de Retentor de Bengala"], [("SUS-001", 1), ("OLE-002", 1)], "Vazamento de óleo na suspensão dianteira", "Retentores substituídos e óleo de bengala trocado"),
        (["Revisão Completa 250/300cc"], [("OLE-001", 2), ("REL-003", 1), ("VEL-001", 1), ("FRE-001", 1)], "Revisão completa pré-viagem", "Revisão de alta cilindrada concluída com sucesso"),
        (["Regulagem de Válvulas e Cabos"], [("CAB-001", 1), ("VEL-001", 1)], "Embreagem dura e barulho de válvulas", "Válvulas reguladas e cabo de embreagem substituído"),
        (["Retífica Parcial / Troca de Kit Cilindro"], [("MOT-001", 1), ("OLE-001", 1), ("FIL-001", 1)], "Moto fumando e perdendo compressão", "Kit cilindro/pistão trocado e motor amaciado"),
        (["Troca de Kit Relação", "Troca de Pastilha / Lona de Freio"], [("REL-002", 1), ("FRE-003", 1)], "Revisão de transmissão e freio dianteiro", "Kit Bros e disco dianteiro substituídos"),
        (["Reparo Elétrico / Troca de Bateria e Relé"], [("ELE-002", 1), ("ELE-003", 1)], "Farol fraco e dificuldade para ligar", "Bateria 6Ah e lâmpada LED H4 instalados"),
    ]

    os_faturadas_recentes: list[dict] = []

    for ano, mes, max_dia, qtd_os, qtd_vendas, fator_custo in meses_config:
        # 2.1 COMPRAS DE REPOSIÇÃO NO INÍCIO DO MÊS (garante estoque para vendas e OS)
        if mes == 7:
            # Compra inicial robusta dividida entre os 5 fornecedores
            grupos_iniciais = [
                (0, ["OLE-001", "OLE-002", "OLE-003", "FIL-001", "FIL-002", "VEL-001"], 24),
                (1, ["FRE-001", "FRE-002", "FRE-003", "REL-001", "REL-002", "REL-003"], 14),
                (2, ["PNE-001", "PNE-002", "PNE-003"], 10),
                (3, ["MOT-001", "SUS-001", "SUS-002", "CAB-001", "CAB-002"], 10),
                (4, ["ELE-001", "ELE-002", "ELE-003", "ELE-004"], 10),
            ]
            for f_idx, skus, qtd_pad in grupos_iniciais:
                itens_comp = [
                    {
                        "peca_id": pecas[sku]["id"],
                        "quantidade": qtd_pad if sku in ("OLE-001", "OLE-002", "FRE-001", "FIL-001") else max(6, qtd_pad // 2),
                        "custo_unitario": round(custo_base_map[sku] * fator_custo, 2),
                    }
                    for sku in skus
                ]
                compra_service.criar_pedido_compra(
                    admin_id,
                    fornecedor_id=fornecedores[f_idx]["id"],
                    data_compra=date(ano, mes, 2 + f_idx),
                    forma_pagamento="BOLETO",
                    parcelas=2,
                    itens=itens_comp,
                    numero_nf=f"NF-2026{mes:02d}-{100 + f_idx}",
                    observacao="Abastecimento inicial mensal",
                    receber_imediatamente=True,
                )
        elif mes < 12:
            # Compras mensais de reposição (com leve pressão de custo em OLE-001 e PNE-001 em Out/Nov para insight de margem)
            for idx_rep, (f_idx, skus) in enumerate(
                [
                    (2, ["OLE-001", "OLE-002", "FIL-001", "FIL-002", "VEL-001"]),
                    (3, ["FRE-001", "FRE-002", "REL-001", "REL-002", "CAB-001"]),
                    (0, ["PNE-001", "PNE-003", "ELE-001", "ELE-003", "SUS-001"]),
                ]
            ):
                itens_comp = []
                for sku in skus:
                    # Deixar FRE-003 e MOT-001 sem reposição em Nov para criar alertas reais de ruptura/atenção
                    mult_extra = 1.18 if (mes >= 10 and sku in ("PNE-001", "ELE-001")) else 1.0
                    qtd_rep = rng.randint(6, 14) if sku in ("OLE-001", "FRE-001", "FIL-001") else rng.randint(3, 6)
                    itens_comp.append(
                        {
                            "peca_id": pecas[sku]["id"],
                            "quantidade": qtd_rep,
                            "custo_unitario": round(custo_base_map[sku] * fator_custo * mult_extra, 2),
                        }
                    )
                compra_service.criar_pedido_compra(
                    admin_id,
                    fornecedor_id=fornecedores[f_idx]["id"],
                    data_compra=date(ano, mes, 3 + idx_rep * 3),
                    forma_pagamento="BOLETO" if idx_rep != 1 else "PIX",
                    parcelas=2 if idx_rep == 0 else 1,
                    itens=itens_comp,
                    numero_nf=f"NF-2026{mes:02d}-{200 + idx_rep}",
                    observacao="Reposição programada de estoque",
                    receber_imediatamente=True,
                    pagar_imediatamente=(idx_rep == 1),
                    conta_financeira_id=conta_banco,
                )
        else:
            # Em Dezembro: 1 compra recebida e 1 pedido ainda PEDIDO (para demonstração ao vivo)
            compra_service.criar_pedido_compra(
                admin_id,
                fornecedor_id=fornecedores[2]["id"],
                data_compra=date(2026, 12, 2),
                forma_pagamento="PIX",
                parcelas=1,
                itens=[
                    {"peca_id": pecas["OLE-001"]["id"], "quantidade": 12, "custo_unitario": 26.50},
                    {"peca_id": pecas["FIL-001"]["id"], "quantidade": 10, "custo_unitario": 10.50},
                ],
                numero_nf="NF-202612-301",
                receber_imediatamente=True,
                pagar_imediatamente=True,
                conta_financeira_id=conta_banco,
            )
            compra_service.criar_pedido_compra(
                admin_id,
                fornecedor_id=fornecedores[1]["id"],
                data_compra=date(2026, 12, 7),
                forma_pagamento="BOLETO",
                parcelas=2,
                itens=[
                    {"peca_id": pecas["REL-001"]["id"], "quantidade": 8, "custo_unitario": 84.00},
                    {"peca_id": pecas["FRE-001"]["id"], "quantidade": 10, "custo_unitario": 21.00},
                ],
                numero_nf="NF-202612-302",
                observacao="Pedido aguardando entrega da transportadora",
                receber_imediatamente=False,
            )

        # 2.2 DESPESAS FIXAS MENSAIS
        despesas_mes = [
            ("Aluguel e Infraestrutura", f"Aluguel Galpão Oficina JM - {mes:02d}/{ano}", 2800.00, 10),
            ("Energia, Água e Internet", f"Energia, Água e Fibra - {mes:02d}/{ano}", round(rng.uniform(620, 790), 2), 15),
            ("Salários e Comissões", f"Folha e Comissões Mecânicos - {mes:02d}/{ano}", round(4400 + mes * 90, 2), 5),
            ("Ferramentas e Insumos de Oficina", f"Insumos, Panos e Ferramentas - {mes:02d}/{ano}", round(rng.uniform(320, 540), 2), 18),
            ("Impostos e Taxas", f"DAS Simples Nacional - {mes:02d}/{ano}", round(rng.uniform(750, 1150), 2), 20),
        ]
        for cat_nome, desc, val, dia_venc in despesas_mes:
            d_em = date(ano, mes, min(2, max_dia))
            d_vc = date(ano, mes, min(dia_venc, 28))
            ja_paga = d_vc <= hoje and (mes < 12 or dia_venc <= 5)
            financeiro_service.registrar_despesa_avulsa(
                admin_id,
                categoria_id=cats_desp[cat_nome],
                descricao=desc,
                data_emissao=d_em,
                data_vencimento=d_vc,
                valor=val,
                pagar_agora=ja_paga,
                conta_financeira_id=conta_banco,
                forma_pagamento="PIX" if cat_nome != "Aluguel e Infraestrutura" else "TRANSFERENCIA",
            )

        # 2.3 ORDENS DE SERVIÇO DO MÊS
        for i_os in range(qtd_os):
            dia_ab = rng.randint(1, max(1, max_dia - (2 if mes < 12 else 0)))
            moto_obj = rng.choice(motos)
            # Distribuição ponderada entre os 4 mecânicos (José Roberto e Marcos mais produtivos)
            mec_obj = rng.choices(mecanicos, weights=[34, 28, 22, 16], k=1)[0]
            serv_nomes, pecas_lista, relato, diag = rng.choice(pacotes_os)

            # Verificar saldo disponível antes de escolher o pacote (fallback para troca de óleo se faltar peça rara)
            pode_usar = True
            for sku_p, q_p in pecas_lista:
                p_atual = cadastro_repo.get_peca_by_id(pecas[sku_p]["id"])
                if not p_atual or int(p_atual["estoque_atual"]) < q_p:
                    pode_usar = False
                    break
            if not pode_usar:
                serv_nomes, pecas_lista, relato, diag = pacotes_os[0]
                p_check = cadastro_repo.get_peca_by_id(pecas["OLE-001"]["id"])
                if not p_check or int(p_check["estoque_atual"]) < 1:
                    continue

            dt_ab = _dt(date(ano, mes, dia_ab), rng.randint(8, 11), rng.choice([0, 15, 30, 45]))
            os_criada = os_service.abrir_os(
                admin_id,
                cliente_id=moto_obj["cliente_id"],
                moto_id=moto_obj["id"],
                mecanico_id=mec_obj["id"],
                km_entrada=int(moto_obj["km_atual"]) + rng.randint(200, 1800),
                problema_relatado=relato,
                diagnostico=diag,
                data_abertura=dt_ab,
            )

            for s_nome in serv_nomes:
                os_service.adicionar_servico_os(admin_id, os_id=os_criada["id"], servico_id=servicos[s_nome]["id"], quantidade=1)
            for sku_p, q_p in pecas_lista:
                os_service.adicionar_peca_os(
                    admin_id, os_id=os_criada["id"], peca_id=pecas[sku_p]["id"], quantidade=q_p, data_movimento=dt_ab.date()
                )

            # Lead time realista (Lucas Ferreira júnior leva mais horas)
            horas_orc = rng.randint(1, 3)
            horas_aprov = rng.randint(2, 12)
            horas_exec = rng.randint(6, 28) if mec_obj["nome"].startswith("Lucas") else rng.randint(2, 14)

            dt_orc = dt_ab + timedelta(hours=horas_orc)
            dt_apr = dt_orc + timedelta(hours=horas_aprov)
            dt_ini_ex = dt_apr + timedelta(hours=1)
            dt_conc = dt_ini_ex + timedelta(hours=horas_exec)
            if dt_conc.date() > hoje:
                dt_conc = _dt(hoje, 11, 0)

            os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="ORCAMENTO", observacao="Orçamento enviado ao cliente", data_evento=dt_orc)

            # 1 cancelamento em Agosto e 1 em Outubro (com estorno se já em execução)
            if (mes in (8, 10)) and i_os == qtd_os - 1:
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="APROVADA", observacao="Aprovado", data_evento=dt_apr)
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="EM_EXECUCAO", observacao="Peças separadas", data_evento=dt_ini_ex)
                os_service.alterar_status_os(
                    admin_id,
                    os_id=os_criada["id"],
                    novo_status="CANCELADA",
                    observacao="Cliente desistiu do reparo após avaliação adicional",
                    data_evento=dt_ini_ex + timedelta(hours=2),
                )
                continue

            # Em Dezembro, deixar mix vivo de status para a demonstração na 1ª VA
            if mes == 12 and i_os == 2:
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="APROVADA", observacao="Aguardando bancada", data_evento=dt_apr)
                continue
            if mes == 12 and i_os == 3:
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="APROVADA", observacao="Aprovado", data_evento=dt_apr)
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="EM_EXECUCAO", observacao="Moto na bancada", data_evento=dt_ini_ex)
                continue
            if mes == 12 and i_os == 4:
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="APROVADA", observacao="Aprovado", data_evento=dt_apr)
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="EM_EXECUCAO", observacao="Executando", data_evento=dt_ini_ex)
                os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="CONCLUIDA", observacao="Pronta para retirada/faturamento", data_evento=dt_conc)
                continue

            os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="APROVADA", observacao="Orçamento aprovado", data_evento=dt_apr)
            os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="EM_EXECUCAO", observacao="Início de serviço", data_evento=dt_ini_ex)
            os_service.alterar_status_os(admin_id, os_id=os_criada["id"], novo_status="CONCLUIDA", observacao="Serviço concluído e testado", data_evento=dt_conc)

            forma_pg = rng.choices(
                ["PIX", "DINHEIRO", "DEBITO", "CREDITO", "CREDIARIO"],
                weights=[38, 18, 16, 18, 10],
                k=1,
            )[0]
            parcelas = 1 if forma_pg in ("PIX", "DINHEIRO", "DEBITO") else rng.choice([2, 3])
            conta_dest = conta_caixa if forma_pg == "DINHEIRO" else conta_pix

            os_service.faturar_os(
                admin_id,
                "ADMIN",
                os_id=os_criada["id"],
                data_faturamento=dt_conc.date(),
                forma_pagamento=forma_pg,
                parcelas=parcelas,
                conta_financeira_id=conta_dest,
            )
            os_faturadas_recentes.append(
                {
                    "id": os_criada["id"],
                    "cliente_id": moto_obj["cliente_id"],
                    "moto_id": moto_obj["id"],
                    "mecanico_id": mec_obj["id"],
                    "data_conclusao": dt_conc,
                }
            )

        # 2.4 VENDAS DE BALCÃO DO MÊS
        skus_balcao_populares = [
            "OLE-001", "OLE-002", "FIL-001", "FIL-002", "VEL-001",
            "FRE-001", "FRE-002", "REL-001", "ELE-001", "ELE-003",
            "PNE-001", "PNE-003", "CAB-001", "SUS-002", "OLE-003",
        ]
        for i_v in range(qtd_vendas):
            dia_v = rng.randint(1, max_dia)
            dt_v = date(ano, mes, dia_v)
            cli_v = rng.choice(clientes)
            n_itens = rng.choices([1, 2, 3], weights=[55, 30, 15], k=1)[0]
            skus_escolhidos = rng.sample(skus_balcao_populares, k=n_itens)
            itens_v = []
            for sku in skus_escolhidos:
                p_atual = cadastro_repo.get_peca_by_id(pecas[sku]["id"])
                if p_atual and int(p_atual["estoque_atual"]) >= 1:
                    q = min(rng.choice([1, 1, 2]), int(p_atual["estoque_atual"]))
                    itens_v.append({"peca_id": p_atual["id"], "quantidade": q, "preco_unitario": float(p_atual["preco_venda"])})
            if not itens_v:
                continue

            forma_v = rng.choices(["PIX", "DINHEIRO", "DEBITO", "CREDITO", "CREDIARIO"], weights=[40, 22, 18, 12, 8], k=1)[0]
            parc_v = 1 if forma_v in ("PIX", "DINHEIRO", "DEBITO") else rng.choice([2, 3])
            bruto_v = sum(it["quantidade"] * it["preco_unitario"] for it in itens_v)
            desc_v = round(bruto_v * 0.05, 2) if (bruto_v >= 150 and rng.random() < 0.35) else 0.0
            confirmar_v = not (mes == 12 and i_v == qtd_vendas - 1)  # 1 orçamento aberto em Dez

            venda_service.criar_venda_balcao(
                admin_id,
                "ADMIN",
                cliente_id=cli_v["id"],
                data_venda=dt_v,
                forma_pagamento=forma_v,
                parcelas=parc_v,
                desconto=desc_v,
                itens=itens_v,
                confirmar_venda=confirmar_v,
                conta_financeira_id=conta_caixa if forma_v == "DINHEIRO" else conta_pix,
            )

        # 2.5 INVENTÁRIOS AUDITADOS EM SETEMBRO E NOVEMBRO
        if mes in (9, 11):
            p_oleo = cadastro_repo.get_peca_by_id(pecas["OLE-002"]["id"])
            p_vela = cadastro_repo.get_peca_by_id(pecas["VEL-001"]["id"])
            if p_oleo and p_vela and p_oleo["estoque_atual"] >= 1:
                estoque_service.registrar_inventario(
                    admin_id,
                    data_inventario=date(ano, mes, 25),
                    observacao=f"Inventário rotativo prateleira A ({mes:02d}/{ano})",
                    contagens=[
                        {"peca_id": p_oleo["id"], "saldo_contado": max(0, int(p_oleo["estoque_atual"]) - 1)},
                        {"peca_id": p_vela["id"], "saldo_contado": int(p_vela["estoque_atual"]) + 1},
                    ],
                )

    # ------------------------------------------------------------------
    # 3. RETORNOS EM GARANTIA (3 casos reais dentro de 90 dias — KPI Retrabalho 2ª VA)
    # ------------------------------------------------------------------
    os_lucas = [o for o in os_faturadas_recentes if o["mecanico_id"] == mecanicos[3]["id"]]
    os_outros = [o for o in os_faturadas_recentes if o["mecanico_id"] != mecanicos[3]["id"]]
    alvos_garantia = (os_lucas[:2] + os_outros[:1])[:3]

    for orig in alvos_garantia:
        dt_ret = orig["data_conclusao"] + timedelta(days=rng.randint(12, 32))
        if dt_ret.date() > hoje:
            dt_ret = _dt(hoje - timedelta(days=2), 10, 0)
        os_g = os_service.abrir_os(
            admin_id,
            cliente_id=orig["cliente_id"],
            moto_id=orig["moto_id"],
            mecanico_id=orig["mecanico_id"],
            km_entrada=25000,
            problema_relatado="Retorno em garantia: ajuste fino após serviço anterior",
            diagnostico="Reaperto e substituição em garantia dentro dos 90 dias",
            data_abertura=dt_ret,
            eh_garantia=True,
            os_origem_garantia_id=orig["id"],
        )
        os_service.adicionar_servico_os(
            admin_id, os_id=os_g["id"], servico_id=servicos["Regulagem de Válvulas e Cabos"]["id"], quantidade=1, valor_unitario=0.0
        )
        os_service.alterar_status_os(admin_id, os_id=os_g["id"], novo_status="APROVADA", observacao="Garantia validada", data_evento=dt_ret + timedelta(hours=1))
        os_service.alterar_status_os(admin_id, os_id=os_g["id"], novo_status="EM_EXECUCAO", observacao="Retrabalho em bancada", data_evento=dt_ret + timedelta(hours=2))
        os_service.alterar_status_os(admin_id, os_id=os_g["id"], novo_status="CONCLUIDA", observacao="Problema sanado", data_evento=dt_ret + timedelta(hours=5))
        os_service.faturar_os(
            admin_id, "ADMIN", os_id=os_g["id"], data_faturamento=(dt_ret + timedelta(hours=5)).date(),
            forma_pagamento="PIX", parcelas=1, conta_financeira_id=conta_pix
        )

    # ------------------------------------------------------------------
    # 4. LIQUIDAÇÃO DE CP E CR AO LONGO DOS MESES (deixando ~4 CR vencidas = inadimplência real)
    # ------------------------------------------------------------------
    financeiro_service.sincronizar_vencidos()

    # Pagar todas as CP com vencimento <= 2026-11-30
    cps_todas = financeiro_repo.list_contas_pagar()
    for cp in cps_todas:
        if cp["status"] in ("ABERTA", "VENCIDA") and cp["data_vencimento"] <= date(2026, 11, 30):
            financeiro_service.registrar_pagamento_cp(
                admin_id,
                cp_id=cp["id"],
                conta_financeira_id=conta_banco,
                forma_pagamento="BOLETO",
                data_pagamento=cp["data_vencimento"],
            )

    # Receber ~80% das CR com vencimento <= 2026-11-30 (deixando ~20% vencidas para KPI de Inadimplência)
    crs_todas = financeiro_repo.list_contas_receber()
    vencidas_alvo = [cr for cr in crs_todas if cr["status"] in ("ABERTA", "VENCIDA") and cr["data_vencimento"] <= date(2026, 11, 30)]
    for idx_cr, cr in enumerate(vencidas_alvo):
        # Deixa ~4 títulos vencidos em Out/Nov para inadimplência realista
        if idx_cr >= len(vencidas_alvo) - 4:
            continue
        atraso = rng.choice([0, 0, 0, 2, 5])
        dt_rec = min(hoje, cr["data_vencimento"] + timedelta(days=atraso))
        financeiro_service.registrar_recebimento_cr(
            admin_id,
            cr_id=cr["id"],
            conta_financeira_id=conta_pix,
            forma_pagamento="PIX",
            data_recebimento=dt_rec,
        )

    financeiro_service.sincronizar_vencidos()

    # ------------------------------------------------------------------
    # 5. CONCILIAÇÕES FINANCEIRAS FECHADAS (JUL A NOV) — DEZEMBRO FICA ABERTO
    # ------------------------------------------------------------------
    for mes_c in (7, 8, 9, 10, 11):
        d_ini = date(2026, mes_c, 1)
        d_fim = date(2026, mes_c + 1, 1) - timedelta(days=1)
        for cid in (conta_caixa, conta_banco, conta_pix):
            pend = financeiro_repo.list_movimentacoes_financeiras(
                conta_financeira_id=cid, conciliado=False, data_inicio=d_ini, data_fim=d_fim
            )
            if not pend:
                continue
            saldo_sis = financeiro_repo.get_saldo_conta_ate_data(cid, d_fim)
            financeiro_service.registrar_conciliacao(
                admin_id,
                conta_financeira_id=cid,
                data_inicio=d_ini,
                data_fim=d_fim,
                mov_ids=[m["id"] for m in pend],
                saldo_informado=float(saldo_sis),
                observacao=f"Fechamento mensal conciliado {mes_c:02d}/2026",
            )

    # ------------------------------------------------------------------
    # 6. AUDITORIA FINAL DE CONSISTÊNCIA SQL
    # ------------------------------------------------------------------
    print("\n=== AUDITORIA DE CONSISTÊNCIA SQL ===")
    divergencias_est = fetch_all(
        """
        SELECT p.sku, p.estoque_atual,
               COALESCE(SUM(CASE WHEN m.direcao = 'ENTRADA' THEN m.quantidade ELSE -m.quantidade END), 0) AS soma_movs
        FROM pecas p
        LEFT JOIN movimentacoes_estoque m ON m.peca_id = p.id
        GROUP BY p.id
        HAVING p.estoque_atual <> COALESCE(SUM(CASE WHEN m.direcao = 'ENTRADA' THEN m.quantidade ELSE -m.quantidade END), 0);
        """
    )
    assert not divergencias_est, f"Divergência de estoque detectada: {divergencias_est}"

    resumo = fetch_one(
        """
        SELECT
            (SELECT COUNT(*) FROM compras) AS compras,
            (SELECT COUNT(*) FROM ordens_servico) AS os_total,
            (SELECT COUNT(*) FROM ordens_servico WHERE eh_garantia = TRUE) AS os_garantia,
            (SELECT COUNT(*) FROM vendas WHERE status = 'CONCLUIDA') AS vendas_concluidas,
            (SELECT COALESCE(SUM(valor_liquido), 0) FROM vendas WHERE status = 'CONCLUIDA') AS faturamento_total,
            (SELECT COUNT(*) FROM movimentacoes_estoque) AS movs_estoque,
            (SELECT COUNT(*) FROM movimentacoes_financeiras) AS movs_financeiras,
            (SELECT COUNT(*) FROM contas_receber WHERE status = 'VENCIDA') AS cr_vencidas,
            (SELECT COUNT(*) FROM conciliacoes_financeiras) AS conciliacoes,
            (SELECT COUNT(*) FROM pecas WHERE estoque_atual <= estoque_minimo) AS pecas_alerta;
        """
    )
    for k, v in (resumo or {}).items():
        print(f"  {k}: {v}")
    print("AUDITORIA_100_OK: Zero divergências de estoque e integridade validada!")


if __name__ == "__main__":
    gerar_dados_5_meses()
