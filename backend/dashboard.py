"""Indicadores do dashboard, calculados a partir do banco."""
from datetime import date

from flask import Blueprint, jsonify

from .db import get_db
from .produtos import ocultar_custo, produtos_em_alerta, resumo_visivel

bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")

MESES = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"]


def _ultimos_meses(qtd):
    hoje = date.today()
    ano, mes = hoje.year, hoje.month
    meses = []
    for _ in range(qtd):
        meses.append((ano, mes))
        mes -= 1
        if mes == 0:
            ano, mes = ano - 1, 12
    return list(reversed(meses))


@bp.get("")
def indicadores():
    db = get_db()

    # Vendas concluídas por mês (últimos 7 meses).
    meses = _ultimos_meses(7)
    inicio = f"{meses[0][0]:04d}-{meses[0][1]:02d}-01"
    por_mes = {
        l["mes"]: (l["total"], l["pedidos"])
        for l in db.execute(
            """SELECT strftime('%Y-%m', data) AS mes, SUM(total) AS total, COUNT(*) AS pedidos
                 FROM vendas
                WHERE status = 'concluida' AND data >= ?
                GROUP BY mes""",
            (inicio,),
        )
    }
    vendas_mensais = []
    for ano, mes in meses:
        total, _ = por_mes.get(f"{ano:04d}-{mes:02d}", (0, 0))
        vendas_mensais.append({"mes": MESES[mes - 1], "valor": round(total or 0, 2)})

    atual_total, atual_pedidos = por_mes.get(f"{meses[-1][0]:04d}-{meses[-1][1]:02d}", (0, 0))
    anterior_total, _ = por_mes.get(f"{meses[-2][0]:04d}-{meses[-2][1]:02d}", (0, 0))
    variacao = None
    if anterior_total:
        variacao = round(((atual_total or 0) - anterior_total) / anterior_total * 100, 1)

    movimentacoes = [
        {
            "tipo": l["tipo"],
            "produto": l["produto"],
            "quantidade": l["quantidade"],
            "motivo": l["motivo"],
            "responsavel": l["responsavel"] or "Sistema",
            "data": l["criado_em"].replace(" ", "T"),
        }
        for l in db.execute(
            """SELECT m.tipo, m.quantidade, m.motivo, m.criado_em, p.nome AS produto, u.nome AS responsavel
                 FROM movimentacoes_estoque m
                 JOIN produtos p ON p.id = m.produto_id
                 LEFT JOIN usuarios u ON u.id = m.usuario_id
                ORDER BY m.criado_em DESC, m.id DESC
                LIMIT 5"""
        )
    ]
    mov_hoje = db.execute(
        "SELECT COUNT(*) FROM movimentacoes_estoque WHERE date(criado_em) = date('now', 'localtime')"
    ).fetchone()[0]

    return jsonify({
        "estoque": resumo_visivel(),  # sem valor a custo para o funcionário
        "alertas": ocultar_custo(produtos_em_alerta(limite=5)),
        "vendasMes": {"total": round(atual_total or 0, 2), "pedidos": atual_pedidos or 0, "variacao": variacao},
        "vendasMensais": vendas_mensais,
        "movimentacoes": movimentacoes,
        "movimentacoesHoje": mov_hoje,
    })
