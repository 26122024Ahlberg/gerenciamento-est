"""API REST de produtos: listar, pesquisar, cadastrar, editar, excluir e alertas de estoque."""
import math
import re
import sqlite3

from flask import Blueprint, current_app, jsonify, request

from .db import (PRODUTOS_SEED, get_db, inserir_produto, normalizar_texto,
                 obter_ou_criar_fornecedor, registrar_movimentacao)

bp = Blueprint("produtos", __name__, url_prefix="/api/produtos")

CATEGORIAS = ["Periféricos", "Monitores", "Armazenamento", "Cabos e Adaptadores", "Áudio", "Componentes", "Outros"]
UNIDADES = ["un", "cx", "pct", "kg", "m"]
CODIGO_RE = re.compile(r"^[A-Z0-9-]{2,20}$")

# Limites aceitos pela API: valores fora deles viram erro de validação (400), nunca erro 500.
QTD_ESTOQUE_MAX = 1_000_000_000   # quantidade e estoque mínimo de um produto
QTD_ITEM_MAX = 1_000_000          # quantidade de um item numa venda ou compra
VALOR_MAX = 1_000_000_000         # preços e custos (R$)
ID_MAX = 2 ** 63 - 1              # maior inteiro que o SQLite guarda

SELECT_PRODUTO = """
    SELECT p.*, COALESCE(f.nome, '') AS fornecedor_nome
      FROM produtos p
      LEFT JOIN fornecedores f ON f.id = p.fornecedor_id
"""

# Mesma regra do front-end: zerado (<= 0), baixo (<= mínimo), ok.
FILTROS_STATUS = {
    "ok": "p.quantidade > p.estoque_minimo AND p.quantidade > 0",
    "baixo": "p.quantidade > 0 AND p.quantidade <= p.estoque_minimo",
    "zerado": "p.quantidade <= 0",
    "alerta": "(p.quantidade <= 0 OR p.quantidade <= p.estoque_minimo)",
}


# ---------- Conversões ----------
def _iso(data):
    return data.replace(" ", "T") if data else None


def status_de(quantidade, minimo):
    if quantidade <= 0:
        return "zerado"
    if quantidade <= minimo:
        return "baixo"
    return "ok"


def para_json(linha):
    return {
        "id": linha["id"],
        "codigo": linha["codigo"],
        "nome": linha["nome"],
        "categoria": linha["categoria"],
        "unidade": linha["unidade"],
        "fornecedor": linha["fornecedor_nome"],
        "fornecedorId": linha["fornecedor_id"],
        "precoCusto": linha["preco_custo"],
        "precoVenda": linha["preco_venda"],
        "quantidade": linha["quantidade"],
        "estoqueMinimo": linha["estoque_minimo"],
        "descricao": linha["descricao"],
        "status": status_de(linha["quantidade"], linha["estoque_minimo"]),
        "criadoEm": _iso(linha["criado_em"]),
        "atualizadoEm": _iso(linha["atualizado_em"]),
    }


def alerta_de(p):
    s = p["status"]
    if s == "zerado":
        return {"nivel": "zerado", "mensagem": f'"{p["nome"]}" está sem estoque.'}
    if s == "baixo":
        return {"nivel": "baixo",
                "mensagem": f'Estoque baixo: "{p["nome"]}" ({p["quantidade"]}/{p["estoqueMinimo"]} {p["unidade"]}).'}
    return None


def _numero(valor):
    if valor is None or isinstance(valor, bool):
        return None
    try:
        n = float(str(valor).strip().replace(",", "."))
    except ValueError:
        return None
    return n if math.isfinite(n) else None


def _inteiro(valor):
    n = _numero(valor)
    return int(n) if n is not None and n.is_integer() else None


def _id(valor):
    """Identificador válido (inteiro de 1 até o limite do SQLite) ou None."""
    n = _inteiro(valor)
    return n if n is not None and 1 <= n <= ID_MAX else None


def _texto(dados, campo, padrao=""):
    v = dados.get(campo)
    return padrao if v is None else str(v).strip()


# ---------- Validação ----------
def validar(dados, id_atual=None):
    """Retorna (produto_normalizado, erros). Erros usam os nomes de campo do front-end."""
    p = {
        "codigo": _texto(dados, "codigo").upper(),
        "nome": _texto(dados, "nome"),
        "categoria": _texto(dados, "categoria"),
        "unidade": _texto(dados, "unidade", "un") or "un",
        "fornecedor": _texto(dados, "fornecedor"),
        "descricao": _texto(dados, "descricao"),
        "precoCusto": _numero(dados.get("precoCusto")),
        "precoVenda": _numero(dados.get("precoVenda")),
        "quantidade": _inteiro(dados.get("quantidade")),
        "estoqueMinimo": _inteiro(dados.get("estoqueMinimo")),
    }
    erros = {}

    if not p["codigo"]:
        erros["codigo"] = "Informe o código."
    elif not CODIGO_RE.match(p["codigo"]):
        erros["codigo"] = "Use de 2 a 20 letras, números ou hífen."
    else:
        repetido = get_db().execute(
            "SELECT id FROM produtos WHERE codigo = ? AND id IS NOT ?", (p["codigo"], id_atual)
        ).fetchone()
        if repetido:
            erros["codigo"] = "Já existe um produto com este código."

    if not p["nome"]:
        erros["nome"] = "Informe o nome do produto."
    elif len(p["nome"]) < 2:
        erros["nome"] = "Nome muito curto."
    elif len(p["nome"]) > 80:
        erros["nome"] = "Use no máximo 80 caracteres."

    if p["categoria"] not in CATEGORIAS:
        erros["categoria"] = "Selecione uma categoria."
    if p["unidade"] not in UNIDADES:
        erros["unidade"] = "Unidade inválida."
    if len(p["fornecedor"]) > 60:
        erros["fornecedor"] = "Use no máximo 60 caracteres."
    if len(p["descricao"]) > 200:
        erros["descricao"] = "Use no máximo 200 caracteres."

    for campo in ("precoCusto", "precoVenda"):
        if p[campo] is None or p[campo] < 0:
            erros[campo] = "Informe um valor válido."
        elif p[campo] > VALOR_MAX:
            erros[campo] = "Valor muito alto (máximo R$ 1.000.000.000,00)."
    if "precoCusto" not in erros and "precoVenda" not in erros and p["precoVenda"] < p["precoCusto"]:
        erros["precoVenda"] = "O preço de venda está abaixo do custo."

    for campo in ("quantidade", "estoqueMinimo"):
        if p[campo] is None or p[campo] < 0:
            erros[campo] = "Informe um número inteiro ≥ 0."
        elif p[campo] > QTD_ESTOQUE_MAX:
            erros[campo] = "Quantidade muito alta (máximo 1.000.000.000)."

    if not erros:
        p["precoCusto"] = round(p["precoCusto"], 2)
        p["precoVenda"] = round(p["precoVenda"], 2)
    return p, erros


def _erro(mensagem, http, **extra):
    return jsonify({"ok": False, "mensagem": mensagem, **extra}), http


def _dados_json():
    dados = request.get_json(silent=True)
    return dados if isinstance(dados, dict) else None


def _usuario_id():
    """Usuário logado (sessão no servidor), registrado como responsável pela operação."""
    from .auth import id_usuario_atual
    if current_app.config.get("LOGIN_OBRIGATORIO", True):
        return id_usuario_atual()
    uid = request.headers.get("X-Usuario-Id", type=int)  # só com login desativado (testes antigos)
    if uid and get_db().execute("SELECT 1 FROM usuarios WHERE id = ?", (uid,)).fetchone():
        return uid
    return None


def ocultar_custo(produtos):
    """Preço de custo é informação do gerente: removido das respostas enviadas ao funcionário."""
    from .auth import eh_gerente
    if not eh_gerente():
        for p in produtos:
            p.pop("precoCusto", None)
    return produtos


def resumo_visivel():
    r = resumo_estoque()
    from .auth import eh_gerente
    if not eh_gerente():
        r.pop("valorCusto", None)
    return r


def buscar_por_id(produto_id):
    linha = get_db().execute(SELECT_PRODUTO + " WHERE p.id = ?", (produto_id,)).fetchone()
    return para_json(linha) if linha else None


# ---------- Consultas compartilhadas com o dashboard ----------
def resumo_estoque():
    r = get_db().execute(
        """SELECT COUNT(*) AS skus,
                  COALESCE(SUM(quantidade), 0) AS unidades,
                  COALESCE(SUM(quantidade * preco_custo), 0) AS valor_custo,
                  COALESCE(SUM(quantidade * preco_venda), 0) AS valor_venda,
                  COALESCE(SUM(quantidade > 0 AND quantidade <= estoque_minimo), 0) AS baixo,
                  COALESCE(SUM(quantidade <= 0), 0) AS zerado,
                  COUNT(DISTINCT categoria) AS categorias
             FROM produtos"""
    ).fetchone()
    return {
        "skus": r["skus"], "unidades": r["unidades"],
        "valorCusto": round(r["valor_custo"], 2), "valorVenda": round(r["valor_venda"], 2),
        "baixo": r["baixo"], "zerado": r["zerado"], "categorias": r["categorias"],
    }


def produtos_em_alerta(limite=None):
    sql = (SELECT_PRODUTO + " WHERE " + FILTROS_STATUS["alerta"] +
           " ORDER BY CAST(p.quantidade AS REAL) / MAX(p.estoque_minimo, 1), p.nome COLLATE PTBR")
    params = ()
    if limite:
        sql += " LIMIT ?"
        params = (limite,)
    return [para_json(l) for l in get_db().execute(sql, params)]


# ---------- Rotas ----------
@bp.get("")
def listar():
    """Lista e pesquisa. Filtros: ?busca=texto&categoria=X&status=ok|baixo|zerado|alerta"""
    busca = normalizar_texto(request.args.get("busca", "").strip())
    categoria = request.args.get("categoria", "").strip()
    status = request.args.get("status", "todos").strip()

    if status not in FILTROS_STATUS and status not in ("", "todos"):
        return _erro("Filtro de situação inválido.", 400)

    condicoes, params = [], []
    if busca:
        condicoes.append(
            "(sem_acento(p.codigo) LIKE ? OR sem_acento(p.nome) LIKE ? OR "
            "sem_acento(p.categoria) LIKE ? OR sem_acento(COALESCE(f.nome, '')) LIKE ?)"
        )
        termo = f"%{busca}%"
        params += [termo] * 4
    if categoria:
        condicoes.append("p.categoria = ?")
        params.append(categoria)
    if status in FILTROS_STATUS:
        condicoes.append(FILTROS_STATUS[status])

    sql = SELECT_PRODUTO
    if condicoes:
        sql += " WHERE " + " AND ".join(condicoes)
    sql += " ORDER BY p.nome COLLATE PTBR"
    return jsonify(ocultar_custo([para_json(l) for l in get_db().execute(sql, params)]))


@bp.get("/estoque-baixo")
def estoque_baixo():
    return jsonify(ocultar_custo(produtos_em_alerta()))


@bp.get("/resumo")
def resumo():
    return jsonify(resumo_visivel())


@bp.get("/opcoes")
def opcoes():
    return jsonify({"categorias": CATEGORIAS, "unidades": UNIDADES})


@bp.get("/<int:produto_id>")
def obter(produto_id):
    p = buscar_por_id(produto_id)
    return jsonify(ocultar_custo([p])[0]) if p else _erro("Produto não encontrado.", 404)


@bp.post("")
def criar():
    dados = _dados_json()
    if dados is None:
        return _erro("Envie os dados do produto em JSON.", 400)
    p, erros = validar(dados)
    if erros:
        return _erro("Corrija os campos destacados.", 400, erros=erros)

    db = get_db()
    try:
        novo_id = inserir_produto(db, p, _usuario_id())
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return _erro("Já existe um produto com este código.", 409, erros={"codigo": "Já existe um produto com este código."})

    produto = buscar_por_id(novo_id)
    return jsonify({"ok": True, "produto": produto, "alerta": alerta_de(produto)}), 201


@bp.put("/<int:produto_id>")
def atualizar(produto_id):
    atual = buscar_por_id(produto_id)
    if not atual:
        return _erro("Produto não encontrado.", 404)
    dados = _dados_json()
    if dados is None:
        return _erro("Envie os dados do produto em JSON.", 400)
    p, erros = validar(dados, id_atual=produto_id)
    if erros:
        return _erro("Corrija os campos destacados.", 400, erros=erros)

    db = get_db()
    try:
        fornecedor_id = obter_ou_criar_fornecedor(db, p["fornecedor"])
        db.execute(
            """UPDATE produtos
                  SET codigo = ?, nome = ?, categoria = ?, unidade = ?, fornecedor_id = ?,
                      preco_custo = ?, preco_venda = ?, quantidade = ?, estoque_minimo = ?,
                      descricao = ?, atualizado_em = datetime('now', 'localtime')
                WHERE id = ?""",
            (p["codigo"], p["nome"], p["categoria"], p["unidade"], fornecedor_id, p["precoCusto"],
             p["precoVenda"], p["quantidade"], p["estoqueMinimo"], p["descricao"], produto_id),
        )
        registrar_movimentacao(db, produto_id, atual["quantidade"], p["quantidade"],
                               "Ajuste manual (edição do produto)", _usuario_id())
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return _erro("Já existe um produto com este código.", 409, erros={"codigo": "Já existe um produto com este código."})

    produto = buscar_por_id(produto_id)
    return jsonify({"ok": True, "produto": produto, "alerta": alerta_de(produto)})


@bp.delete("/<int:produto_id>")
def excluir(produto_id):
    produto = buscar_por_id(produto_id)
    if not produto:
        return _erro("Produto não encontrado.", 404)

    db = get_db()
    usos = db.execute(
        """SELECT (SELECT COUNT(*) FROM itens_venda WHERE produto_id = ?) AS vendas,
                  (SELECT COUNT(*) FROM itens_compra WHERE produto_id = ?) AS compras""",
        (produto_id, produto_id),
    ).fetchone()
    if usos["vendas"] or usos["compras"]:
        return _erro(
            f'"{produto["nome"]}" não pode ser excluído porque aparece em '
            f'{usos["vendas"]} venda(s) e {usos["compras"]} compra(s).',
            409,
        )
    try:
        # As movimentações de estoque do produto são removidas junto (ON DELETE CASCADE).
        db.execute("DELETE FROM produtos WHERE id = ?", (produto_id,))
        db.commit()
    except sqlite3.IntegrityError:
        db.rollback()
        return _erro(f'"{produto["nome"]}" está vinculado a outros registros e não pode ser excluído.', 409)
    return jsonify({"ok": True, "produto": produto})


@bp.post("/restaurar-demo")
def restaurar_demo():
    """Volta os produtos de exemplo aos valores originais e remove os demais.
    Só funciona enquanto não houver vendas nem compras (senão o estoque ficaria inconsistente)."""
    db = get_db()
    vendas, compras = db.execute("SELECT (SELECT COUNT(*) FROM vendas), (SELECT COUNT(*) FROM compras)").fetchone()
    if vendas or compras:
        # Voltar as quantidades de exemplo depois de vender/comprar faria o estoque divergir das vendas,
        # das compras e do caixa. Por isso a restauração só é permitida num banco sem operações.
        return _erro(
            f"Restauração indisponível: o banco já tem {vendas} venda(s) e {compras} compra(s). "
            "Restaurar as quantidades de exemplo deixaria o estoque inconsistente com as vendas, "
            "as compras e o caixa. Para recomeçar do zero, pare o servidor, faça um backup e "
            "substitua database/estoque.db.", 409)
    uid = _usuario_id()
    codigos_seed = {s["codigo"] for s in PRODUTOS_SEED}
    mantidos = 0
    try:
        for linha in db.execute("SELECT id, codigo FROM produtos").fetchall():
            if linha["codigo"] in codigos_seed:
                continue
            em_uso = db.execute(
                "SELECT EXISTS(SELECT 1 FROM itens_venda WHERE produto_id = ?) "
                "OR EXISTS(SELECT 1 FROM itens_compra WHERE produto_id = ?)",
                (linha["id"], linha["id"]),
            ).fetchone()[0]
            if em_uso:
                mantidos += 1
            else:
                db.execute("DELETE FROM produtos WHERE id = ?", (linha["id"],))

        for s in PRODUTOS_SEED:
            atual = db.execute("SELECT id, quantidade FROM produtos WHERE codigo = ?", (s["codigo"],)).fetchone()
            if not atual:
                inserir_produto(db, s, uid)
                continue
            db.execute(
                """UPDATE produtos
                      SET nome = ?, categoria = ?, unidade = ?, fornecedor_id = ?, preco_custo = ?,
                          preco_venda = ?, quantidade = ?, estoque_minimo = ?, descricao = ?,
                          atualizado_em = datetime('now', 'localtime')
                    WHERE id = ?""",
                (s["nome"], s["categoria"], s["unidade"], obter_ou_criar_fornecedor(db, s["fornecedor"]),
                 s["precoCusto"], s["precoVenda"], s["quantidade"], s["estoqueMinimo"], s["descricao"],
                 atual["id"]),
            )
            registrar_movimentacao(db, atual["id"], atual["quantidade"], s["quantidade"],
                                   "Restauração dos dados de demonstração", uid)
        db.commit()
    except sqlite3.Error:
        db.rollback()
        raise
    return jsonify({"ok": True, "mantidos": mantidos})
