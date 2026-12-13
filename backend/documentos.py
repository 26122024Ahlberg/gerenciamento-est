"""Comprovantes de venda e de compra.

DOCUMENTO DEMONSTRATIVO - SEM VALIDADE FISCAL: não há integração com a SEFAZ,
nem chave de acesso, nem autorização. Serve apenas para a apresentação acadêmica.
"""
from flask import Blueprint, current_app, jsonify, request

from .cadastros import formatar_documento
from .comum import ErroOperacao, _dados_json, _id, _usuario_id, agora, get_db, iso
from .db import normalizar_texto
from .vendas import FORMAS_PAGAMENTO

bp = Blueprint("documentos", __name__, url_prefix="/api/documentos")

AVISO = "Documento demonstrativo - sem validade fiscal"


def _so_vendas():
    """Funcionário só vê comprovantes de venda (o gerente vê todos)."""
    from .auth import usuario_atual
    if not current_app.config.get("LOGIN_OBRIGATORIO", True):
        return False
    u = usuario_atual()
    return not u or u["perfil"] != "gerente"


def _emitente():
    """Dados da empresa vindos de Configurações (tabela configuracoes)."""
    from .auth import ler_configuracoes
    cfg = ler_configuracoes()
    return {"nome": cfg["empresa_nome"], "cnpj": cfg["empresa_cnpj"], "telefone": cfg["empresa_telefone"],
            "email": cfg["empresa_email"], "endereco": cfg["empresa_endereco"],
            "observacao": "Simulação acadêmica - sem validade fiscal"}

LISTA_SQL = """
    SELECT d.id, d.tipo, d.venda_id, d.compra_id, d.emitido_em,
           COALESCE(v.total, c.total) AS total, COALESCE(v.data, c.data) AS data_operacao,
           CASE WHEN d.tipo = 'venda' THEN COALESCE(cl.nome, 'Consumidor final') ELSE f.nome END AS parte,
           COALESCE(u.nome, 'Sistema') AS emitido_por
      FROM documentos_fiscais d
      LEFT JOIN vendas v ON v.id = d.venda_id
      LEFT JOIN clientes cl ON cl.id = v.cliente_id
      LEFT JOIN compras c ON c.id = d.compra_id
      LEFT JOIN fornecedores f ON f.id = c.fornecedor_id
      LEFT JOIN usuarios u ON u.id = d.usuario_id
"""


def _resumo(l):
    return {
        "id": l["id"], "numero": f"{l['id']:06d}", "tipo": l["tipo"],
        "operacaoId": l["venda_id"] or l["compra_id"], "parte": l["parte"], "total": l["total"],
        "dataOperacao": iso(l["data_operacao"]), "emitidoEm": iso(l["emitido_em"]), "emitidoPor": l["emitido_por"],
    }


@bp.get("")
def listar():
    tipo = request.args.get("tipo", "").strip()
    if _so_vendas():
        tipo = "venda"
    if tipo and tipo not in ("venda", "compra"):
        return ErroOperacao("Tipo inválido.").resposta()
    busca = normalizar_texto(request.args.get("busca", "").strip())
    sql, params = LISTA_SQL, []
    if tipo:
        sql += " WHERE d.tipo = ?"
        params.append(tipo)
    sql += " ORDER BY d.emitido_em DESC, d.id DESC LIMIT 500"
    docs = [_resumo(l) for l in get_db().execute(sql, params)]
    if busca:
        docs = [d for d in docs if busca in normalizar_texto(f"{d['numero']} {d['operacaoId']} {d['parte']}")]
    return jsonify(docs)


@bp.get("/pendentes")
def pendentes():
    """Vendas e compras que ainda não têm comprovante (para o botão "Gerar comprovante")."""
    db = get_db()
    vendas = [
        {"tipo": "venda", "id": l["id"], "data": iso(l["data"]), "total": l["total"], "parte": l["parte"]}
        for l in db.execute(
            """SELECT v.id, v.data, v.total, COALESCE(c.nome, 'Consumidor final') AS parte
                 FROM vendas v LEFT JOIN clientes c ON c.id = v.cliente_id
                WHERE NOT EXISTS (SELECT 1 FROM documentos_fiscais d WHERE d.venda_id = v.id)
                ORDER BY v.id DESC LIMIT 200""")
    ]
    compras = [
        {"tipo": "compra", "id": l["id"], "data": iso(l["data"]), "total": l["total"], "parte": l["parte"]}
        for l in db.execute(
            """SELECT c.id, c.data, c.total, f.nome AS parte
                 FROM compras c JOIN fornecedores f ON f.id = c.fornecedor_id
                WHERE NOT EXISTS (SELECT 1 FROM documentos_fiscais d WHERE d.compra_id = c.id)
                ORDER BY c.id DESC LIMIT 200""")
    ]
    return jsonify({"vendas": vendas, "compras": [] if _so_vendas() else compras})


@bp.post("")
def gerar():
    """Gera o comprovante de uma venda ou compra. Se já existir, devolve o mesmo (sem duplicar)."""
    dados = _dados_json() or {}
    tipo = str(dados.get("tipo") or "").strip()
    operacao_id = _id(dados.get("operacaoId"))
    if tipo not in ("venda", "compra") or not operacao_id:
        return ErroOperacao("Informe o tipo (venda ou compra) e a operação.").resposta()
    db = get_db()
    tabela, coluna = ("vendas", "venda_id") if tipo == "venda" else ("compras", "compra_id")
    if not db.execute(f"SELECT 1 FROM {tabela} WHERE id = ?", (operacao_id,)).fetchone():
        return ErroOperacao(f"{'Venda' if tipo == 'venda' else 'Compra'} #{operacao_id} não encontrada.", 404).resposta()

    existente = db.execute(f"SELECT id FROM documentos_fiscais WHERE {coluna} = ?", (operacao_id,)).fetchone()
    if existente:
        return jsonify({"ok": True, "novo": False, "documento": {"id": existente["id"]}})
    novo_id = db.execute(
        f"INSERT INTO documentos_fiscais (tipo, {coluna}, usuario_id, emitido_em) VALUES (?, ?, ?, ?)",
        (tipo, operacao_id, _usuario_id(), agora()),
    ).lastrowid
    db.commit()
    return jsonify({"ok": True, "novo": True, "documento": {"id": novo_id}}), 201


@bp.get("/<int:documento_id>")
def obter(documento_id):
    db = get_db()
    l = db.execute(LISTA_SQL + " WHERE d.id = ?", (documento_id,)).fetchone()
    if not l:
        return ErroOperacao("Comprovante não encontrado.", 404).resposta()
    if l["tipo"] == "compra" and _so_vendas():
        return ErroOperacao("Apenas gerentes podem consultar comprovantes de compra.", 403).resposta()
    doc = _resumo(l)
    doc["aviso"] = AVISO
    doc["emitente"] = _emitente()

    if doc["tipo"] == "venda":
        v = db.execute(
            """SELECT v.*, c.nome, c.cpf_cnpj AS documento, c.telefone, c.email, c.endereco, u.nome AS vendedor
                 FROM vendas v LEFT JOIN clientes c ON c.id = v.cliente_id
                 LEFT JOIN usuarios u ON u.id = v.usuario_id WHERE v.id = ?""", (l["venda_id"],)).fetchone()
        doc["titulo"] = "Comprovante de venda"
        doc["parteRotulo"] = "Cliente"
        doc["operacao"] = {
            "id": v["id"], "data": iso(v["data"]), "total": v["total"], "observacao": v["observacao"],
            "pagamento": FORMAS_PAGAMENTO.get(v["forma_pagamento"], v["forma_pagamento"] or "—"),
            "responsavel": v["vendedor"] or "—", "numeroNota": "",
        }
        parte = v
        itens = db.execute(
            """SELECT p.codigo, p.nome, p.unidade, i.quantidade, i.preco_unitario AS unitario, i.subtotal
                 FROM itens_venda i JOIN produtos p ON p.id = i.produto_id WHERE i.venda_id = ? ORDER BY i.id""",
            (v["id"],))
    else:
        c = db.execute(
            """SELECT c.*, f.nome, f.cnpj AS documento, f.telefone, f.email, f.endereco, u.nome AS responsavel
                 FROM compras c JOIN fornecedores f ON f.id = c.fornecedor_id
                 LEFT JOIN usuarios u ON u.id = c.usuario_id WHERE c.id = ?""", (l["compra_id"],)).fetchone()
        doc["titulo"] = "Comprovante de compra"
        doc["parteRotulo"] = "Fornecedor"
        doc["operacao"] = {
            "id": c["id"], "data": iso(c["data"]), "total": c["total"], "observacao": c["observacao"],
            "pagamento": "", "responsavel": c["responsavel"] or "—", "numeroNota": c["numero_nota"] or "",
        }
        parte = c
        itens = db.execute(
            """SELECT p.codigo, p.nome, p.unidade, i.quantidade, i.custo_unitario AS unitario, i.subtotal
                 FROM itens_compra i JOIN produtos p ON p.id = i.produto_id WHERE i.compra_id = ? ORDER BY i.id""",
            (c["id"],))

    doc["parteDados"] = {
        "nome": parte["nome"] or "Consumidor final", "documento": formatar_documento(parte["documento"]),
        "telefone": parte["telefone"] or "", "email": parte["email"] or "", "endereco": parte["endereco"] or "",
    }
    doc["itens"] = [dict(i) for i in itens]
    return jsonify(doc)
