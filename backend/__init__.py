"""Backend Flask do Vértice ERP: API REST + páginas do front-end na mesma origem."""
import os
import sqlite3
from datetime import timedelta

from flask import Flask, abort, g, jsonify, request, send_from_directory
from werkzeug.exceptions import HTTPException

from . import (auth, cadastros, compras, dashboard, db, documentos, financeiro, movimentacoes, produtos,
               relatorios, vendas)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BANCO_PADRAO = os.path.join(RAIZ, "database", "estoque.db")
# Só estes arquivos do front-end são servidos (nunca o banco nem o código Python).
PASTAS_PUBLICAS = ("css", "js")
EXTENSOES_PUBLICAS = (".html", ".css", ".js", ".svg", ".png", ".jpg", ".jpeg", ".ico", ".webp")


def create_app(config=None):
    app = Flask(__name__, static_folder=None)
    app.config["DATABASE"] = os.environ.get("ESTOQUE_DB", BANCO_PADRAO)
    app.json.sort_keys = False
    app.json.ensure_ascii = False
    if config:
        app.config.update(config)

    app.config.setdefault("LOGIN_OBRIGATORIO", True)
    db.iniciar_banco(app.config["DATABASE"])
    # Sessão assinada em cookie; a chave fica no banco, então o login sobrevive ao reinício do servidor.
    conn = db.conectar(app.config["DATABASE"])
    try:
        app.secret_key = auth.chave_secreta(conn)
        conn.commit()
    finally:
        conn.close()
    app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax",
                      PERMANENT_SESSION_LIFETIME=timedelta(days=7))
    app.before_request(auth.verificar_acesso)
    app.teardown_appcontext(db.fechar_db)
    app.register_blueprint(produtos.bp)
    app.register_blueprint(dashboard.bp)
    for modulo in (auth, vendas, compras, movimentacoes, financeiro, cadastros, documentos, relatorios):
        app.register_blueprint(modulo.bp)

    @app.get("/api/saude")
    def saude():
        # "app" identifica este sistema (app.py usa isso para reconhecer uma instância antiga na porta).
        return jsonify({"ok": True, "app": "vertice-erp", "autenticacao": True})

    # Rota da API inexistente: 404 em JSON para qualquer método. Sem isto, um POST caía na rota de
    # arquivos estáticos (só GET) e o Flask respondia 405 "method not allowed", o que confundia.
    @app.route("/api/<path:_resto>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def api_inexistente(_resto):
        abort(404, f"Rota da API não encontrada: {request.method} {request.path}")

    # ---------- Front-end ----------
    @app.get("/")
    def inicio():
        return send_from_directory(RAIZ, "index.html")

    @app.get("/<path:caminho>")
    def arquivos(caminho):
        if caminho.startswith("api/"):
            abort(404)
        pasta = caminho.split("/", 1)[0]
        na_raiz = "/" not in caminho and caminho.endswith(".html")
        if not (na_raiz or pasta in PASTAS_PUBLICAS) or not caminho.lower().endswith(EXTENSOES_PUBLICAS):
            abort(404)
        resposta = send_from_directory(RAIZ, caminho)
        resposta.headers["Cache-Control"] = "no-cache"
        return resposta

    # ---------- Erros sempre em JSON na API ----------
    @app.errorhandler(HTTPException)
    def erro_http(e):
        if request.path.startswith("/api/"):
            mensagem = "Erro interno no servidor. Tente novamente." if e.code >= 500 else e.description
            return jsonify({"ok": False, "mensagem": mensagem}), e.code
        return e

    # Número grande demais para o SQLite (ex.: /api/produtos/99999999999999999999): entrada inválida, não erro 500.
    @app.errorhandler(OverflowError)
    def erro_numero_grande(_e):
        conn = g.get("db")
        if conn is not None:
            conn.rollback()
        return jsonify({"ok": False, "mensagem": "Valor numérico fora do limite permitido."}), 400

    @app.errorhandler(sqlite3.Error)
    def erro_banco(e):
        app.logger.exception("Erro no banco de dados")
        return jsonify({"ok": False, "mensagem": "Erro ao acessar o banco de dados."}), 500

    return app


def __getattr__(nome):
    """Permite `from backend import app` (cria o app sob demanda, uma única vez)."""
    if nome == "app":
        global _app_padrao
        if _app_padrao is None:
            _app_padrao = create_app()
        return _app_padrao
    raise AttributeError(f"module 'backend' has no attribute {nome!r}")


_app_padrao = None
