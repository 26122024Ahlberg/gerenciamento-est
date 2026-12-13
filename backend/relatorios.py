"""Relatórios com dados reais do SQLite (com filtro de período quando faz sentido)."""
from datetime import datetime

from flask import Blueprint, jsonify, request

from .cadastros import formatar_documento
from .comum import ErroOperacao, get_db, iso
from .produtos import status_de
from .vendas import FORMAS_PAGAMENTO

bp = Blueprint("relatorios", __name__, url_prefix="/api/relatorios")

SITUACAO = {"ok": "Normal", "baixo": "Estoque baixo", "zerado": "Sem estoque"}


def _col(chave, rotulo, formato="texto"):
    return {"chave": chave, "rotulo": rotulo, "formato": formato}


def _periodo(coluna):
    """Lê ?inicio=AAAA-MM-DD&fim=AAAA-MM-DD e devolve (condição SQL, parâmetros, descrição)."""
    inicio = request.args.get("inicio", "").strip()
    fim = request.args.get("fim", "").strip()
    cond, params = [], []
    for valor, op, nome in ((inicio, ">=", "inicial"), (fim, "<=", "final")):
        if not valor:
            continue
        try:
            datetime.strptime(valor, "%Y-%m-%d")
        except ValueError:
            raise ErroOperacao(f"Data {nome} inválida.")
        cond.append(f"date({coluna}) {op} ?")
        params.append(valor)
    if inicio and fim and inicio > fim:
        raise ErroOperacao("A data inicial deve ser anterior à data final.")
    br = lambda d: datetime.strptime(d, "%Y-%m-%d").strftime("%d/%m/%Y")
    if inicio and fim:
        desc = f"{br(inicio)} a {br(fim)}"
    elif inicio:
        desc = f"A partir de {br(inicio)}"
    elif fim:
        desc = f"Até {br(fim)}"
    else:
        desc = "Todo o período"
    return (" AND ".join(cond) or "1=1"), params, desc


def rel_produtos(db):
    linhas = []
    for p in db.execute(
            """SELECT p.*, COALESCE(f.nome, '') AS fornecedor FROM produtos p
               LEFT JOIN fornecedores f ON f.id = p.fornecedor_id ORDER BY p.nome COLLATE PTBR"""):
        linhas.append({
            "codigo": p["codigo"], "nome": p["nome"], "categoria": p["categoria"], "fornecedor": p["fornecedor"],
            "quantidade": p["quantidade"], "minimo": p["estoque_minimo"], "custo": p["preco_custo"],
            "venda": p["preco_venda"], "valorEstoque": round(p["quantidade"] * p["preco_custo"], 2),
            "situacao": SITUACAO[status_de(p["quantidade"], p["estoque_minimo"])],
        })
    return {
        "titulo": "Produtos cadastrados", "periodo": False,
        "colunas": [_col("codigo", "Código"), _col("nome", "Produto"), _col("categoria", "Categoria"),
                    _col("fornecedor", "Fornecedor"), _col("quantidade", "Qtd.", "numero"),
                    _col("minimo", "Mínimo", "numero"), _col("custo", "Custo", "moeda"),
                    _col("venda", "Preço de venda", "moeda"), _col("valorEstoque", "Valor em estoque", "moeda"),
                    _col("situacao", "Situação")],
        "linhas": linhas,
        "resumo": [
            {"rotulo": "Produtos", "valor": len(linhas), "formato": "numero"},
            {"rotulo": "Unidades em estoque", "valor": sum(l["quantidade"] for l in linhas), "formato": "numero"},
            {"rotulo": "Valor em estoque (custo)", "valor": round(sum(l["valorEstoque"] for l in linhas), 2), "formato": "moeda"},
            {"rotulo": "Valor a preço de venda", "valor": round(sum(l["quantidade"] * l["venda"] for l in linhas), 2), "formato": "moeda"},
        ],
    }


def rel_estoque_baixo(db):
    linhas = []
    for p in db.execute(
            """SELECT p.*, COALESCE(f.nome, '') AS fornecedor FROM produtos p
               LEFT JOIN fornecedores f ON f.id = p.fornecedor_id
               WHERE p.quantidade <= 0 OR p.quantidade <= p.estoque_minimo
               ORDER BY CAST(p.quantidade AS REAL) / MAX(p.estoque_minimo, 1), p.nome COLLATE PTBR"""):
        sugestao = max(p["estoque_minimo"] * 2 - p["quantidade"], 1)
        linhas.append({
            "codigo": p["codigo"], "nome": p["nome"], "fornecedor": p["fornecedor"], "quantidade": p["quantidade"],
            "minimo": p["estoque_minimo"], "sugestao": sugestao, "custoReposicao": round(sugestao * p["preco_custo"], 2),
            "situacao": SITUACAO[status_de(p["quantidade"], p["estoque_minimo"])],
        })
    return {
        "titulo": "Estoque baixo", "periodo": False,
        "descricao": "Produtos no estoque mínimo ou abaixo dele. Sugestão de compra = 2 × mínimo − quantidade atual.",
        "colunas": [_col("codigo", "Código"), _col("nome", "Produto"), _col("fornecedor", "Fornecedor"),
                    _col("quantidade", "Qtd. atual", "numero"), _col("minimo", "Mínimo", "numero"),
                    _col("sugestao", "Sugestão de compra", "numero"), _col("custoReposicao", "Custo estimado", "moeda"),
                    _col("situacao", "Situação")],
        "linhas": linhas,
        "resumo": [
            {"rotulo": "Produtos em alerta", "valor": len(linhas), "formato": "numero"},
            {"rotulo": "Sem estoque", "valor": sum(1 for l in linhas if l["quantidade"] <= 0), "formato": "numero"},
            {"rotulo": "Custo estimado de reposição", "valor": round(sum(l["custoReposicao"] for l in linhas), 2), "formato": "moeda"},
        ],
    }


def rel_vendas(db):
    cond, params, desc = _periodo("v.data")
    linhas = [
        {"numero": l["id"], "data": iso(l["data"]), "cliente": l["cliente"] or "Consumidor final",
         "documento": formatar_documento(l["doc"]), "itens": l["itens"],
         "pagamento": FORMAS_PAGAMENTO.get(l["forma_pagamento"], l["forma_pagamento"] or ""),
         "vendedor": l["vendedor"] or "", "total": l["total"]}
        for l in db.execute(
            f"""SELECT v.id, v.data, v.total, v.forma_pagamento, c.nome AS cliente, c.cpf_cnpj AS doc,
                       u.nome AS vendedor,
                       (SELECT COALESCE(SUM(quantidade), 0) FROM itens_venda WHERE venda_id = v.id) AS itens
                  FROM vendas v LEFT JOIN clientes c ON c.id = v.cliente_id
                  LEFT JOIN usuarios u ON u.id = v.usuario_id
                 WHERE v.status = 'concluida' AND {cond} ORDER BY v.data, v.id""", params)
    ]
    total = round(sum(l["total"] for l in linhas), 2)
    return {
        "titulo": "Vendas", "periodo": True, "periodoDescricao": desc,
        "colunas": [_col("numero", "Nº"), _col("data", "Data", "data"), _col("cliente", "Cliente"),
                    _col("documento", "CPF/CNPJ"), _col("itens", "Unidades", "numero"), _col("pagamento", "Pagamento"),
                    _col("vendedor", "Vendedor"), _col("total", "Total", "moeda")],
        "linhas": linhas,
        "resumo": [
            {"rotulo": "Vendas", "valor": len(linhas), "formato": "numero"},
            {"rotulo": "Unidades vendidas", "valor": sum(l["itens"] for l in linhas), "formato": "numero"},
            {"rotulo": "Faturamento", "valor": total, "formato": "moeda"},
            {"rotulo": "Ticket médio", "valor": round(total / len(linhas), 2) if linhas else 0, "formato": "moeda"},
        ],
    }


def rel_compras(db):
    cond, params, desc = _periodo("c.data")
    linhas = [
        {"numero": l["id"], "data": iso(l["data"]), "fornecedor": l["fornecedor"],
         "documento": formatar_documento(l["doc"]), "nota": l["numero_nota"] or "", "itens": l["itens"],
         "responsavel": l["responsavel"] or "", "total": l["total"]}
        for l in db.execute(
            f"""SELECT c.id, c.data, c.total, c.numero_nota, f.nome AS fornecedor, f.cnpj AS doc, u.nome AS responsavel,
                       (SELECT COALESCE(SUM(quantidade), 0) FROM itens_compra WHERE compra_id = c.id) AS itens
                  FROM compras c JOIN fornecedores f ON f.id = c.fornecedor_id
                  LEFT JOIN usuarios u ON u.id = c.usuario_id
                 WHERE c.status = 'recebida' AND {cond} ORDER BY c.data, c.id""", params)
    ]
    return {
        "titulo": "Compras", "periodo": True, "periodoDescricao": desc,
        "colunas": [_col("numero", "Nº"), _col("data", "Data", "data"), _col("fornecedor", "Fornecedor"),
                    _col("documento", "CPF/CNPJ"), _col("nota", "Nota fiscal"), _col("itens", "Unidades", "numero"),
                    _col("responsavel", "Responsável"), _col("total", "Total", "moeda")],
        "linhas": linhas,
        "resumo": [
            {"rotulo": "Compras", "valor": len(linhas), "formato": "numero"},
            {"rotulo": "Unidades compradas", "valor": sum(l["itens"] for l in linhas), "formato": "numero"},
            {"rotulo": "Total comprado", "valor": round(sum(l["total"] for l in linhas), 2), "formato": "moeda"},
        ],
    }


def rel_movimentacoes(db):
    cond, params, desc = _periodo("m.criado_em")
    linhas = []
    for l in db.execute(
            f"""SELECT m.*, p.nome AS produto, p.codigo, COALESCE(u.nome, 'Sistema') AS responsavel
                  FROM movimentacoes_estoque m JOIN produtos p ON p.id = m.produto_id
                  LEFT JOIN usuarios u ON u.id = m.usuario_id
                 WHERE {cond} ORDER BY m.criado_em, m.id""", params):
        origem = (f"Venda #{l['venda_id']}" if l["venda_id"] else
                  f"Compra #{l['compra_id']}" if l["compra_id"] else (l["motivo"] or "Ajuste manual"))
        linhas.append({
            "data": iso(l["criado_em"]), "tipo": "Entrada" if l["tipo"] == "entrada" else "Saída",
            "codigo": l["codigo"], "produto": l["produto"], "quantidade": l["quantidade"],
            "saldoAnterior": l["saldo_anterior"], "saldoPosterior": l["saldo_posterior"],
            "origem": origem, "responsavel": l["responsavel"],
        })
    return {
        "titulo": "Movimentações de estoque", "periodo": True, "periodoDescricao": desc,
        "colunas": [_col("data", "Data", "data"), _col("tipo", "Tipo"), _col("codigo", "Código"),
                    _col("produto", "Produto"), _col("quantidade", "Qtd.", "numero"),
                    _col("saldoAnterior", "Saldo anterior", "numero"), _col("saldoPosterior", "Saldo posterior", "numero"),
                    _col("origem", "Origem"), _col("responsavel", "Responsável")],
        "linhas": linhas,
        "resumo": [
            {"rotulo": "Registros", "valor": len(linhas), "formato": "numero"},
            {"rotulo": "Unidades que entraram", "valor": sum(l["quantidade"] for l in linhas if l["tipo"] == "Entrada"), "formato": "numero"},
            {"rotulo": "Unidades que saíram", "valor": sum(l["quantidade"] for l in linhas if l["tipo"] == "Saída"), "formato": "numero"},
        ],
    }


def rel_financeiro(db):
    cond, params, desc = _periodo("l.data")
    linhas = []
    for l in db.execute(
            f"""SELECT l.*, COALESCE(u.nome, 'Sistema') AS responsavel FROM lancamentos_financeiros l
                  LEFT JOIN usuarios u ON u.id = l.usuario_id WHERE {cond} ORDER BY l.data, l.id""", params):
        entrada = l["tipo"] == "receita"
        linhas.append({
            "data": iso(l["data"]), "descricao": l["descricao"], "categoria": l["categoria"] or "",
            "origem": "Venda" if l["venda_id"] else "Compra" if l["compra_id"] else "Manual",
            "entrada": l["valor"] if entrada else None, "saida": None if entrada else l["valor"],
            "responsavel": l["responsavel"],
        })
    entradas = round(sum(l["entrada"] or 0 for l in linhas), 2)
    saidas = round(sum(l["saida"] or 0 for l in linhas), 2)
    return {
        "titulo": "Financeiro (fluxo de caixa)", "periodo": True, "periodoDescricao": desc,
        "colunas": [_col("data", "Data", "data"), _col("descricao", "Descrição"), _col("categoria", "Categoria"),
                    _col("origem", "Origem"), _col("responsavel", "Responsável"),
                    _col("entrada", "Entrada", "moeda"), _col("saida", "Saída", "moeda")],
        "linhas": linhas,
        "resumo": [
            {"rotulo": "Entradas", "valor": entradas, "formato": "moeda"},
            {"rotulo": "Saídas", "valor": saidas, "formato": "moeda"},
            {"rotulo": "Saldo do período", "valor": round(entradas - saidas, 2), "formato": "moeda"},
        ],
    }


RELATORIOS = {
    "produtos": rel_produtos, "estoque-baixo": rel_estoque_baixo, "vendas": rel_vendas,
    "compras": rel_compras, "movimentacoes": rel_movimentacoes, "financeiro": rel_financeiro,
}


@bp.get("/<tipo>")
def gerar(tipo):
    funcao = RELATORIOS.get(tipo)
    if not funcao:
        return ErroOperacao("Relatório não encontrado.", 404).resposta()
    try:
        r = funcao(get_db())
    except ErroOperacao as e:
        return e.resposta()
    r["tipo"] = tipo
    r["geradoEm"] = iso(datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    return jsonify(r)
