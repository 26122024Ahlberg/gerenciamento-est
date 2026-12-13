"""Cadastro de clientes e fornecedores (mesmas regras para os dois)."""
import re
import sqlite3

from flask import Blueprint, jsonify, request

from .comum import ErroOperacao, _dados_json, get_db, iso
from .db import normalizar_texto

bp = Blueprint("cadastros", __name__, url_prefix="/api")

# Configuração de cada cadastro: tabela, coluna do CPF/CNPJ e vínculos que impedem a exclusão.
ENTIDADES = {
    "clientes": {
        "tabela": "clientes", "doc": "cpf_cnpj", "singular": "cliente",
        "vinculos": [("vendas", "cliente_id", "venda(s)")],
    },
    "fornecedores": {
        "tabela": "fornecedores", "doc": "cnpj", "singular": "fornecedor",
        "vinculos": [("compras", "fornecedor_id", "compra(s)"), ("produtos", "fornecedor_id", "produto(s)")],
    },
}
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def so_digitos(valor):
    return re.sub(r"\D", "", str(valor or ""))


def formatar_documento(doc):
    if not doc:
        return ""
    if len(doc) == 11:
        return f"{doc[:3]}.{doc[3:6]}.{doc[6:9]}-{doc[9:]}"
    if len(doc) == 14:
        return f"{doc[:2]}.{doc[2:5]}.{doc[5:8]}/{doc[8:12]}-{doc[12:]}"
    return doc


def formatar_telefone(tel):
    d = so_digitos(tel)
    if len(d) == 11:
        return f"({d[:2]}) {d[2:7]}-{d[7:]}"
    if len(d) == 10:
        return f"({d[:2]}) {d[2:6]}-{d[6:]}"
    return tel or ""


def _cfg(entidade):
    cfg = ENTIDADES.get(entidade)
    if not cfg:
        raise ErroOperacao("Cadastro não encontrado.", 404)
    return cfg


def _contagens(db, cfg, registro_id):
    return {
        rotulo: db.execute(f"SELECT COUNT(*) FROM {tabela} WHERE {coluna} = ?", (registro_id,)).fetchone()[0]
        for tabela, coluna, rotulo in cfg["vinculos"]
    }


def _para_json(db, cfg, l):
    vinculos = _contagens(db, cfg, l["id"])
    return {
        "id": l["id"], "nome": l["nome"],
        "documento": l[cfg["doc"]] or "", "documentoFormatado": formatar_documento(l[cfg["doc"]]),
        "telefone": l["telefone"] or "", "email": l["email"] or "", "endereco": l["endereco"] or "",
        "criadoEm": iso(l["criado_em"]),
        "vinculos": vinculos, "podeExcluir": not any(vinculos.values()),
    }


def _buscar(db, cfg, registro_id):
    l = db.execute(f"SELECT * FROM {cfg['tabela']} WHERE id = ?", (registro_id,)).fetchone()
    return _para_json(db, cfg, l) if l else None


def _validar(db, cfg, dados, id_atual=None):
    def txt(campo):
        v = dados.get(campo)
        return "" if v is None else str(v).strip()

    p = {
        "nome": txt("nome"), "documento": so_digitos(dados.get("documento")),
        "telefone": formatar_telefone(txt("telefone")), "email": txt("email").lower(), "endereco": txt("endereco"),
    }
    erros = {}
    rotulo_nome = "a razão social / nome" if cfg["tabela"] == "fornecedores" else "o nome"
    if len(p["nome"]) < 2:
        erros["nome"] = f"Informe {rotulo_nome} (mínimo 2 caracteres)."
    elif len(p["nome"]) > 80:
        erros["nome"] = "Use no máximo 80 caracteres."
    elif cfg["tabela"] == "fornecedores" and db.execute(
            "SELECT 1 FROM fornecedores WHERE nome = ? COLLATE NOCASE AND id IS NOT ?", (p["nome"], id_atual)).fetchone():
        erros["nome"] = "Já existe um fornecedor com este nome."

    if not p["documento"]:
        erros["documento"] = "Informe o CPF ou CNPJ."
    elif len(p["documento"]) not in (11, 14) or len(set(p["documento"])) == 1:
        erros["documento"] = "CPF deve ter 11 dígitos e CNPJ 14 dígitos."
    elif db.execute(f"SELECT 1 FROM {cfg['tabela']} WHERE {cfg['doc']} = ? AND id IS NOT ?",
                    (p["documento"], id_atual)).fetchone():
        erros["documento"] = f"Já existe um {cfg['singular']} com este CPF/CNPJ."

    if not so_digitos(p["telefone"]):
        erros["telefone"] = "Informe o telefone."
    elif len(so_digitos(p["telefone"])) not in (10, 11):
        erros["telefone"] = "Telefone com DDD: 10 ou 11 dígitos."

    if p["email"] and (len(p["email"]) > 120 or not EMAIL_RE.match(p["email"])):
        erros["email"] = "E-mail inválido."
    if len(p["endereco"]) > 200:
        erros["endereco"] = "Use no máximo 200 caracteres."
    return p, erros


# ---------- Rotas (/api/clientes e /api/fornecedores) ----------
@bp.get("/<any(clientes, fornecedores):entidade>")
def listar(entidade):
    cfg = _cfg(entidade)
    db = get_db()
    busca = normalizar_texto(request.args.get("busca", "").strip())
    sql = f"SELECT * FROM {cfg['tabela']}"
    params = []
    if busca:
        digitos = so_digitos(busca)
        sql += (" WHERE sem_acento(nome) LIKE ? OR sem_acento(COALESCE(email, '')) LIKE ?"
                " OR sem_acento(COALESCE(endereco, '')) LIKE ?")
        params = [f"%{busca}%"] * 3
        if digitos:
            sql += f" OR COALESCE({cfg['doc']}, '') LIKE ? OR COALESCE(telefone, '') LIKE ?"
            params += [f"%{digitos}%", f"%{busca}%"]
    sql += " ORDER BY nome COLLATE PTBR"
    return jsonify([_para_json(db, cfg, l) for l in db.execute(sql, params)])


@bp.get("/<any(clientes, fornecedores):entidade>/<int:registro_id>")
def obter(entidade, registro_id):
    cfg = _cfg(entidade)
    r = _buscar(get_db(), cfg, registro_id)
    return jsonify(r) if r else ErroOperacao(f"{cfg['singular'].capitalize()} não encontrado.", 404).resposta()


def _gravar(entidade, registro_id=None):
    cfg = _cfg(entidade)
    db = get_db()
    if registro_id is not None and not _buscar(db, cfg, registro_id):
        return ErroOperacao(f"{cfg['singular'].capitalize()} não encontrado.", 404).resposta()
    dados = _dados_json()
    if dados is None:
        return ErroOperacao("Envie os dados em JSON.").resposta()
    p, erros = _validar(db, cfg, dados, registro_id)
    if erros:
        return ErroOperacao("Corrija os campos destacados.", erros=erros).resposta()

    valores = (p["nome"], p["documento"], p["telefone"], p["email"] or None, p["endereco"] or None)
    try:
        if registro_id is None:
            registro_id = db.execute(
                f"INSERT INTO {cfg['tabela']} (nome, {cfg['doc']}, telefone, email, endereco) VALUES (?, ?, ?, ?, ?)",
                valores).lastrowid
            http = 201
        else:
            db.execute(
                f"UPDATE {cfg['tabela']} SET nome = ?, {cfg['doc']} = ?, telefone = ?, email = ?, endereco = ? WHERE id = ?",
                valores + (registro_id,))
            http = 200
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return ErroOperacao("Já existe um cadastro com este nome ou CPF/CNPJ.", 409).resposta()
    return jsonify({"ok": True, "registro": _buscar(db, cfg, registro_id)}), http


@bp.post("/<any(clientes, fornecedores):entidade>")
def criar(entidade):
    return _gravar(entidade)


@bp.put("/<any(clientes, fornecedores):entidade>/<int:registro_id>")
def atualizar(entidade, registro_id):
    return _gravar(entidade, registro_id)


@bp.delete("/<any(clientes, fornecedores):entidade>/<int:registro_id>")
def excluir(entidade, registro_id):
    cfg = _cfg(entidade)
    db = get_db()
    r = _buscar(db, cfg, registro_id)
    if not r:
        return ErroOperacao(f"{cfg['singular'].capitalize()} não encontrado.", 404).resposta()
    usados = [f"{n} {rotulo}" for rotulo, n in r["vinculos"].items() if n]
    if usados:
        return ErroOperacao(f'"{r["nome"]}" não pode ser excluído porque está vinculado a {" e ".join(usados)}.',
                            409).resposta()
    try:
        db.execute(f"DELETE FROM {cfg['tabela']} WHERE id = ?", (registro_id,))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return ErroOperacao(f'"{r["nome"]}" está vinculado a outros registros e não pode ser excluído.', 409).resposta()
    return jsonify({"ok": True, "registro": r})
