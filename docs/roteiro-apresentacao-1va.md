# Roteiro Prático de Apresentação — 1ª VA (Oficina JM)

**Duração sugerida:** 6 a 8 minutos ao vivo no Streamlit Community Cloud  
**Baseado nos 6 elementos obrigatórios da Seção 9.5 do documento da disciplina.**

---

## 1. Sistema em Execução e Autenticação Google (~1 min)
1. Abra a URL pública do app no Streamlit Community Cloud (se já estiver logado, clique em **Sair** antes para mostrar a tela de login).
2. Mostre a tela de login com o botão **Continuar com o Google** e faça login com sua conta Google.
3. Destaque na barra lateral azul o seu nome, e-mail e perfil `ADMIN` (mencione brevemente o RBAC com `ADMIN`, `ATENDENTE` e `MECANICO`).

## 2. Navegação e Visão Geral dos Dados Reais (~1 min)
1. No **Painel Inicial**, destaque os indicadores ao vivo dos **5 meses de operação** (OS pendentes, faturamento, posição financeira do mês e alertas de peças críticas/abaixo do mínimo).
2. Passe rapidamente o olhar pelos grupos do menu lateral (*Base & Estoque*, *Operações*, *Financeiro*, *Análise & Gestão*), mostrando a organização integrada e a aba **Usuários & Auditoria → Trilha de Auditoria** com os quase 900 eventos rastreados.

## 3. Fluxo Integrado 1 — Cadastro & Compras → Estoque + Financeiro (~2 min)
1. Em **Cadastros Base**, mostre rapidamente o CRUD (ex.: busca, filtro `Ativos/Todos/Inativos`, ordenação `A → Z` e máscaras de CPF/CNPJ e Telefone).
2. Abra **Estoque & Inventário → Posição Atual** e mostre o saldo atual e o custo médio de uma peça (ex.: `REL-001` ou `FRE-001`).
3. Vá em **Compras → Histórico e Recebimento**, selecione o pedido em aberto (`PEDIDO`, NF `NF-202612-302`) e clique em **Confirmar Recebimento**.
4. **Prove a integração:**
   - Volte em **Estoque → Extrato de Movimentações**: mostre o registro `ENTRADA_COMPRA`, o saldo atualizado e o custo médio recalculado;
   - Vá em **Financeiro → Contas a Pagar**: mostre as 2 parcelas criadas automaticamente vinculadas ao fornecedor.

## 4. Fluxo Integrado 2 — Ordem de Serviço (Motos) → Estoque + Vendas + Financeiro (~2 min)
1. Abra **Ordens de Serviço → Gerenciar e Faturar** e selecione a OS `CONCLUIDA` (`OS-2026-00063` — ou outra que preferir).
2. Mostre os serviços, peças (`Baixado = Sim`), o **Histórico de Status** (que registra timestamps de cada etapa para medir *lead time* na 2ª VA) e o **Comprovante da OS**.
3. Clique em **Faturar OS** (ex.: pagamento `PIX` à vista).
4. **Prove a integração:**
   - Vá em **Vendas → Histórico e Comprovantes**: mostre a nova venda gerada automaticamente com `Origem = OS` + comprovante;
   - Vá em **Financeiro → Fluxo de Caixa**: mostre a entrada correspondente já contabilizada no saldo realizado.

## 5. Venda de Balcão & Conciliação Financeira (~1,5 min)
1. *(Opcional se houver tempo)* Em **Vendas → Histórico**, converta o orçamento aberto `VND-2026-00108` em venda (mostrando a baixa imediata no Estoque).
2. Em **Financeiro → Conciliação**, mostre o histórico das 15 conciliações mensais fechadas (Jul–Nov) e feche a conciliação de Dezembro de uma conta (ex.: `Caixa Balcão`), explicando que os lançamentos conciliados ficam travados por trigger no PostgreSQL.

## 6. Encerramento — Conexão com a 2ª VA (~30 s)
- Reforce que todos os dados gerados ao longo dos 5 meses preservam histórico imutável (snapshots de preço/custo, movimentações append-only e histórico de status de OS) diretamente no PostgreSQL do Supabase, prontos para alimentar os KPIs e o Dashboard BI da 2ª VA sem uso de dados externos.
