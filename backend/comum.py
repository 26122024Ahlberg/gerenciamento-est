"""Funções compartilhadas pelos módulos de vendas, compras, movimentações e financeiro."""
from datetime import datetime

from flask import jsonify, request

from .db import get_db, obter_ou_criar_fornecedor  # noqa: F401  (reexportado)
from .produtos import (QTD_ITEM_MAX, VALOR_MAX, _dados_json, _erro, _id, _inteiro, _numero,  # noqa: F401
                       _usuario_id)


class ErroOperacao(Exception):
    """Erro de regra de negócio: desfaz a transação e vira uma resposta HTTP."""

    def __init__(self, mensagem, http=400, **extra):
        super().__init__(mensagem)
        self.mensagem, self.http, self.extra = mensagem, http, extra

    def resposta(self):
        return _erro(self.mensagem, self.http, **self.extra)


def agora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def iso(data):
    return data.replace(" ", "T") if data else None


def executar_transacao(funcao):
    """Executa `funcao(db)` numa transação única (BEGIN IMMEDIATE): ou grava tudo, ou nada."""
    db = get_db()
    try:
        db.execute("BEGIN IMMEDIATE")
        resultado = funcao(db)
        db.commit()
        return resultado
    except ErroOperacao:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


def ler_itens(dados, com_custo=False):
    """Valida a lista de itens enviada pelo front-end."""
    itens = dados.get("itens")
    if not isinstance(itens, list) or not itens:
        raise ErroOperacao("Adicione pelo menos um produto.")
    if len(itens) > 100:
        raise ErroOperacao("Máximo de 100 itens por operação.")
    lidos = []
    for i, item in enumerate(itens, start=1):
        if not isinstance(item, dict):
            raise ErroOperacao(f"Item {i} inválido.")
        produto_id = _id(item.get("produtoId"))
        quantidade = _inteiro(item.get("quantidade"))
        if not produto_id:
            raise ErroOperacao(f"Item {i}: selecione um produto.")
        if quantidade is None or quantidade <= 0:
            raise ErroOperacao(f"Item {i}: a quantidade deve ser um número inteiro maior que zero.")
        if quantidade > QTD_ITEM_MAX:
            raise ErroOperacao(f"Item {i}: quantidade muito alta (máximo {QTD_ITEM_MAX:,} por item).".replace(",", "."))
        lido = {"produtoId": produto_id, "quantidade": quantidade}
        if com_custo:
            custo = _numero(item.get("custoUnitario"))
            if custo is None or custo < 0:
                raise ErroOperacao(f"Item {i}: informe um custo unitário válido.")
            if custo > VALOR_MAX:
                raise ErroOperacao(f"Item {i}: custo unitário muito alto (máximo R$ 1.000.000.000,00).")
            lido["custoUnitario"] = round(custo, 2)
        lidos.append(lido)
    return lidos


def obter_produto(db, produto_id):
    p = db.execute("SELECT id, codigo, nome, unidade, quantidade, preco_venda, preco_custo FROM produtos WHERE id = ?",
                   (produto_id,)).fetchone()
    if not p:
        raise ErroOperacao(f"Produto #{produto_id} não encontrado.", 404)
    return p


def texto(dados, campo, maximo):
    v = dados.get(campo)
    v = "" if v is None else str(v).strip()
    if len(v) > maximo:
        raise ErroOperacao(f"O campo '{campo}' aceita no máximo {maximo} caracteres.")
    return v


def responder(resultado, http=200):
    return jsonify(resultado), http


def id_opcional(dados, campo, rotulo):
    """Lê um id opcional (ex.: clienteId). Ausente/vazio → None; presente mas inválido → erro 400."""
    valor = dados.get(campo)
    if valor in (None, ""):
        return None
    n = _id(valor)
    if n is None:
        raise ErroOperacao(f"{rotulo} inválido. Atualize a página e selecione novamente.", erros={campo: f"{rotulo} inválido."})
    return n


def termo_busca():
    return request.args.get("busca", "").strip()
