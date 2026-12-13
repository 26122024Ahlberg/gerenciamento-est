"""Fluxo de caixa: entradas (receitas), saídas (despesas), saldo e lançamentos manuais."""
from datetime import datetime

from flask import Blueprint, jsonify, request

from .comum import ErroOperacao, _dados_json, _numero, _usuario_id, agora, get_db, iso, termo_busca, texto
from .db import normalizar_texto

bp = Blueprint("financeiro", __name__, url_prefix="/api/financeiro")


def _resumo(db):
    r = db.execute(
        """SELECT COALESCE(SUM(CASE WHEN tipo='receita' THEN valor END), 0) AS entradas,
                  COALESCE(SUM(CASE WHEN tipo='despesa' THEN valor END), 0) AS saidas,
                  COALESCE(SUM(CASE WHEN tipo='receita' AND strftime('%Y-%m', data) = strftime('%Y-%m','now','localtime')
                                    THEN valor END), 0) AS entradas_mes,
                  COALESCE(SUM(CASE WHEN tipo='despesa' AND strftime('%Y-%m', data) = strftime('%Y-%m','now','localtime')
                                    THEN valor END), 0) AS saidas_mes
             FROM lancamentos_financeiros"""
    ).fetchone()
    return {
        "entradas": round(r["entradas"], 2), "saidas": round(r["saidas"], 2),
        "saldo": round(r["entradas"] - r["saidas"], 2),
        "entradasMes": round(r["entradas_mes"], 2), "saidasMes": round(r["saidas_mes"], 2),
        "saldoMes": round(r["entradas_mes"] - r["saidas_mes"], 2),
    }


@bp.get("")
def listar():
    tipo = request.args.get("tipo", "").strip()
    if tipo and tipo not in ("receita", "despesa"):
        return ErroOperacao("Tipo inválido.").resposta()
    busca = normalizar_texto(termo_busca())

    condicoes, params = [], []
    if tipo:
        condicoes.append("l.tipo = ?")
        params.append(tipo)
    if busca:
        condicoes.append("(sem_acento(l.descricao) LIKE ? OR sem_acento(COALESCE(l.categoria, '')) LIKE ?)")
        params += [f"%{busca}%"] * 2
    where = (" WHERE " + " AND ".join(condicoes)) if condicoes else ""

    db = get_db()
    lancamentos = [
        {
            "id": l["id"], "tipo": l["tipo"], "descricao": l["descricao"], "valor": l["valor"],
            "categoria": l["categoria"] or "", "data": iso(l["data"]),
            "origem": "venda" if l["venda_id"] else "compra" if l["compra_id"] else "manual",
            "vendaId": l["venda_id"], "compraId": l["compra_id"], "responsavel": l["responsavel"] or "Sistema",
        }
        for l in db.execute(
            f"""SELECT l.*, u.nome AS responsavel
                  FROM lancamentos_financeiros l
                  LEFT JOIN usuarios u ON u.id = l.usuario_id
                  {where}
                 ORDER BY l.data DESC, l.id DESC
                 LIMIT 500""",
            params,
        )
    ]
    return jsonify({"lancamentos": lancamentos, "resumo": _resumo(db)})


@bp.post("")
def lancar():
    """Lançamento manual (ex.: aluguel, energia, aporte)."""
    dados = _dados_json()
    if dados is None:
        return ErroOperacao("Envie os dados do lançamento em JSON.").resposta()
    erros = {}
    tipo = str(dados.get("tipo") or "").strip()
    if tipo not in ("receita", "despesa"):
        erros["tipo"] = "Selecione entrada ou saída."
    descricao = str(dados.get("descricao") or "").strip()
    if len(descricao) < 3:
        erros["descricao"] = "Descreva o lançamento (mínimo 3 caracteres)."
    elif len(descricao) > 120:
        erros["descricao"] = "Use no máximo 120 caracteres."
    valor = _numero(dados.get("valor"))
    if valor is None or valor <= 0:
        erros["valor"] = "Informe um valor maior que zero."
    elif valor > 1e9:
        erros["valor"] = "Valor muito alto."
    data_txt = str(dados.get("data") or "").strip()
    momento = agora()
    if data_txt:
        try:
            dia = datetime.strptime(data_txt, "%Y-%m-%d")
            momento = dia.strftime("%Y-%m-%d") + momento[10:]
        except ValueError:
            erros["data"] = "Data inválida."
    try:
        categoria = texto(dados, "categoria", 40)
    except ErroOperacao as e:
        erros["categoria"] = e.mensagem
    if erros:
        return ErroOperacao("Corrija os campos destacados.", erros=erros).resposta()

    db = get_db()
    novo_id = db.execute(
        """INSERT INTO lancamentos_financeiros (tipo, descricao, valor, categoria, data, usuario_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (tipo, descricao, round(valor, 2), categoria or "Outros", momento, _usuario_id()),
    ).lastrowid
    db.commit()
    return jsonify({"ok": True, "lancamento": {"id": novo_id}, "resumo": _resumo(db)}), 201
