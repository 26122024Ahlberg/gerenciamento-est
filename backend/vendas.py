"""Vendas: registra a venda, baixa o estoque, grava a movimentação e a entrada no caixa."""
from flask import Blueprint, jsonify

from .comum import (ErroOperacao, _dados_json, _usuario_id, agora, executar_transacao, get_db, iso,
                    id_opcional, ler_itens, obter_produto, termo_busca, texto)
from .db import normalizar_texto, registrar_movimentacao

bp = Blueprint("vendas", __name__, url_prefix="/api/vendas")

FORMAS_PAGAMENTO = {
    "dinheiro": "Dinheiro", "pix": "Pix", "cartao_debito": "Cartão de débito",
    "cartao_credito": "Cartão de crédito", "boleto": "Boleto",
}


def _cliente_id(db, nome, cliente_id=None):
    """Cliente cadastrado (clienteId) ou, por compatibilidade, nome livre (cria um cadastro simples)."""
    if cliente_id:
        linha = db.execute("SELECT id FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
        if not linha:
            raise ErroOperacao("Cliente não encontrado. Atualize a página e selecione novamente.", 400)
        return linha["id"]
    if not nome:
        return None
    linha = db.execute("SELECT id FROM clientes WHERE nome = ? COLLATE NOCASE", (nome,)).fetchone()
    return linha["id"] if linha else db.execute("INSERT INTO clientes (nome) VALUES (?)", (nome,)).lastrowid


@bp.get("")
def listar():
    db = get_db()
    vendas = [dict(l) for l in db.execute(
        """SELECT v.id, v.data, v.total, v.forma_pagamento, v.status, v.observacao,
                  v.cliente_id, COALESCE(c.nome, '') AS cliente, COALESCE(u.nome, '') AS vendedor,
                  d.id AS documento_id
             FROM vendas v
             LEFT JOIN clientes c ON c.id = v.cliente_id
             LEFT JOIN documentos_fiscais d ON d.venda_id = v.id
             LEFT JOIN usuarios u ON u.id = v.usuario_id
            ORDER BY v.data DESC, v.id DESC
            LIMIT 300"""
    )]
    itens = {}
    if vendas:
        marcadores = ",".join("?" * len(vendas))
        for l in db.execute(
            f"""SELECT i.venda_id, i.produto_id, i.quantidade, i.preco_unitario, i.subtotal,
                       p.nome AS produto, p.codigo
                  FROM itens_venda i JOIN produtos p ON p.id = i.produto_id
                 WHERE i.venda_id IN ({marcadores}) ORDER BY i.id""",
            [v["id"] for v in vendas],
        ):
            itens.setdefault(l["venda_id"], []).append({
                "produtoId": l["produto_id"], "produto": l["produto"], "codigo": l["codigo"],
                "quantidade": l["quantidade"], "precoUnitario": l["preco_unitario"], "subtotal": l["subtotal"],
            })

    busca = normalizar_texto(termo_busca())
    resultado = []
    for v in vendas:
        v_itens = itens.get(v["id"], [])
        item = {
            "id": v["id"], "data": iso(v["data"]), "total": v["total"], "status": v["status"],
            "formaPagamento": v["forma_pagamento"],
            "formaPagamentoRotulo": FORMAS_PAGAMENTO.get(v["forma_pagamento"], v["forma_pagamento"] or "—"),
            "clienteId": v["cliente_id"], "documentoId": v["documento_id"],
            "cliente": v["cliente"], "vendedor": v["vendedor"], "observacao": v["observacao"], "itens": v_itens,
        }
        if busca:
            alvo = " ".join([str(v["id"]), v["cliente"], v["vendedor"]] + [i["produto"] + " " + i["codigo"] for i in v_itens])
            if busca not in normalizar_texto(alvo):
                continue
        resultado.append(item)

    r = db.execute(
        """SELECT COALESCE(SUM(CASE WHEN date(data) = date('now','localtime') THEN total END), 0) AS hoje_total,
                  COALESCE(SUM(date(data) = date('now','localtime')), 0) AS hoje_qtd,
                  COALESCE(SUM(CASE WHEN strftime('%Y-%m', data) = strftime('%Y-%m','now','localtime') THEN total END), 0) AS mes_total,
                  COALESCE(SUM(strftime('%Y-%m', data) = strftime('%Y-%m','now','localtime')), 0) AS mes_qtd
             FROM vendas WHERE status = 'concluida'"""
    ).fetchone()
    resumo = {
        "hojeTotal": round(r["hoje_total"], 2), "hojeQtd": r["hoje_qtd"],
        "mesTotal": round(r["mes_total"], 2), "mesQtd": r["mes_qtd"],
        "ticketMedio": round(r["mes_total"] / r["mes_qtd"], 2) if r["mes_qtd"] else 0,
    }
    return jsonify({"vendas": resultado, "resumo": resumo, "formasPagamento": FORMAS_PAGAMENTO})


@bp.post("")
def registrar():
    dados = _dados_json()
    if dados is None:
        return ErroOperacao("Envie os dados da venda em JSON.").resposta()
    try:
        itens = ler_itens(dados)
        forma = texto(dados, "formaPagamento", 30) or "dinheiro"
        if forma not in FORMAS_PAGAMENTO:
            raise ErroOperacao("Forma de pagamento inválida.")
        cliente = texto(dados, "cliente", 80)
        cliente_escolhido = id_opcional(dados, "clienteId", "Cliente")
        observacao = texto(dados, "observacao", 200)
        usuario_id = _usuario_id()

        # Soma quantidades do mesmo produto adicionado mais de uma vez.
        pedidos = {}
        for i in itens:
            pedidos[i["produtoId"]] = pedidos.get(i["produtoId"], 0) + i["quantidade"]

        def operacao(db):
            momento = agora()
            produtos = {pid: obter_produto(db, pid) for pid in pedidos}

            faltando = [
                {"produtoId": pid, "nome": p["nome"], "disponivel": p["quantidade"], "solicitado": pedidos[pid]}
                for pid, p in produtos.items() if p["quantidade"] < pedidos[pid]
            ]
            if faltando:
                detalhes = "; ".join(f'"{f["nome"]}": disponível {f["disponivel"]}, solicitado {f["solicitado"]}'
                                     for f in faltando)
                raise ErroOperacao(f"Estoque insuficiente — {detalhes}.", 409, estoqueInsuficiente=faltando)

            total = round(sum(produtos[pid]["preco_venda"] * q for pid, q in pedidos.items()), 2)
            cliente_id = _cliente_id(db, cliente, cliente_escolhido)
            nome_cliente = cliente
            if cliente_id:
                nome_cliente = db.execute("SELECT nome FROM clientes WHERE id = ?", (cliente_id,)).fetchone()[0]
            venda_id = db.execute(
                """INSERT INTO vendas (cliente_id, usuario_id, data, total, forma_pagamento, status, observacao)
                   VALUES (?, ?, ?, ?, ?, 'concluida', ?)""",
                (cliente_id, usuario_id, momento, total, forma, observacao),
            ).lastrowid

            for pid, qtd in pedidos.items():
                p = produtos[pid]
                preco = p["preco_venda"]
                db.execute(
                    """INSERT INTO itens_venda (venda_id, produto_id, quantidade, preco_unitario, subtotal)
                       VALUES (?, ?, ?, ?, ?)""",
                    (venda_id, pid, qtd, preco, round(preco * qtd, 2)),
                )
                # Baixa condicional: nunca deixa o estoque negativo.
                cur = db.execute(
                    """UPDATE produtos SET quantidade = quantidade - ?, atualizado_em = ?
                        WHERE id = ? AND quantidade >= ?""",
                    (qtd, momento, pid, qtd),
                )
                if cur.rowcount != 1:
                    raise ErroOperacao(f'Estoque insuficiente para "{p["nome"]}".', 409)
                registrar_movimentacao(db, pid, p["quantidade"], p["quantidade"] - qtd, f"Venda #{venda_id}",
                                       usuario_id, venda_id=venda_id, data=momento)

            db.execute(
                """INSERT INTO lancamentos_financeiros (tipo, descricao, valor, categoria, data, venda_id, usuario_id)
                   VALUES ('receita', ?, ?, 'Vendas', ?, ?, ?)""",
                (f"Venda #{venda_id}" + (f" — {nome_cliente}" if nome_cliente else ""), total, momento, venda_id, usuario_id),
            )
            return {"ok": True, "venda": {"id": venda_id, "total": total, "data": iso(momento)}}

        return jsonify(executar_transacao(operacao)), 201
    except ErroOperacao as e:
        return e.resposta()
