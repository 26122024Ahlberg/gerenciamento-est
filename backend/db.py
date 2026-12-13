"""Conexão com o SQLite, criação das tabelas e dados iniciais."""
import os
import sqlite3
import unicodedata

from flask import current_app, g
from werkzeug.security import generate_password_hash

PASTA = os.path.dirname(os.path.abspath(__file__))
SCHEMA = os.path.join(PASTA, "schema.sql")

# Contas de demonstração (as mesmas do front-end). Senhas guardadas com hash.
USUARIOS_SEED = [
    {"id": 1, "nome": "Ana Ribeiro", "usuario": "admin", "email": "admin@vertice.com",
     "senha": "admin123", "perfil": "gerente", "cargo": "Gerente Administrativa"},
    {"id": 2, "nome": "Carlos Mendes", "usuario": "funcionario", "email": "funcionario@vertice.com",
     "senha": "func123", "perfil": "usuario", "cargo": "Operador de Estoque"},
]

# Cinco produtos fictícios, inseridos só quando a tabela de produtos está vazia.
PRODUTOS_SEED = [
    {"codigo": "PER-001", "nome": "Teclado Mecânico K2", "categoria": "Periféricos", "unidade": "un",
     "fornecedor": "TechParts Ltda", "precoCusto": 189.9, "precoVenda": 329.9, "quantidade": 42,
     "estoqueMinimo": 10, "descricao": "Switch brown, layout ABNT2"},
    {"codigo": "MON-001", "nome": 'Monitor 24" Full HD', "categoria": "Monitores", "unidade": "un",
     "fornecedor": "VisionTech", "precoCusto": 649, "precoVenda": 999, "quantidade": 14,
     "estoqueMinimo": 5, "descricao": "IPS, 75Hz"},
    {"codigo": "ARM-001", "nome": "SSD NVMe 1TB", "categoria": "Armazenamento", "unidade": "un",
     "fornecedor": "DataStore Distribuidora", "precoCusto": 329, "precoVenda": 549, "quantidade": 3,
     "estoqueMinimo": 15, "descricao": "Leitura 3500 MB/s"},
    {"codigo": "CAB-002", "nome": "Cabo HDMI 2m", "categoria": "Cabos e Adaptadores", "unidade": "un",
     "fornecedor": "ConectaBR", "precoCusto": 12.5, "precoVenda": 34.9, "quantidade": 160,
     "estoqueMinimo": 40, "descricao": "HDMI 2.0, 4K"},
    {"codigo": "COM-002", "nome": "Memória RAM 16GB DDR4", "categoria": "Componentes", "unidade": "un",
     "fornecedor": "DataStore Distribuidora", "precoCusto": 189, "precoVenda": 299, "quantidade": 0,
     "estoqueMinimo": 10, "descricao": "3200 MHz"},
]


def normalizar_texto(valor):
    """Minúsculas e sem acentos, para busca e ordenação ("audio" encontra "Áudio")."""
    if valor is None:
        return ""
    texto = unicodedata.normalize("NFD", str(valor).casefold())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def _collation_ptbr(a, b):
    na, nb = normalizar_texto(a), normalizar_texto(b)
    return (na > nb) - (na < nb)


def conectar(caminho):
    conn = sqlite3.connect(caminho)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.create_function("sem_acento", 1, normalizar_texto, deterministic=True)
    conn.create_collation("PTBR", _collation_ptbr)
    return conn


def get_db():
    """Uma conexão por requisição."""
    if "db" not in g:
        g.db = conectar(current_app.config["DATABASE"])
    return g.db


def fechar_db(_erro=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def obter_ou_criar_fornecedor(conn, nome):
    nome = (nome or "").strip()
    if not nome:
        return None
    linha = conn.execute("SELECT id FROM fornecedores WHERE nome = ? COLLATE NOCASE", (nome,)).fetchone()
    if linha:
        return linha["id"]
    return conn.execute("INSERT INTO fornecedores (nome) VALUES (?)", (nome,)).lastrowid


def inserir_produto(conn, p, usuario_id=None):
    """Insere um produto já validado e registra o saldo inicial como entrada."""
    fornecedor_id = obter_ou_criar_fornecedor(conn, p["fornecedor"])
    novo_id = conn.execute(
        """INSERT INTO produtos (codigo, nome, categoria, unidade, fornecedor_id, preco_custo,
                                 preco_venda, quantidade, estoque_minimo, descricao)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (p["codigo"], p["nome"], p["categoria"], p["unidade"], fornecedor_id, p["precoCusto"],
         p["precoVenda"], p["quantidade"], p["estoqueMinimo"], p["descricao"]),
    ).lastrowid
    if p["quantidade"] > 0:
        registrar_movimentacao(conn, novo_id, 0, p["quantidade"], "Saldo inicial", usuario_id)
    return novo_id


def registrar_movimentacao(conn, produto_id, saldo_anterior, saldo_posterior, motivo, usuario_id=None,
                           venda_id=None, compra_id=None, data=None):
    """Grava a diferença de estoque como entrada ou saída (não grava nada se não mudou)."""
    diferenca = saldo_posterior - saldo_anterior
    if diferenca == 0:
        return
    conn.execute(
        """INSERT INTO movimentacoes_estoque
               (produto_id, tipo, quantidade, saldo_anterior, saldo_posterior, motivo, usuario_id,
                venda_id, compra_id, criado_em)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, COALESCE(?, datetime('now', 'localtime')))""",
        (produto_id, "entrada" if diferenca > 0 else "saida", abs(diferenca),
         saldo_anterior, saldo_posterior, motivo, usuario_id, venda_id, compra_id, data),
    )


def migrar(conn):
    """Ajustes em bancos criados por versões anteriores (só acrescenta, nunca apaga)."""
    colunas = {l[1] for l in conn.execute("PRAGMA table_info(fornecedores)")}
    if "endereco" not in colunas:
        conn.execute("ALTER TABLE fornecedores ADD COLUMN endereco TEXT")
    colunas = {l[1] for l in conn.execute("PRAGMA table_info(usuarios)")}
    if "sessao_versao" not in colunas:
        conn.execute("ALTER TABLE usuarios ADD COLUMN sessao_versao INTEGER NOT NULL DEFAULT 0")


def iniciar_banco(caminho):
    """Cria as tabelas que faltam e insere os dados iniciais só se estiverem vazias."""
    pasta = os.path.dirname(caminho)
    if pasta:
        os.makedirs(pasta, exist_ok=True)
    conn = conectar(caminho)
    try:
        with open(SCHEMA, encoding="utf-8") as f:
            conn.executescript(f.read())
        migrar(conn)

        if conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] == 0:
            for u in USUARIOS_SEED:
                conn.execute(
                    """INSERT INTO usuarios (id, nome, usuario, email, senha_hash, perfil, cargo)
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (u["id"], u["nome"], u["usuario"], u["email"],
                     generate_password_hash(u["senha"], method="pbkdf2:sha256"), u["perfil"], u["cargo"]),
                )

        if conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0] == 0:
            for p in PRODUTOS_SEED:
                inserir_produto(conn, p, usuario_id=1)
        conn.commit()
    finally:
        conn.close()
