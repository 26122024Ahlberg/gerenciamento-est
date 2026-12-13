# Relatório de Cronograma — Vértice ERP

Comparação entre o cronograma original e o que existe no projeto em **06/11/2026**.
Nenhuma data foi presumida: cada data abaixo vem de uma evidência listada na seção 1. Quando não há evidência, a data aparece como **não verificada**.

## 1. Evidências disponíveis
| # | Evidência | O que comprova | Confiabilidade |
|---|---|---|---|
| E1 | **Histórico Git:** um único commit, `048d40f`, "Primeira versao do sistema de gerenciamento de estoque", em **30/10/2026 19:55 (-03:00)**, com 19 arquivos | Front-end existente até 30/10: seleção de perfil, login demonstrativo, menus por perfil, dashboard com dados fictícios e módulo de produtos salvo no `localStorage` do navegador | Alta |
| E2 | Conteúdo do commit E1: o README diz "Não precisa instalar nada", "Dados salvos no `localStorage`", "Vendas, notas e movimentações do dashboard ainda são fictícias". Em `menus.js`, só Dashboard e Produtos têm página; os demais itens aparecem como "em desenvolvimento" | Em 30/10 ainda **não havia banco de dados nem back-end**, e os módulos de vendas, compras, notas, caixa, clientes, fornecedores e relatórios não existiam | Alta |
| E3 | Data de criação dos arquivos no disco: `index.html`, `login.html`, `js/pages/login.js`, `js/pages/perfil.js`, `js/services/auth-service.js` e `js/data/contas-demo.js` foram criados em **23/10/2026, 20:38–20:41**. A pasta do projeto foi criada em 23/10/2026 20:31 | Essas telas já estavam nesta pasta em 23/10. Não prova quando foram escritas: podem ter sido copiadas de outro local | Média/baixa |
| E4 | Data de criação dos arquivos no disco: `app.py`, `backend/*`, `tests/*` e as páginas de vendas, compras, movimentações, caixa, clientes, fornecedores, comprovantes e relatórios foram criados em **06/11/2026, entre 11:40 e 12:38**. Esses arquivos ainda não estão no Git | Back-end, banco e módulos operacionais foram feitos em 06/11/2026, numa sessão de desenvolvimento com apoio de assistente de IA (Claude Code) | Alta (sessão registrada) |
| E5 | O banco `database/estoque.db` registra `criado_em = 2026-11-06 11:45:07` nos produtos e movimentações iniciais | O banco SQLite foi criado em 06/11/2026 | Alta |

Não foram encontradas outras evidências, como mais commits, branches, tags ou datas em documentos. Por isso, nenhuma entrega pode ser datada dentro das semanas de 02/10 a 23/10.

## 2. Planejado × implementado

Legenda: ✅ concluído · 🟡 parcial · ❌ não implementado · ⚠️ concluído fora do prazo planejado

### Semana 1 — 02 a 09/10: arquitetura, banco de dados, cadastro de usuário, seleção de perfil e login
| Item planejado | Situação | Data comprovada | Observação |
|---|---|---|---|
| Arquitetura | ⚠️ ✅ | Front-end: até 30/10 (E1). Back-end Flask + API REST: 06/11 (E4) | A arquitetura cliente-servidor só existe desde 06/11. Antes era um front-end isolado com `localStorage` (E2) |
| Banco de dados | ⚠️ ✅ | 06/11/2026 (E4, E5) | SQLite com 12 tabelas, chaves estrangeiras, CHECKs e transações. Ver `DOCUMENTACAO_BANCO.md` |
| Cadastro de usuário | ⚠️ ✅ | 06/11/2026 | "Solicitar cadastro" (nome, usuário, e-mail, senha e confirmação) grava em `usuarios` com hash e checagem de duplicidade; a conta fica inativa até o gerente aprovar |
| Seleção de perfil | ✅ | Até 30/10 (E1); arquivo no disco desde 23/10 (E3) | Data dentro da semana 1: **não verificada** |
| Login | ⚠️ ✅ | Tela até 30/10 (E1); validação no servidor em 06/11 | Senha conferida pelo hash no banco, sessão em cookie e logout |

### Semana 2 — 10 a 16/10: menus, permissões, produtos e estoque
| Item planejado | Situação | Data comprovada | Observação |
|---|---|---|---|
| Menus | ✅ | Até 30/10 (E1) | Menus diferentes para gerente e funcionário. Data dentro da semana 2: **não verificada** |
| Permissões | ⚠️ ✅ | Telas até 30/10 (E1); servidor em 06/11 | Verificadas nas telas e também na API: funcionário recebe 403 em operações de gerente |
| Produtos | ⚠️ ✅ | Telas até 30/10 (E1); gravação no banco em 06/11 (E4) | Cadastro, edição, exclusão, pesquisa e filtros. Até 30/10 os dados ficavam só no navegador |
| Estoque (quantidade, mínimo, alertas) | ⚠️ ✅ | Alertas até 30/10 (E1); movimentações no banco em 06/11 (E4) | Histórico de entradas e saídas com saldo anterior e posterior desde 06/11 |

### Semana 3 — 17 a 23/10: vendas, compras e notas fiscais
| Item planejado | Situação | Data comprovada | Observação |
|---|---|---|---|
| Vendas | ⚠️ ✅ | 06/11 (E4) | Baixa o estoque, bloqueia venda sem estoque e gera entrada no caixa, tudo numa só transação |
| Compras | ⚠️ ✅ | 06/11 (E4) | Aumenta o estoque e gera saída no caixa |
| Notas fiscais | ⚠️ 🟡 | 06/11 (E4) | Implementadas como **comprovantes demonstrativos, sem validade fiscal**. Não há NF-e/NFC-e, XML, chave de acesso nem SEFAZ |

### Semana 4 — 24 a 30/10: fluxo de caixa, clientes, fornecedores, relatórios e administração
| Item planejado | Situação | Data comprovada | Observação |
|---|---|---|---|
| Fluxo de caixa | ⚠️ ✅ | 06/11 (E4) | Entradas, saídas, saldo, histórico e lançamentos manuais |
| Clientes | ⚠️ ✅ | 06/11 (E4) | Cadastro completo com validação e bloqueio de duplicidade |
| Fornecedores | ⚠️ ✅ | Tabela em 06/11; tela em 06/11 (E4) | Em 30/10 o fornecedor era só um texto no cadastro do produto |
| Relatórios | ⚠️ ✅ | 06/11 (E4) | 6 relatórios com filtro de período, CSV e impressão |
| Administração (Usuários e Permissões, Configurações) | ⚠️ ✅ | 06/11/2026 | Gerente lista, cadastra, edita, ativa/desativa e aprova usuários; configurações da empresa salvas no banco |

### Semana 5 — 31/10 até início de novembro: integração, testes, correções, documentação e apresentação
| Item planejado | Situação | Data comprovada | Observação |
|---|---|---|---|
| Integração | ✅ | 06/11 (E4) | Telas → API → banco. Venda e compra integradas com estoque, caixa e comprovantes |
| Testes | ✅ | 06/11 (E4) | 33 testes automatizados, todos aprovados em 06/11/2026 |
| Correções | ✅ | 06/11 | Auditoria de rotas, banco e integridade feita em 06/11. Nenhum erro de código encontrado |
| Documentação | ✅ | 06/11 (E4) | `README.md`, `DOCUMENTACAO_BANCO.md`, este relatório e `ROTEIRO_APRESENTACAO.md` |
| Apresentação | 🟡 | — | Roteiro pronto; a apresentação ainda não ocorreu |

## 3. Resumo
| Semana planejada | Itens | Concluídos | Parciais | Não feitos | Entregue no prazo (comprovado) |
|---|---|---|---|---|---|
| 1 — 02 a 09/10 | 5 | 5 | 0 | 0 | Não: banco, cadastro e login no servidor em 06/11 |
| 2 — 10 a 16/10 | 4 | 4 | 0 | 0 | Parcial: menus até 30/10; permissões no servidor em 06/11 |
| 3 — 17 a 23/10 | 3 | 2 | 1 | 0 | Não: concluído em 06/11 |
| 4 — 24 a 30/10 | 5 | 5 | 0 | 0 | Não: concluído em 06/11 |
| 5 — 31/10 a nov. | 5 | 4 | 1 | 0 | Sim (início de novembro) |

**Escopo final:** 20 de 22 itens concluídos e 2 parciais (notas fiscais apenas demonstrativas; apresentação ainda não realizada).

## 4. Pendências
1. **Recuperação de senha** por e-mail (hoje o gerente redefine a senha em Usuários e Permissões).
2. **Permissões configuráveis** por usuário (hoje são fixas por perfil: gerente e funcionário).
3. **Nota fiscal oficial (NF-e/NFC-e):** fora do escopo acadêmico. Existe apenas o comprovante demonstrativo.
4. **Cancelamento e estorno** de vendas e compras (o campo `status` já prevê "cancelada").
5. **Registrar a versão atual no Git:** tudo o que foi feito em 06/11 ainda não tem commit. Sem isso, o histórico mostra apenas a versão de 30/10.

## 5. Divergências em relação ao cronograma
1. **O banco de dados atrasou.** Estava planejado para a semana 1 (02–09/10) e só existe desde 06/11 (E4, E5). Até 30/10 o sistema guardava dados apenas no navegador (E2). Como o banco é a base dos outros módulos, as semanas 3 e 4 também ficaram para 06/11.
2. **A ordem de execução mudou.** As telas de produtos, menus e login vieram antes do banco, com dados no navegador e depois ligados à API. O planejado era o banco primeiro.
3. **Concentração no fim.** Os módulos das semanas 3 e 4 e a integração foram feitos no mesmo dia, 06/11, dentro do período da semana 5.
4. **Escopo de notas fiscais reduzido.** Ficaram como comprovantes demonstrativos, sem validade fiscal.
5. **Autenticação e administração no fim.** Login no servidor, cadastro de usuário, permissões na API e administração (semanas 1, 2 e 4) foram concluídos em 06/11.
6. **Pouca rastreabilidade.** Só há um commit (30/10). Não é possível comprovar o andamento semanal entre 02/10 e 30/10.
