# Documentação do Banco de Dados — Vértice ERP

## 1. Qual banco é usado e onde ele fica
- **SGBD:** SQLite 3, um banco relacional guardado num único arquivo, sem servidor separado.
- **Arquivo:** `database/estoque.db`, dentro da pasta do projeto.
  - Pode ser trocado pela variável de ambiente `ESTOQUE_DB`, que os testes usam para criar um banco temporário.
- **Quem acessa:** somente o back-end Flask (`backend/db.py`), com o módulo `sqlite3` do Python.
  - O navegador não acessa o banco diretamente: as telas chamam a API (`fetch('/api/...')`) e a API lê e grava no arquivo.
- **Esquema:** `backend/schema.sql`, com 12 tabelas.
- **Criação automática:** ao iniciar, o servidor executa o esquema com `CREATE TABLE IF NOT EXISTS`.
  - Tabelas que já existem não são recriadas, e **nenhum dado é apagado**.
  - Bancos de versões anteriores recebem só o que falta: a função `migrar()` adiciona as colunas `fornecedores.endereco` e `usuarios.sessao_versao`, e o esquema cria a tabela `documentos_fiscais`.
- **Chaves estrangeiras:** cada conexão executa `PRAGMA foreign_keys = ON`. Sem isso, o SQLite não faria valer os relacionamentos.
- **Transações:** venda e compra são gravadas dentro de `BEGIN IMMEDIATE ... COMMIT`, ou seja, ou grava tudo ou nada (`backend/comum.py`).

```
Navegador (HTML/CSS/JS) --fetch--> API Flask (backend/*.py) --sqlite3--> database/estoque.db
```

## 2. Tabelas e colunas
PK = chave primária; FK = chave estrangeira. Todas as PKs são `INTEGER PRIMARY KEY AUTOINCREMENT`.

### usuarios
Contas do sistema e responsáveis pelas operações.

| Coluna | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| nome | TEXT | obrigatório |
| usuario | TEXT | obrigatório, único |
| email | TEXT | obrigatório, único |
| senha_hash | TEXT | senha com hash (pbkdf2:sha256), nunca em texto puro |
| perfil | TEXT | `gerente` ou `usuario` (CHECK): o cargo que define as permissões ("Cargo" na tela) |
| cargo | TEXT | descrição livre da função ("Função" na tela); valores genéricos como "Gerente" seguem o perfil |
| ativo | INTEGER | padrão 1 |
| sessao_versao | INTEGER | padrão 0; muda no logout e na troca de senha, invalidando cookies de sessão antigos |
| criado_em | TEXT | data/hora automática |

### fornecedores
| Coluna | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| nome | TEXT | obrigatório, único (sem diferenciar maiúsculas) |
| cnpj | TEXT | único; guarda CPF **ou** CNPJ, só os dígitos |
| email, telefone, endereco | TEXT | opcionais no banco (a API exige o telefone) |
| criado_em | TEXT | automático |

### clientes
| Coluna | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| nome | TEXT | obrigatório |
| cpf_cnpj | TEXT | único, só os dígitos |
| email, telefone, endereco | TEXT | opcionais no banco (a API exige o documento e o telefone) |
| criado_em | TEXT | automático |

### produtos
| Coluna | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| codigo | TEXT | obrigatório, único |
| nome, categoria | TEXT | obrigatórios |
| unidade | TEXT | padrão `un` |
| fornecedor_id | INTEGER | **FK → fornecedores.id** (ON DELETE SET NULL) |
| preco_custo, preco_venda | REAL | ≥ 0 (CHECK) |
| quantidade | INTEGER | ≥ 0 (CHECK): o estoque nunca fica negativo |
| estoque_minimo | INTEGER | ≥ 0; quantidade ≤ mínimo gera alerta |
| descricao | TEXT | padrão vazio |
| criado_em, atualizado_em | TEXT | automáticos |

### movimentacoes_estoque
Histórico de toda alteração de quantidade.

| Coluna | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| produto_id | INTEGER | **FK → produtos.id** (ON DELETE CASCADE) |
| tipo | TEXT | `entrada` ou `saida` |
| quantidade | INTEGER | > 0 |
| saldo_anterior, saldo_posterior | INTEGER | estoque antes e depois |
| motivo | TEXT | "Saldo inicial", "Venda #3", "Compra #2" ou "Ajuste manual (edição do produto)" |
| usuario_id | INTEGER | **FK → usuarios.id** (SET NULL) |
| venda_id | INTEGER | **FK → vendas.id** (SET NULL), opcional |
| compra_id | INTEGER | **FK → compras.id** (SET NULL), opcional |
| criado_em | TEXT | data/hora |

### vendas e itens_venda
| vendas | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| cliente_id | INTEGER | **FK → clientes.id** (RESTRICT); vazio = consumidor final |
| usuario_id | INTEGER | **FK → usuarios.id** (SET NULL), o vendedor |
| data | TEXT | automática |
| total | REAL | ≥ 0 |
| forma_pagamento | TEXT | dinheiro, pix, cartao_debito, cartao_credito, boleto |
| status | TEXT | `concluida` ou `cancelada` |
| observacao | TEXT | padrão vazio |

| itens_venda | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| venda_id | INTEGER | **FK → vendas.id** (CASCADE) |
| produto_id | INTEGER | **FK → produtos.id** (RESTRICT) |
| quantidade | INTEGER | > 0 |
| preco_unitario, subtotal | REAL | ≥ 0 |

### compras e itens_compra
| compras | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| fornecedor_id | INTEGER | **FK → fornecedores.id** (RESTRICT), obrigatório |
| usuario_id | INTEGER | **FK → usuarios.id** (SET NULL) |
| data | TEXT | automática |
| total | REAL | ≥ 0 |
| status | TEXT | `pendente`, `recebida` ou `cancelada` |
| numero_nota | TEXT | número da nota do fornecedor (opcional) |
| observacao | TEXT | padrão vazio |

| itens_compra | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| compra_id | INTEGER | **FK → compras.id** (CASCADE) |
| produto_id | INTEGER | **FK → produtos.id** (RESTRICT) |
| quantidade | INTEGER | > 0 |
| custo_unitario, subtotal | REAL | ≥ 0 |

### lancamentos_financeiros
Fluxo de caixa.

| Coluna | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| tipo | TEXT | `receita` (entrada) ou `despesa` (saída) |
| descricao | TEXT | obrigatório |
| valor | REAL | > 0 |
| categoria | TEXT | "Vendas" e "Compras" nos automáticos; livre nos manuais (padrão "Outros") |
| data | TEXT | data do lançamento |
| venda_id | INTEGER | **FK → vendas.id** (SET NULL): lançamento gerado por venda |
| compra_id | INTEGER | **FK → compras.id** (SET NULL): lançamento gerado por compra |
| usuario_id | INTEGER | **FK → usuarios.id** (SET NULL) |
| criado_em | TEXT | automático |

Lançamento sem `venda_id` e sem `compra_id` é um lançamento manual.

### configuracoes
| Coluna | Tipo | Regras |
|---|---|---|
| chave | TEXT | PK (ex.: `empresa_nome`, `empresa_cnpj`) |
| valor | TEXT | valor salvo pela tela Configurações |
| atualizado_em | TEXT | automático |

A linha `_secret_key` guarda a chave que assina os cookies de sessão. Ela nunca é enviada pela API.

### documentos_fiscais
Comprovantes **demonstrativos, sem validade fiscal**: não são NF-e/NFC-e e não há comunicação com a SEFAZ.

| Coluna | Tipo | Regras |
|---|---|---|
| id | INTEGER | PK |
| tipo | TEXT | `venda` ou `compra` |
| venda_id | INTEGER | **FK → vendas.id** (RESTRICT), **único**: 1 comprovante por venda |
| compra_id | INTEGER | **FK → compras.id** (RESTRICT), **único**: 1 comprovante por compra |
| usuario_id | INTEGER | **FK → usuarios.id** (SET NULL) |
| emitido_em | TEXT | automático |

Um CHECK garante que o comprovante de venda tem só `venda_id`, e o de compra tem só `compra_id`.

## 3. Relacionamentos

### Diagrama
O diagrama em Mermaid aparece desenhado no GitHub e no preview de Markdown do VS Code (com a extensão "Markdown Preview Mermaid Support").

```mermaid
erDiagram
    FORNECEDORES ||--o{ PRODUTOS : "fornece"
    FORNECEDORES ||--o{ COMPRAS : "recebe pedido"
    CLIENTES |o--o{ VENDAS : "compra"
    PRODUTOS ||--o{ MOVIMENTACOES_ESTOQUE : "tem historico"
    PRODUTOS ||--o{ ITENS_VENDA : "vendido em"
    PRODUTOS ||--o{ ITENS_COMPRA : "comprado em"
    VENDAS ||--|{ ITENS_VENDA : "contem"
    COMPRAS ||--|{ ITENS_COMPRA : "contem"
    VENDAS |o--o{ MOVIMENTACOES_ESTOQUE : "gera saida"
    COMPRAS |o--o{ MOVIMENTACOES_ESTOQUE : "gera entrada"
    VENDAS |o--o{ LANCAMENTOS_FINANCEIROS : "gera receita"
    COMPRAS |o--o{ LANCAMENTOS_FINANCEIROS : "gera despesa"
    VENDAS |o--o| DOCUMENTOS_FISCAIS : "comprovante"
    COMPRAS |o--o| DOCUMENTOS_FISCAIS : "comprovante"
    USUARIOS |o--o{ VENDAS : "registra"
    USUARIOS |o--o{ COMPRAS : "registra"
    USUARIOS |o--o{ MOVIMENTACOES_ESTOQUE : "responsavel"
    USUARIOS |o--o{ LANCAMENTOS_FINANCEIROS : "responsavel"
    USUARIOS |o--o{ DOCUMENTOS_FISCAIS : "emite"
```

Versão em texto (`─<` significa "um para muitos"):
```
fornecedores ─< produtos ─< movimentacoes_estoque
clientes     ─< vendas  ─< itens_venda  >─ produtos
fornecedores ─< compras ─< itens_compra >─ produtos
vendas  ─< lancamentos_financeiros (receita)     vendas  ── documentos_fiscais (1:1)
compras ─< lancamentos_financeiros (despesa)     compras ── documentos_fiscais (1:1)
usuarios ─< vendas, compras, movimentacoes_estoque, lancamentos_financeiros, documentos_fiscais
```

### Por que cada regra de exclusão (ON DELETE)
| Regra | Onde | Efeito |
|---|---|---|
| **RESTRICT** | itens_venda/itens_compra → produtos; vendas → clientes; compras → fornecedores; documentos → vendas/compras | Bloqueia a exclusão de algo que já faz parte do histórico. A API responde 409 explicando o vínculo. |
| **CASCADE** | itens → vendas/compras; movimentações → produtos | Os itens só existem dentro da venda ou compra. As movimentações de um produto sem vendas ou compras saem junto com ele. |
| **SET NULL** | referências a usuarios; produtos → fornecedores; movimentações/lançamentos → venda/compra | O registro continua existindo, só perde a referência. |

### Como uma venda percorre o banco (numa única transação)
1. `INSERT` em **vendas**, com o cabeçalho.
2. Para cada produto: `INSERT` em **itens_venda**, e `UPDATE produtos SET quantidade = quantidade - ? WHERE id = ? AND quantidade >= ?`. Se faltar estoque, nada é gravado.
3. `INSERT` em **movimentacoes_estoque** (tipo `saida`, motivo "Venda #N", com saldo anterior e posterior).
4. `INSERT` em **lancamentos_financeiros** (`receita`, `venda_id` = N).
5. `COMMIT`.

A compra é igual, mas com `entrada` no estoque e `despesa` no caixa.

## 4. Os dados estão realmente no banco?
Auditoria feita em 06/11/2026:

- **Banco real (`database/estoque.db`)**, aberto somente para leitura:
  - `PRAGMA integrity_check` = `ok`; `PRAGMA foreign_key_check` = nenhuma violação.
  - Conteúdo: 2 usuários, 4 fornecedores, 5 produtos e 4 movimentações ("Saldo inicial").
  - Ainda não há clientes, vendas, compras nem lançamentos registrados no banco real.
- **Teste de ponta a ponta numa cópia do banco real**, para não alterar o original:
  1. O servidor subiu com a cópia, e a migração criou `documentos_fiscais` sem perder registros.
  2. Pela API foram cadastrados 1 cliente, 1 venda, 1 compra, 1 lançamento manual e 1 comprovante.
  3. Com o servidor parado, as tabelas já tinham os registros: clientes 1, vendas 1, itens_venda 1, compras 1, itens_compra 1, lancamentos 3, movimentações 6, documentos 1.
  4. Depois de reiniciar o servidor, a API devolveu a mesma venda, compra e cliente: **os dados permanecem**.
  5. Consistência conferida:
     - estoque de cada produto = soma das suas movimentações;
     - total da venda = soma dos itens;
     - toda venda e toda compra tem o seu lançamento no caixa;
     - nenhuma chave estrangeira quebrada.
- **Testes automatizados:** 64 de 64 OK em 13/11/2026 (41 da versão auditada + 14 de regressão + 9 de cargos) (`.venv/bin/python -m unittest discover -s tests -v`), incluindo testes de persistência após reiniciar e de migração de banco antigo.

## 5. Como abrir o banco visualmente no VS Code
1. No VS Code, abra a aba **Extensões** (`Cmd+Shift+X`) e instale **"SQLite Viewer"** (autor Florian Klampfer).
2. No Explorador de arquivos do VS Code, clique em `database/estoque.db`. As tabelas aparecem na lateral, e um clique mostra as linhas.
   - Essa extensão só lê o banco, então é seguro abrir mesmo com o servidor ligado.
3. Para **executar SQL** dentro do VS Code, use a extensão **"SQLite"** (autor alexcvzz):
   - `Cmd+Shift+P` → "SQLite: Open Database" → escolha `estoque.db`. Aparece o painel "SQLITE EXPLORER".
   - `Cmd+Shift+P` → "SQLite: New Query", cole uma consulta da seção 6 e use "SQLite: Run Query".

Alternativa sem extensão, pelo Terminal do macOS (o `sqlite3` já vem instalado). A opção `mode=ro` abre só para leitura:
```bash
cd "/Users/ahlberg/Documents/Projeto gerenciamento de estoque "
sqlite3 -header -column "file:database/estoque.db?mode=ro"
```
Comandos úteis dentro do `sqlite3`: `.tables`, `.schema produtos`, `.quit`.

> Antes de apresentar, reinicie o servidor uma vez (`Ctrl+C` e `.venv/bin/python app.py`). Assim um banco criado por uma versão anterior recebe a tabela `documentos_fiscais` e a coluna `fornecedores.endereco`.

## 6. Consultas SQL de demonstração (somente leitura)
Todas foram testadas. Nenhuma altera dados.

```sql
-- 1. Tabelas do banco
SELECT name AS tabela FROM sqlite_master
WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name;

-- 2. Quantos registros há em cada tabela
SELECT 'usuarios' AS tabela, COUNT(*) AS registros FROM usuarios
UNION ALL SELECT 'produtos', COUNT(*) FROM produtos
UNION ALL SELECT 'movimentacoes_estoque', COUNT(*) FROM movimentacoes_estoque
UNION ALL SELECT 'clientes', COUNT(*) FROM clientes
UNION ALL SELECT 'fornecedores', COUNT(*) FROM fornecedores
UNION ALL SELECT 'vendas', COUNT(*) FROM vendas
UNION ALL SELECT 'itens_venda', COUNT(*) FROM itens_venda
UNION ALL SELECT 'compras', COUNT(*) FROM compras
UNION ALL SELECT 'itens_compra', COUNT(*) FROM itens_compra
UNION ALL SELECT 'lancamentos_financeiros', COUNT(*) FROM lancamentos_financeiros
UNION ALL SELECT 'documentos_fiscais', COUNT(*) FROM documentos_fiscais;

-- 3. Produtos com o nome do fornecedor (JOIN pela chave estrangeira)
SELECT p.codigo, p.nome, p.quantidade, p.estoque_minimo, f.nome AS fornecedor
FROM produtos p LEFT JOIN fornecedores f ON f.id = p.fornecedor_id
ORDER BY p.nome;

-- 4. Produtos com estoque baixo (quantidade <= mínimo)
SELECT codigo, nome, quantidade, estoque_minimo,
       CASE WHEN quantidade = 0 THEN 'Sem estoque' ELSE 'Estoque baixo' END AS situacao
FROM produtos WHERE quantidade <= estoque_minimo;

-- 5. Últimas movimentações de estoque
SELECT m.criado_em AS data, p.nome AS produto, m.tipo, m.quantidade,
       m.saldo_anterior, m.saldo_posterior, m.motivo
FROM movimentacoes_estoque m JOIN produtos p ON p.id = m.produto_id
ORDER BY m.id DESC LIMIT 10;

-- 6. Vendas com cliente e itens (JOIN de 4 tabelas)
SELECT v.id AS venda, v.data, COALESCE(c.nome, 'Consumidor final') AS cliente,
       p.nome AS produto, i.quantidade, i.preco_unitario, i.subtotal, v.total
FROM vendas v
LEFT JOIN clientes c ON c.id = v.cliente_id
JOIN itens_venda i ON i.venda_id = v.id
JOIN produtos p ON p.id = i.produto_id
ORDER BY v.id;

-- 7. Compras com fornecedor e itens
SELECT co.id AS compra, co.data, f.nome AS fornecedor, p.nome AS produto,
       i.quantidade, i.custo_unitario, co.total
FROM compras co
JOIN fornecedores f ON f.id = co.fornecedor_id
JOIN itens_compra i ON i.compra_id = co.id
JOIN produtos p ON p.id = i.produto_id;

-- 8. Saldo do fluxo de caixa
SELECT ROUND(SUM(CASE WHEN tipo = 'receita' THEN valor ELSE 0 END), 2) AS entradas,
       ROUND(SUM(CASE WHEN tipo = 'despesa' THEN valor ELSE 0 END), 2) AS saidas,
       ROUND(SUM(CASE WHEN tipo = 'receita' THEN valor ELSE -valor END), 2) AS saldo
FROM lancamentos_financeiros;

-- 9. Lançamentos e sua origem (venda, compra ou manual)
SELECT l.data, l.tipo, l.descricao, l.valor,
       CASE WHEN l.venda_id IS NOT NULL THEN 'Venda #' || l.venda_id
            WHEN l.compra_id IS NOT NULL THEN 'Compra #' || l.compra_id
            ELSE 'Manual' END AS origem
FROM lancamentos_financeiros l ORDER BY l.data DESC;

-- 10. Comprovantes demonstrativos emitidos
SELECT d.id AS comprovante, d.tipo, COALESCE(d.venda_id, d.compra_id) AS operacao, d.emitido_em
FROM documentos_fiscais d;

-- 11. Prova de consistência: estoque atual = soma das movimentações
SELECT p.nome, p.quantidade AS estoque_atual,
       COALESCE(SUM(CASE m.tipo WHEN 'entrada' THEN m.quantidade ELSE -m.quantidade END), 0) AS soma_movimentacoes
FROM produtos p LEFT JOIN movimentacoes_estoque m ON m.produto_id = p.id
GROUP BY p.id;

-- 12. Estrutura e integridade
PRAGMA table_info(produtos);         -- colunas de uma tabela
PRAGMA foreign_key_list(itens_venda); -- chaves estrangeiras de uma tabela
PRAGMA integrity_check;              -- deve responder "ok"
PRAGMA foreign_key_check;            -- sem linhas = nenhum relacionamento quebrado
```

## 7. Limitações
- O login é validado no servidor pela tabela `usuarios` (hash pbkdf2-sha256). Novos funcionários entram com `ativo = 0` até o gerente aprovar.
- CPF/CNPJ é validado pela quantidade de dígitos (11 ou 14) e pela duplicidade, sem conferir os dígitos verificadores.
- SQLite atende bem a um sistema local com um usuário por vez. Para vários usuários simultâneos em rede, o indicado seria PostgreSQL ou MySQL.
