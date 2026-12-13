# Auditoria Final — Vértice ERP

**Data da auditoria:** 13/11/2026 · **Avaliação:** 14/11/2026
**Escopo:** código (`backend/`, `js/`, páginas `.html`), banco SQLite, rotas, testes e documentação.
**Referência:** o cronograma original de cinco etapas, sem alterações.

> Nenhum código foi alterado nesta auditoria. Os testes rodaram em bancos temporários ou em **cópias** do banco real.
> O MD5 de `database/estoque.db` foi `e8301a4e449207823fe0f666eba19979` antes e depois de todos os testes, ou seja, o banco real não foi tocado.

---

## 0. Como cada item foi verificado

| Verificação | Comando / script | Resultado |
|---|---|---|
| Testes automatizados (unittest) | `.venv/bin/python -m unittest discover -s tests -v` | **41/41 OK** (≈54 s) |
| Integração ponta a ponta, **com login obrigatório**, numa cópia do banco real. Após cada operação, o script lê o SQLite direto para confirmar a gravação | script da auditoria, `integracao.py`, fora do projeto | **53/53 OK** |
| Servidor real (`app.py`) via HTTP, numa outra cópia do banco | `ESTOQUE_DB=<cópia> PORTA=5097 .venv/bin/python app.py` + `curl` | 17 páginas → 200; `database/estoque.db`, `app.py` e `backend/db.py` → 404; login gera cookie `HttpOnly; SameSite=Lax`; venda gravada na cópia |
| Integridade do banco real e dos 3 backups (somente leitura, `mode=ro`) | `PRAGMA integrity_check`, `foreign_key_check` e checagens de consistência | Todos `ok`, sem violação de FK. Estoque = soma das movimentações em todos os produtos |
| Restauração de backup (cópia de `estoque-backup-20261106-122827.db`) | `create_app` na cópia | Migra o esquema antigo e funciona: login 200, documentos 200, venda 201 |
| Sintaxe do JavaScript | `node --check` em todos os `js/**/*.js` | Sem erros |
| IDs do DOM usados pelos scripts × IDs no HTML | script de checagem cruzada | Sem IDs faltando (os 4 alertas eram falsos positivos: campos buscados por `name`) |
| Interface no navegador (cliques, modais, impressão, CSV) | — | **Não testada** (não há testes de front-end) |

**Estado do banco real:** 5 produtos, 4 fornecedores, 1 cliente, 3 usuários (`admin`, `funcionario` e `ahlberg`, todos ativos), **0 vendas, 0 compras, 0 lançamentos, 0 comprovantes**.

**Legenda de status**
- **CONCLUÍDO E TESTADO:** a operação funciona e persiste no SQLite, confirmado por teste automatizado e/ou pela integração desta auditoria.
- **IMPLEMENTADO, MAS NÃO TESTADO:** o código existe e é servido, mas nenhum teste exercitou o comportamento (em geral, comportamento só da tela).
- **PARCIAL:** parte do requisito existe ou funciona, com lacunas verificadas.
- **NÃO IMPLEMENTADO:** não há rota nem código (verificado: rota → 404).

---

## 1. Checklist por etapa

### Etapa 1 — 02 a 09/10: arquitetura, banco SQLite, cadastro de usuários, seleção de perfil, login, autenticação e sessões

| Requisito | Status | Evidências |
|---|---|---|
| Arquitetura (front HTML/CSS/JS → API Flask → SQLite, mesma origem) | **CONCLUÍDO E TESTADO** | `app.py`, `backend/__init__.py:19-85` (blueprints, só serve `.html`, `css/` e `js/`). Testes `test_serve_front_e_protege_arquivos`. Smoke HTTP: páginas 200, arquivos internos 404 |
| Banco SQLite (12 tabelas, FKs, CHECKs, índices, migração, carga inicial sem duplicar) | **CONCLUÍDO E TESTADO** | `backend/schema.sql`, `backend/db.py:116-148`. Testes `test_cria_tabelas_e_semeia_cinco_produtos`, `test_reiniciar_nao_duplica_nem_apaga`, `test_nao_semeia_se_banco_tem_produtos`, `test_migracao_banco_antigo_sem_endereco`. `integrity_check` ok |
| Cadastro de usuários (solicitação pública → conta inativa → aprovação do gerente) | **CONCLUÍDO E TESTADO** | `POST /api/auth/cadastro` (`backend/auth.py:150-165`), `cadastro.html`, `js/pages/cadastro.js`. Teste `test_solicitar_cadastro_hash_duplicidade_e_aprovacao`. Integração: gravou `perfil=usuario, ativo=0`, hash `pbkdf2:sha256`; a conta pendente leva 403 e, depois de aprovada, faz login |
| Seleção de perfil | **CONCLUÍDO E TESTADO** (regra no servidor) | `index.html`, `js/pages/login.js` (`?perfil=`), `auth.py:183-185`: conta de outro perfil → 403. Teste `test_contas_demonstrativas_e_perfil`. A tela em si não tem teste automatizado |
| Login (usuário ou e-mail, sem diferenciar maiúsculas) | **CONCLUÍDO E TESTADO** | `POST /api/auth/login` (`auth.py:168-189`). Integração: login por usuário e por `ADMIN@VERTICE.COM`; senha errada → 401 |
| Autenticação (senha com hash, API inteira exige login) | **CONCLUÍDO E TESTADO** | `auth.verificar_acesso` (`auth.py:75-96`), registrado em `before_request`. Teste `test_api_exige_login`. Integração: sem cookie → 401 |
| Sessões (cookie assinado, "lembrar" por 7 dias, sobrevive ao reinício, logout, conta desativada perde o acesso) | **CONCLUÍDO E TESTADO** (com ressalva) | `auth.chave_secreta` (chave guardada no banco), `__init__.py:36-37`. Testes `test_logout_encerra_sessao`, `test_configuracoes_persistem_e_sessao_sobrevive_ao_reinicio`, `test_gerente_administra_usuarios`. **Ressalva verificada:** a sessão não tem estado no servidor. Um cookie copiado **antes** do logout continua válido (ver bug B5) |

### Etapa 2 — 10 a 16/10: dashboards por perfil, permissões, CRUD de produtos, entradas/saídas de estoque e alertas

| Requisito | Status | Evidências |
|---|---|---|
| Dados do dashboard calculados no banco | **CONCLUÍDO E TESTADO** | `GET /api/dashboard` (`backend/dashboard.py`). Testes `test_dashboard_atualiza` e `test_dashboard_reflete_vendas`. Integração: `skus` igual ao `COUNT(*)` do SQLite |
| Dashboard **diferente por perfil** | **IMPLEMENTADO, MAS NÃO TESTADO** | A diferença está só na tela (`js/pages/dashboard.js:17-45`): botões de ação e 4º indicador ("Valor em estoque" para o gerente, "Movimentações hoje" para o funcionário). A API devolve os mesmos dados aos dois perfis, inclusive o valor de custo (ver B4) |
| Permissões por perfil (bloqueio no servidor) | **CONCLUÍDO E TESTADO** | `auth.py:32-35` e `75-96` (lista do que o funcionário pode acessar; o resto é negado por padrão). Menus em `js/data/menus.js`; `js/layout.js:18-22` redireciona páginas fora do menu. Teste `test_permissoes_do_funcionario_no_backend`. Integração: 12 rotas de gerente → 403 para o funcionário |
| CRUD de produtos (validação, código único, pesquisa sem acento, filtros) | **CONCLUÍDO E TESTADO** | `backend/produtos.py` (`GET/POST /api/produtos`, `GET/PUT/DELETE /api/produtos/<id>`). Testes `test_cadastrar`, `test_validacoes`, `test_codigo_duplicado`, `test_editar_e_registrar_movimentacao`, `test_excluir`, `test_excluir_respeita_vendas`, `test_pesquisa`. Integração: criar, editar e excluir confirmados no SQLite |
| Entradas/saídas de estoque automáticas (saldo inicial, venda, compra, ajuste por edição) com histórico | **CONCLUÍDO E TESTADO** | `db.registrar_movimentacao`, `GET /api/movimentacoes` (filtros `tipo`, `origem`, `busca`). Testes `test_venda_com_estoque_suficiente`, `test_compra_aumenta_estoque_e_gera_saida`, `test_editar_e_registrar_movimentacao`. Integração: estoque = soma das movimentações em todos os produtos |
| Entrada/saída **avulsa** com motivo (perda, devolução, inventário) | **PARCIAL** | Não existe rota própria (`POST /api/movimentacoes` → 404). O único caminho é editar a quantidade do produto, e o motivo gravado é sempre "Ajuste manual (edição do produto)". A tela `movimentacoes.html` só consulta |
| Alertas de estoque baixo/zerado | **CONCLUÍDO E TESTADO** (API) | `GET /api/produtos/estoque-baixo`; o campo `alerta` vem na resposta de criar e editar. Teste `test_alertas_estoque_baixo`. O selo no menu, o sino e a faixa na tela (`js/layout.js:101-144`) **não foram testados** |

### Etapa 3 — 17 a 23/10: vendas, compras, itens, atualização de estoque, lançamentos financeiros e notas fiscais demonstrativas

| Requisito | Status | Evidências |
|---|---|---|
| Vendas (cliente cadastrado ou consumidor final, formas de pagamento, histórico, resumo) | **CONCLUÍDO E TESTADO** | `backend/vendas.py`, `GET/POST /api/vendas`. Testes `test_venda_*` (5) e `test_cliente_com_venda_nao_pode_ser_excluido`. Integração: venda feita pelo funcionário gravada com `usuario_id=2` |
| Cancelamento/estorno de venda | **NÃO IMPLEMENTADO** | `POST /api/vendas/<id>/cancelar` → 404. O status `cancelada` existe no esquema, mas nunca é usado (0 registros) |
| Compras (fornecedor cadastrado ou novo, custo por item, número da nota) | **CONCLUÍDO E TESTADO** | `backend/compras.py`, `GET/POST /api/compras`. Testes `test_compra_aumenta_estoque_e_gera_saida`, `test_compra_validacoes`, `test_fornecedor_crud_e_vinculos` |
| Itens de venda/compra | **CONCLUÍDO E TESTADO** | Tabelas `itens_venda` e `itens_compra` (produto com RESTRICT). Integração: `(3, 25.0, 75.0)` gravado. Item repetido tem a quantidade somada (`test_venda_mesmo_produto_repetido_soma_quantidade`) |
| Atualização de estoque, atômica | **CONCLUÍDO E TESTADO** | `comum.executar_transacao` (`BEGIN IMMEDIATE`) e baixa condicional `WHERE quantidade >= ?` (`vendas.py:143-149`). Teste `test_venda_com_estoque_insuficiente_nao_grava_nada`. Integração: venda sem estoque → 409, sem nenhuma venda, baixa ou lançamento gravados |
| Lançamentos financeiros automáticos (venda → receita, compra → despesa) | **CONCLUÍDO E TESTADO** | `vendas.py:153-157`, `compras.py:122-127`. Integração: `('receita', 75.0)` e `('despesa', 95.0)` vinculados à operação |
| Notas fiscais **demonstrativas** (comprovantes) | **CONCLUÍDO E TESTADO** | `backend/documentos.py` (`GET/POST /api/documentos`, `/<id>`, `/pendentes`), `notas.html`, `comprovante.html`. Testes `test_comprovantes_demonstrativos` e `test_comprovante_vinculado_e_com_dados_da_empresa`. Aviso "sem validade fiscal" confirmado; um comprovante por operação. **Imprimir/PDF** (`window.print`) não foi testado |

### Etapa 4 — 24 a 30/10: fluxo de caixa, clientes, fornecedores, relatórios, usuários, permissões e configurações

| Requisito | Status | Evidências |
|---|---|---|
| Fluxo de caixa (entradas, saídas, saldo total e do mês, lançamento manual, filtros) | **CONCLUÍDO E TESTADO** | `backend/financeiro.py`, `caixa.html`. Teste `test_saldo_e_lancamento_manual`. Integração: saldo da API = `SUM` direto no SQLite; funcionário consulta (200) mas não lança (403) |
| Editar/excluir lançamento manual | **NÃO IMPLEMENTADO** | `PUT` e `DELETE /api/financeiro/1` → 404 (limitação já citada no README) |
| Clientes (CRUD, CPF/CNPJ único, bloqueio de exclusão quando há venda) | **CONCLUÍDO E TESTADO** | `backend/cadastros.py`, `clientes.html`, `js/pages/pessoas.js`. Testes `test_cliente_crud_e_pesquisa`, `test_cliente_validacoes_e_documento_duplicado`, `test_cliente_com_venda_nao_pode_ser_excluido` |
| Fornecedores (CRUD, nome e documento únicos, bloqueio de exclusão quando há compra ou produto) | **CONCLUÍDO E TESTADO** | Mesmo módulo, `fornecedores.html`. Teste `test_fornecedor_crud_e_vinculos`. Integração: 409 quando há compra |
| Relatórios (6 tipos, filtro de período) | **CONCLUÍDO E TESTADO** | `backend/relatorios.py`, `GET /api/relatorios/<tipo>`. Teste `test_relatorios_com_dados_reais_e_periodo`. Integração: os 6 tipos → 200 |
| Exportar CSV / imprimir relatório | **IMPLEMENTADO, MAS NÃO TESTADO** | `js/pages/relatorios.js:66-116` (CSV com `;`, BOM e `window.print`) |
| Usuários (listar, criar, editar, trocar senha, ativar/desativar, aprovar) | **CONCLUÍDO E TESTADO** | `auth.py:206-274`, `usuarios.html`. Testes `test_gerente_administra_usuarios` e `test_solicitar_cadastro_...`. Proteções: o gerente não se desativa nem se rebaixa, e sempre resta um gerente ativo |
| Permissões (administração) | **PARCIAL** | Só é possível trocar o **perfil** do usuário (gerente/funcionário). As permissões são fixas por perfil no código (`auth.py:33-35`); não há permissão configurável por usuário ou por módulo. Promover funcionário a gerente não tem teste dedicado |
| Configurações (dados da empresa nos comprovantes) | **CONCLUÍDO E TESTADO** | `GET/PUT /api/configuracoes`, `configuracoes.html`. Teste `test_configuracoes_persistem_...`. Integração: nome da empresa aparece no comprovante. A chave `_secret_key` não é exposta |

### Etapa 5 — 31/10 a 1ª semana de novembro: integração, testes, correções, documentação, backup e apresentação

| Requisito | Status | Evidências |
|---|---|---|
| Integração (telas → API → banco; venda/compra → estoque → caixa → comprovante → relatório) | **CONCLUÍDO E TESTADO** (camada API/banco) | Integração 53/53 e smoke HTTP. O fluxo completo **pela interface** não foi testado automaticamente |
| Testes automatizados | **CONCLUÍDO E TESTADO** (backend) | 4 arquivos, **41 testes, 41 OK**. Não há testes de front-end (JS), de carga ou de limites (ver B2) |
| Correções | **PARCIAL** | Esta auditoria encontrou bugs ainda abertos (seção 3) |
| Documentação | **PARCIAL** | `README.md`, `DOCUMENTACAO_BANCO.md`, `RELATORIO_CRONOGRAMA.md` e `ROTEIRO_APRESENTACAO.md` existem, mas têm trechos desatualizados ou contraditórios (seção 3, D1 a D5) |
| Backup | **PARCIAL** | Existem 3 cópias manuais em `database/` (`estoque-backup-20261106-*.db`), todas íntegras, e a restauração de uma delas foi testada com sucesso. **Não há** rotina, script ou rota de backup (`/api/backup` → 404), nem instrução de backup/restauração na documentação. A pasta `database/` está no `.gitignore` |
| Apresentação | **PARCIAL** | `ROTEIRO_APRESENTACAO.md` existe, mas contradiz o sistema atual (D2) e cita 33 testes (D1). A apresentação acontece em 14/11 |

**Fora do cronograma, mas crítico:** o Git tem **um único commit** (`048d40f`, 30/10/2026 19:55). Todo o back-end, os testes, as páginas novas e a documentação estão **sem commit** (`git status`: 14 arquivos modificados e 33 entradas não rastreadas, entre arquivos e pastas, já contando este relatório). Há ainda 2 exclusões já preparadas no stage (`js/data/dashboard-mock.js` e `js/data/produtos-seed.js`).

### Resumo

| Etapa | Concluído e testado | Implementado, não testado | Parcial | Não implementado |
|---|---|---|---|---|
| 1 | 7 | 0 | 0 | 0 |
| 2 | 5 | 1 | 1 | 0 |
| 3 | 6 | 0 | 0 | 1 |
| 4 | 6 | 1 | 1 | 1 |
| 5 | 2 | 0 | 4 | 0 |
| **Total (36)** | **26** | **2** | **6** | **2** |

---

## 2. Funcionalidades faltantes

1. **Cancelamento/estorno de vendas e compras.** Sem rota; os status `cancelada` e `pendente` existem no esquema, mas não são usados.
2. **Entrada/saída avulsa de estoque com motivo** (perda, avaria, devolução, inventário). Hoje só é possível editando a quantidade do produto.
3. **Editar/excluir lançamentos manuais** do caixa.
4. **Rotina de backup/restauração** documentada (script, botão ou instrução no README).
5. **Permissões configuráveis.** Hoje são fixas por perfil.
6. **Testes de interface** (nenhum teste cobre o JavaScript das telas).
7. **Recuperação de senha** (o gerente redefine a senha manualmente; limitação já documentada).
8. **Nota fiscal oficial** (NF-e/NFC-e): fora do escopo; existe só o comprovante demonstrativo, que é o que o cronograma pede.

---

## 3. Bugs encontrados

### Código (todos reproduzidos nesta auditoria, em cópia do banco)

| # | Gravidade | Bug | Reprodução / evidência |
|---|---|---|---|
| **B1** | **Alta (risco na apresentação)** | **"Restaurar demo" devolve ao estoque unidades já vendidas.** A venda e a receita continuam no banco, mas o estoque volta ao valor original. Também apaga produtos criados que não tenham venda nem compra | Cabo HDMI: 160 → venda de 5 → 155 → `POST /api/produtos/restaurar-demo` → **160**. Código em `backend/produtos.py:348-391`. O botão aparece para o gerente em `produtos.html` (`js/pages/produtos.js:30-35`) |
| **B2** | Média | Quantidade enorme (≥ 2⁶³) derruba a requisição com **HTTP 500** (`OverflowError`, que o handler de `sqlite3.Error` não captura), em vez de dar erro de validação | `POST /api/compras` com `quantidade: 1e19` e `POST /api/produtos` com `quantidade: "99999999999999999999"` → 500 ("The server encountered an internal error…"). Falta limite máximo em `produtos.validar` e `comum.ler_itens` |
| **B3** | Baixa | Na venda, um `clienteId` inválido (ex.: `"abc"`) é ignorado sem aviso, e a venda é gravada como consumidor final | `POST /api/vendas` com `clienteId: "abc"` → 201. `vendas.py:101` |
| **B4** | Baixa (sigilo) | O funcionário recebe **preço de custo** e **valor de estoque a custo** pela API; só a tela esconde | `GET /api/produtos/<id>` traz `precoCusto`; `GET /api/dashboard` traz `estoque.valorCusto`, ambos com sessão de funcionário |
| **B5** | Baixa (segurança) | Logout não invalida um cookie copiado (a sessão não tem estado no servidor) e não há limite de tentativas de login | Cookie capturado antes do logout → `GET /api/produtos` 200 depois do logout. 20 senhas erradas seguidas → todas 401, sem bloqueio |
| **B6** | Baixa | A solicitação pública de cadastro aceita qualquer texto em "cargo" (ex.: "Gerente Geral"), que aparece na barra superior. O perfil continua `usuario`, então não há escalada de privilégio | `POST /api/auth/cadastro` com `cargo: "Gerente Geral"` → gravado |
| **B7** | Baixa (decisão de projeto) | Excluir um produto sem vendas/compras apaga também o histórico de movimentações dele (`ON DELETE CASCADE`) | Produto com 2 movimentações → excluído → 0. Comportamento documentado em `schema.sql:53`, mas perde rastreabilidade |
| **B8** | Baixa (lida no código, não reproduzida por volume) | A busca do histórico de vendas/compras é feita **depois** do `LIMIT 300`; com mais de 300 registros, vendas antigas não aparecem na pesquisa | `vendas.py:32-73`, `compras.py:14-55` |

### Documentação

| # | Problema | Onde |
|---|---|---|
| **D1** | Todos os documentos dizem "33 testes"; o projeto tem **41** | `README.md:43`, `ROTEIRO_APRESENTACAO.md:54`, `DOCUMENTACAO_BANCO.md:238`, `RELATORIO_CRONOGRAMA.md:58` |
| **D2** | O roteiro diz "Observação honesta: o login é demonstrativo" e lista "autenticação real no servidor" como próximo passo. **Isso contradiz o sistema**: o login já é validado no servidor | `ROTEIRO_APRESENTACAO.md:14` e `:55` |
| **D3** | O README não lista `backend/auth.py`, `cadastro.html`, `usuarios.html`, `configuracoes.html` nem `js/pages/{cadastro,usuarios,configuracoes}.js`. A tabela da API omite `/api/auth/*`, `/api/usuarios` e `/api/configuracoes`. A linha 130 fala em "autenticação demonstrativa" | `README.md:106-134` e `:136-148` |
| **D4** | `RELATORIO_CRONOGRAMA.md` não avalia "backup" nem "dashboards por perfil" (itens do cronograma original) e afirma "Nenhum erro de código encontrado", o que não se confirma (B1 a B8) | `RELATORIO_CRONOGRAMA.md:52-60` |
| **D5** | Rótulo do perfil diferente entre front e back: "Usuário" (`js/services/auth-service.js:16`) e "Funcionário" (`backend/auth.py:15`) | — |

---

## 4. Prioridades de correção para a avaliação de 14/11

Ordem sugerida, da mais urgente para a menos, considerando risco × tempo:

| Prioridade | Ação | Por quê | Esforço |
|---|---|---|---|
| **P0** | **Fazer commit de todo o trabalho no Git** (incluindo `AUDITORIA_FINAL_13-11.md`) | Hoje o histórico só mostra a versão de 30/10; tudo o mais pode se perder e não aparece como entregue | 5 min |
| **P0** | **Fazer backup do banco antes de apresentar** (`cp database/estoque.db database/estoque-backup-AAAAMMDD-HHMMSS.db`) | Permite voltar ao estado limpo se algo der errado ao vivo | 1 min |
| **P0** | **Não usar "Restaurar demo" durante a apresentação**, ou corrigir B1 (bloquear quando houver vendas/compras, ou esconder o botão) | Se clicado depois da venda do roteiro, o estoque "volta" e contradiz o caixa e os relatórios na frente do professor | 0 min (evitar) / 15 min (corrigir) |
| **P1** | Corrigir D2 e D1 no roteiro e no README (41 testes; remover "login demonstrativo"; listar rotas de auth/usuários/configurações) | O roteiro faria você dizer algo falso sobre o próprio sistema | 15 min |
| **P1** | **Ensaiar o roteiro inteiro no navegador** com os dois perfis (gerente e funcionário), incluindo imprimir comprovante e exportar CSV | A interface não tem teste automatizado; é a parte com menos evidência | 20 min |
| **P1** | Documentar o procedimento de backup/restauração no README (copiar e restaurar o `.db`; a restauração foi testada nesta auditoria) | Fecha o item "backup" da etapa 5 com evidência | 10 min |
| **P2** | Corrigir B2: limite de quantidade (ex.: ≤ 1.000.000) em `produtos.validar` e `comum.ler_itens`, com teste | Evita erro 500 se o professor testar valores absurdos | 15 min |
| **P2** | Corrigir B3: `clienteId` inválido → 400, com teste | Validação consistente com o resto da API | 10 min |
| **P3** | B4 (ocultar custo do funcionário na API), B5 (limite de tentativas de login), B6, B8 | Melhorias reais, mas de baixo risco para amanhã | — |
| **P3** | Cancelamento de vendas, movimentação avulsa e edição de lançamentos | Funcionalidades novas: não iniciar na véspera | — |

**Não fazer amanhã:** mudanças grandes no esquema do banco ou em fluxos de venda/compra. Os testes atuais estão verdes e cobrem esses fluxos; qualquer alteração deve vir acompanhada de `unittest` rodando outra vez (41/41).

---

## 5. Comandos para reproduzir esta auditoria

```bash
cd "/Users/ahlberg/Documents/Projeto gerenciamento de estoque "
.venv/bin/python -m unittest discover -s tests -v                     # 41 testes, banco temporário
md5 database/estoque.db                                               # compare antes e depois
# Servidor numa cópia do banco (não toca no real):
cp database/estoque.db /tmp/copia.db && ESTOQUE_DB=/tmp/copia.db PORTA=5097 .venv/bin/python app.py
```
