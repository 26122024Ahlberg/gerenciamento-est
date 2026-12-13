"""Compras: registra a compra, aumenta o estoque, grava a movimentação e a saída no caixa."""
from flask import Blueprint, jsonify

from .comum import (ErroOperacao, _dados_json, _usuario_id, agora, executar_transacao, get_db, iso,
                    id_opcional, ler_itens, obter_ou_criar_fornecedor, obter_produto, termo_busca, texto)
from .db import normalizar_texto, registrar_movimentacao

bp = Blueprint("compras", __name__, url_prefix="/api")


@bp.get("/compras")
def listar():
    db = get_db()
    compras = [dict(l) for l in db.execute(
        """SELECT c.id, c.data, c.total, c.status, c.numero_nota, c.observacao,
                  c.fornecedor_id, f.nome AS fornecedor, COALESCE(u.nome, '') AS responsavel,
                  d.id AS documento_id
             FROM compras c
             JOIN fornecedores f ON f.id = c.fornecedor_id
             LEFT JOIN documentos_fiscais d ON d.compra_id = c.id
             LEFT JOIN usuarios u ON u.id = c.usuario_id
            ORDER BY c.data DESC, c.id DESC
            LIMIT 300"""
    )]
    itens = {}
    if compras:
        marcadores = ",".join("?" * len(compras))
        for l in db.execute(
            f"""SELECT i.compra_id, i.produto_id, i.quantidade, i.custo_unitario, i.subtotal,
                       p.nome AS produto, p.codigo
                  FROM itens_compra i JOIN produtos p ON p.id = i.produto_id
                 WHERE i.compra_id IN ({marcadores}) ORDER BY i.id""",
            [c["id"] for c in compras],
        ):
            itens.setdefault(l["compra_id"], []).append({
                "produtoId": l["produto_id"], "produto": l["produto"], "codigo": l["codigo"],
                "quantidade": l["quantidade"], "custoUnitario": l["custo_unitario"], "subtotal": l["subtotal"],
            })

    busca = normalizar_texto(termo_busca())
    resultado = []
    for c in compras:
        c_itens = itens.get(c["id"], [])
        if busca:
            alvo = " ".join([str(c["id"]), c["fornecedor"], c["numero_nota"] or ""] +
                            [i["produto"] + " " + i["codigo"] for i in c_itens])
            if busca not in normalizar_texto(alvo):
                continue
        resultado.append({
            "id": c["id"], "data": iso(c["data"]), "total": c["total"], "status": c["status"],
            "numeroNota": c["numero_nota"] or "", "observacao": c["observacao"],
            "fornecedor": c["fornecedor"], "fornecedorId": c["fornecedor_id"], "documentoId": c["documento_id"],
            "responsavel": c["responsavel"], "itens": c_itens,
        })

    r = db.execute(
        """SELECT COALESCE(SUM(c.total), 0) AS total, COUNT(*) AS qtd,
                  COALESCE((SELECT SUM(i.quantidade) FROM itens_compra i JOIN compras c2 ON c2.id = i.compra_id
                             WHERE c2.status = 'recebida'
                               AND strftime('%Y-%m', c2.data) = strftime('%Y-%m','now','localtime')), 0) AS unidades
             FROM compras c
            WHERE c.status = 'recebida' AND strftime('%Y-%m', c.data) = strftime('%Y-%m','now','localtime')"""
    ).fetchone()
    resumo = {
        "mesTotal": round(r["total"], 2), "mesQtd": r["qtd"], "mesUnidades": r["unidades"],
        "fornecedores": db.execute("SELECT COUNT(*) FROM fornecedores").fetchone()[0],
    }
    return jsonify({"compras": resultado, "resumo": resumo})


@bp.post("/compras")
def registrar():
    dados = _dados_json()
    if dados is None:
        return ErroOperacao("Envie os dados da compra em JSON.").resposta()
    try:
        itens = ler_itens(dados, com_custo=True)
        fornecedor = texto(dados, "fornecedor", 60)
        fornecedor_escolhido = id_opcional(dados, "fornecedorId", "Fornecedor")
        if not fornecedor and not fornecedor_escolhido:
            raise ErroOperacao("Selecione o fornecedor.", erros={"fornecedorId": "Selecione o fornecedor."})
        numero_nota = texto(dados, "numeroNota", 30)
        observacao = texto(dados, "observacao", 200)
        usuario_id = _usuario_id()

        def operacao(db):
            momento = agora()
            # Fornecedor cadastrado (fornecedorId) ou, por compatibilidade, nome livre.
            nome_fornecedor = fornecedor
            if fornecedor_escolhido:
                linha = db.execute("SELECT id, nome FROM fornecedores WHERE id = ?", (fornecedor_escolhido,)).fetchone()
                if not linha:
                    raise ErroOperacao("Fornecedor não encontrado. Atualize a página e selecione novamente.",
                                       erros={"fornecedorId": "Fornecedor não encontrado."})
                fornecedor_id, nome_fornecedor = linha["id"], linha["nome"]
            else:
                fornecedor_id = obter_ou_criar_fornecedor(db, fornecedor)
            produtos = {i["produtoId"]: obter_produto(db, i["produtoId"]) for i in itens}
            total = round(sum(i["custoUnitario"] * i["quantidade"] for i in itens), 2)
            if total <= 0:
                raise ErroOperacao("O valor total da compra deve ser maior que zero.")

            compra_id = db.execute(
                """INSERT INTO compras (fornecedor_id, usuario_id, data, total, status, numero_nota, observacao)
                   VALUES (?, ?, ?, ?, 'recebida', ?, ?)""",
                (fornecedor_id, usuario_id, momento, total, numero_nota or None, observacao),
            ).lastrowid

            for i in itens:
                pid, qtd = i["produtoId"], i["quantidade"]
                db.execute(
                    """INSERT INTO itens_compra (compra_id, produto_id, quantidade, custo_unitario, subtotal)
                       VALUES (?, ?, ?, ?, ?)""",
                    (compra_id, pid, qtd, i["custoUnitario"], round(i["custoUnitario"] * qtd, 2)),
                )
                saldo = db.execute("SELECT quantidade FROM produtos WHERE id = ?", (pid,)).fetchone()[0]
                db.execute("UPDATE produtos SET quantidade = quantidade + ?, atualizado_em = ? WHERE id = ?",
                           (qtd, momento, pid))
                registrar_movimentacao(db, pid, saldo, saldo + qtd, f"Compra #{compra_id}", usuario_id,
                                       compra_id=compra_id, data=momento)

            db.execute(
                """INSERT INTO lancamentos_financeiros (tipo, descricao, valor, categoria, data, compra_id, usuario_id)
                   VALUES ('despesa', ?, ?, 'Compras', ?, ?, ?)""",
                (f"Compra #{compra_id} — {nome_fornecedor}" + (f" (NF {numero_nota})" if numero_nota else ""),
                 total, momento, compra_id, usuario_id),
            )
            return {"ok": True, "compra": {"id": compra_id, "total": total, "data": iso(momento),
                                           "produtos": len(produtos)}}

        return jsonify(executar_transacao(operacao)), 201
    except ErroOperacao as e:
        return e.resposta()
