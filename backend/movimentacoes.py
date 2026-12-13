"""Consulta das movimentações de estoque (geradas por vendas, compras e ajustes)."""
from flask import Blueprint, jsonify, request

from .comum import ErroOperacao, get_db, iso, termo_busca
from .db import normalizar_texto

bp = Blueprint("movimentacoes", __name__, url_prefix="/api/movimentacoes")

ORIGENS = {
    "venda": "m.venda_id IS NOT NULL",
    "compra": "m.compra_id IS NOT NULL",
    "ajuste": "m.venda_id IS NULL AND m.compra_id IS NULL",
}


@bp.get("")
def listar():
    tipo = request.args.get("tipo", "").strip()
    origem = request.args.get("origem", "").strip()
    busca = normalizar_texto(termo_busca())
    if tipo and tipo not in ("entrada", "saida"):
        return ErroOperacao("Tipo inválido.").resposta()
    if origem and origem not in ORIGENS:
        return ErroOperacao("Origem inválida.").resposta()

    condicoes, params = [], []
    if tipo:
        condicoes.append("m.tipo = ?")
        params.append(tipo)
    if origem:
        condicoes.append(ORIGENS[origem])
    if busca:
        condicoes.append("(sem_acento(p.nome) LIKE ? OR sem_acento(p.codigo) LIKE ? OR sem_acento(m.motivo) LIKE ?)")
        params += [f"%{busca}%"] * 3
    where = (" WHERE " + " AND ".join(condicoes)) if condicoes else ""

    db = get_db()
    linhas = db.execute(
        f"""SELECT m.id, m.tipo, m.quantidade, m.saldo_anterior, m.saldo_posterior, m.motivo, m.criado_em,
                   m.venda_id, m.compra_id, p.id AS produto_id, p.nome AS produto, p.codigo, p.unidade,
                   COALESCE(u.nome, 'Sistema') AS responsavel
              FROM movimentacoes_estoque m
              JOIN produtos p ON p.id = m.produto_id
              LEFT JOIN usuarios u ON u.id = m.usuario_id
              {where}
             ORDER BY m.criado_em DESC, m.id DESC
             LIMIT 500""",
        params,
    ).fetchall()

    movimentacoes = []
    for l in linhas:
        if l["venda_id"]:
            origem_tipo, origem_desc = "venda", f"Venda #{l['venda_id']}"
        elif l["compra_id"]:
            origem_tipo, origem_desc = "compra", f"Compra #{l['compra_id']}"
        else:
            origem_tipo, origem_desc = "ajuste", l["motivo"] or "Ajuste manual"
        movimentacoes.append({
            "id": l["id"], "tipo": l["tipo"], "quantidade": l["quantidade"],
            "saldoAnterior": l["saldo_anterior"], "saldoPosterior": l["saldo_posterior"],
            "produtoId": l["produto_id"], "produto": l["produto"], "codigo": l["codigo"], "unidade": l["unidade"],
            "origem": origem_tipo, "origemDescricao": origem_desc, "responsavel": l["responsavel"],
            "data": iso(l["criado_em"]),
        })

    r = db.execute(
        """SELECT COALESCE(SUM(CASE WHEN tipo='entrada' THEN quantidade END), 0) AS entradas,
                  COALESCE(SUM(CASE WHEN tipo='saida' THEN quantidade END), 0) AS saidas,
                  COALESCE(SUM(date(criado_em) = date('now','localtime')), 0) AS hoje,
                  COUNT(*) AS total
             FROM movimentacoes_estoque"""
    ).fetchone()
    return jsonify({"movimentacoes": movimentacoes, "resumo": dict(r)})
