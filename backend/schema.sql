-- Esquema do banco SQLite do Vértice ERP.
-- Usa CREATE TABLE IF NOT EXISTS: rodar de novo NÃO apaga dados existentes.

CREATE TABLE IF NOT EXISTS usuarios (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT    NOT NULL,
    usuario     TEXT    NOT NULL UNIQUE,
    email       TEXT    NOT NULL UNIQUE,
    senha_hash  TEXT    NOT NULL,
    perfil      TEXT    NOT NULL CHECK (perfil IN ('gerente', 'usuario')),
    cargo       TEXT,
    ativo       INTEGER NOT NULL DEFAULT 1,
    sessao_versao INTEGER NOT NULL DEFAULT 0,  -- muda no logout/troca de senha: invalida cookies antigos
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS fornecedores (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    cnpj        TEXT    UNIQUE,            -- CPF ou CNPJ (só dígitos)
    email       TEXT,
    telefone    TEXT,
    endereco    TEXT,
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS clientes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    nome        TEXT    NOT NULL,
    cpf_cnpj    TEXT    UNIQUE,
    email       TEXT,
    telefone    TEXT,
    endereco    TEXT,
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS produtos (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    codigo          TEXT    NOT NULL UNIQUE,
    nome            TEXT    NOT NULL,
    categoria       TEXT    NOT NULL,
    unidade         TEXT    NOT NULL DEFAULT 'un',
    fornecedor_id   INTEGER REFERENCES fornecedores(id) ON DELETE SET NULL,
    preco_custo     REAL    NOT NULL CHECK (preco_custo >= 0),
    preco_venda     REAL    NOT NULL CHECK (preco_venda >= 0),
    quantidade      INTEGER NOT NULL DEFAULT 0 CHECK (quantidade >= 0),
    estoque_minimo  INTEGER NOT NULL DEFAULT 0 CHECK (estoque_minimo >= 0),
    descricao       TEXT    NOT NULL DEFAULT '',
    criado_em       TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    atualizado_em   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_produtos_fornecedor ON produtos(fornecedor_id);

-- Histórico de entradas e saídas. Se o produto for excluído, o histórico dele vai junto.
CREATE TABLE IF NOT EXISTS movimentacoes_estoque (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    produto_id       INTEGER NOT NULL REFERENCES produtos(id) ON DELETE CASCADE,
    tipo             TEXT    NOT NULL CHECK (tipo IN ('entrada', 'saida')),
    quantidade       INTEGER NOT NULL CHECK (quantidade > 0),
    saldo_anterior   INTEGER NOT NULL,
    saldo_posterior  INTEGER NOT NULL,
    motivo           TEXT    NOT NULL DEFAULT '',
    usuario_id       INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    venda_id         INTEGER REFERENCES vendas(id) ON DELETE SET NULL,
    compra_id        INTEGER REFERENCES compras(id) ON DELETE SET NULL,
    criado_em        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_mov_produto ON movimentacoes_estoque(produto_id);
CREATE INDEX IF NOT EXISTS idx_mov_data ON movimentacoes_estoque(criado_em);

CREATE TABLE IF NOT EXISTS vendas (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_id       INTEGER REFERENCES clientes(id) ON DELETE RESTRICT,
    usuario_id       INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    data             TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    total            REAL    NOT NULL DEFAULT 0 CHECK (total >= 0),
    forma_pagamento  TEXT,
    status           TEXT    NOT NULL DEFAULT 'concluida' CHECK (status IN ('concluida', 'cancelada')),
    observacao       TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_vendas_data ON vendas(data);

-- Produto vendido não pode ser excluído (RESTRICT), para não quebrar o histórico de vendas.
CREATE TABLE IF NOT EXISTS itens_venda (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    venda_id        INTEGER NOT NULL REFERENCES vendas(id) ON DELETE CASCADE,
    produto_id      INTEGER NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    quantidade      INTEGER NOT NULL CHECK (quantidade > 0),
    preco_unitario  REAL    NOT NULL CHECK (preco_unitario >= 0),
    subtotal        REAL    NOT NULL CHECK (subtotal >= 0)
);
CREATE INDEX IF NOT EXISTS idx_itens_venda_venda ON itens_venda(venda_id);
CREATE INDEX IF NOT EXISTS idx_itens_venda_produto ON itens_venda(produto_id);

CREATE TABLE IF NOT EXISTS compras (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    fornecedor_id  INTEGER NOT NULL REFERENCES fornecedores(id) ON DELETE RESTRICT,
    usuario_id     INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    data           TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    total          REAL    NOT NULL DEFAULT 0 CHECK (total >= 0),
    status         TEXT    NOT NULL DEFAULT 'recebida' CHECK (status IN ('pendente', 'recebida', 'cancelada')),
    numero_nota    TEXT,
    observacao     TEXT    NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS idx_compras_data ON compras(data);

-- Produto comprado não pode ser excluído (RESTRICT).
CREATE TABLE IF NOT EXISTS itens_compra (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    compra_id       INTEGER NOT NULL REFERENCES compras(id) ON DELETE CASCADE,
    produto_id      INTEGER NOT NULL REFERENCES produtos(id) ON DELETE RESTRICT,
    quantidade      INTEGER NOT NULL CHECK (quantidade > 0),
    custo_unitario  REAL    NOT NULL CHECK (custo_unitario >= 0),
    subtotal        REAL    NOT NULL CHECK (subtotal >= 0)
);
CREATE INDEX IF NOT EXISTS idx_itens_compra_compra ON itens_compra(compra_id);
CREATE INDEX IF NOT EXISTS idx_itens_compra_produto ON itens_compra(produto_id);

CREATE TABLE IF NOT EXISTS lancamentos_financeiros (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo        TEXT    NOT NULL CHECK (tipo IN ('receita', 'despesa')),
    descricao   TEXT    NOT NULL,
    valor       REAL    NOT NULL CHECK (valor > 0),
    categoria   TEXT,
    data        TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    venda_id    INTEGER REFERENCES vendas(id) ON DELETE SET NULL,
    compra_id   INTEGER REFERENCES compras(id) ON DELETE SET NULL,
    usuario_id  INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    criado_em   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);
CREATE INDEX IF NOT EXISTS idx_lanc_data ON lancamentos_financeiros(data);

-- Comprovantes demonstrativos (SEM validade fiscal): no máximo um por venda e um por compra.
CREATE TABLE IF NOT EXISTS documentos_fiscais (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tipo        TEXT    NOT NULL CHECK (tipo IN ('venda', 'compra')),
    venda_id    INTEGER UNIQUE REFERENCES vendas(id) ON DELETE RESTRICT,
    compra_id   INTEGER UNIQUE REFERENCES compras(id) ON DELETE RESTRICT,
    usuario_id  INTEGER REFERENCES usuarios(id) ON DELETE SET NULL,
    emitido_em  TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    CHECK ((tipo = 'venda' AND venda_id IS NOT NULL AND compra_id IS NULL)
        OR (tipo = 'compra' AND compra_id IS NOT NULL AND venda_id IS NULL))
);

-- Configurações básicas (dados da empresa nos comprovantes) e a chave interna das sessões.
CREATE TABLE IF NOT EXISTS configuracoes (
    chave          TEXT PRIMARY KEY,
    valor          TEXT NOT NULL DEFAULT '',
    atualizado_em  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);
