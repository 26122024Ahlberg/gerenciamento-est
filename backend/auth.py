"""Autenticação (sessão no servidor), permissões por perfil, usuários e configurações."""
import re
import secrets
import threading
import time
import unicodedata

from flask import Blueprint, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from .comum import _dados_json, _erro, agora, iso
from .db import get_db

bp = Blueprint("auth", __name__, url_prefix="/api")

# scrypt não existe no Python 3.9 do macOS (LibreSSL); pbkdf2-sha256 com salt é o hash seguro disponível.
METODO_HASH = "pbkdf2:sha256"
# O "perfil" é o cargo que define as permissões (único valor que o servidor consulta).
# A coluna "cargo" é só uma descrição livre da função (ex.: "Operador de Estoque").
PERFIS = {"gerente": "Gerente", "usuario": "Funcionário"}
# Descrições que apenas repetem um nível de acesso: seguem sempre o perfil real, para a tela
# nunca mostrar "Gerente" para um funcionário (ou o contrário) depois de uma promoção/rebaixamento.
CARGOS_GENERICOS = {"gerente", "funcionario", "funcionaria", "usuario", "usuaria"}
RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
RE_USUARIO = re.compile(r"^[a-z0-9._-]{3,30}$")

# Configurações básicas da empresa (aparecem nos comprovantes). Chaves iniciadas por "_" são internas.
CONFIGURACOES = {
    "empresa_nome": ("Nome da empresa", 80, "Vértice ERP"),
    "empresa_cnpj": ("CNPJ", 18, ""),
    "empresa_telefone": ("Telefone", 20, ""),
    "empresa_email": ("E-mail", 120, ""),
    "empresa_endereco": ("Endereço", 200, ""),
}

# Rotas liberadas sem login.
PUBLICAS = {("POST", "/api/auth/login"), ("POST", "/api/auth/cadastro"), ("POST", "/api/auth/logout"),
            ("GET", "/api/auth/sessao"), ("GET", "/api/saude")}

# O que o funcionário pode fazer (o resto da API é exclusivo do gerente).
FUNCIONARIO_GET = ("/api/dashboard", "/api/produtos", "/api/movimentacoes", "/api/vendas", "/api/documentos",
                   "/api/financeiro", "/api/clientes", "/api/configuracoes")
FUNCIONARIO_POST = ("/api/vendas", "/api/documentos")

# Proteção contra tentativa e erro de senha: após 5 falhas em 5 minutos (mesmo IP + mesmo login),
# novas tentativas ficam bloqueadas até a janela passar. Guardado em memória (zera ao reiniciar).
MAX_TENTATIVAS = 5
JANELA_TENTATIVAS = 300  # segundos
_trava_tentativas = threading.Lock()


def chave_secreta(conn):
    """Chave das sessões, gerada uma vez e guardada no banco (as sessões sobrevivem ao reinício)."""
    linha = conn.execute("SELECT valor FROM configuracoes WHERE chave = '_secret_key'").fetchone()
    if linha:
        return linha[0]
    chave = secrets.token_hex(32)
    conn.execute("INSERT INTO configuracoes (chave, valor) VALUES ('_secret_key', ?)", (chave,))
    return chave


def usuario_atual():
    """Usuário da sessão, se existir e estiver ativo."""
    if "usuario_atual" not in g:
        u = None
        uid = session.get("uid")
        if uid:
            u = get_db().execute(
                "SELECT id, nome, usuario, email, perfil, cargo, ativo, sessao_versao FROM usuarios WHERE id = ?",
                (uid,),
            ).fetchone()
        # A versão da sessão muda no logout e na troca de senha: cookies emitidos antes deixam de valer.
        # Cookies antigos (sem "sv") equivalem à versão 0, então logins já abertos continuam válidos.
        valido = u and u["ativo"] and session.get("sv", 0) == u["sessao_versao"]
        g.usuario_atual = u if valido else None
    return g.usuario_atual


def eh_gerente():
    """True para o gerente logado (ou quando o login está desativado, como em testes antigos)."""
    if not current_app.config.get("LOGIN_OBRIGATORIO", True):
        return True
    u = usuario_atual()
    return bool(u and u["perfil"] == "gerente")


def _revogar_sessoes(db, uid):
    """Invalida todos os cookies de sessão já emitidos para o usuário. Devolve a nova versão."""
    db.execute("UPDATE usuarios SET sessao_versao = sessao_versao + 1 WHERE id = ?", (uid,))
    return db.execute("SELECT sessao_versao FROM usuarios WHERE id = ?", (uid,)).fetchone()[0]


def _chave_tentativa(ident):
    return (request.remote_addr or "?", ident)


def _bloqueado(ident):
    """Segundos restantes de bloqueio para este IP + login (0 = liberado)."""
    agora_s = time.monotonic()
    registro = current_app.extensions.setdefault("tentativas_login", {})
    with _trava_tentativas:
        falhas = [t for t in registro.get(_chave_tentativa(ident), []) if agora_s - t < JANELA_TENTATIVAS]
        registro[_chave_tentativa(ident)] = falhas
        if len(falhas) >= MAX_TENTATIVAS:
            return int(JANELA_TENTATIVAS - (agora_s - falhas[0])) + 1
    return 0


def _registrar_falha(ident):
    registro = current_app.extensions.setdefault("tentativas_login", {})
    with _trava_tentativas:
        registro.setdefault(_chave_tentativa(ident), []).append(time.monotonic())


def _limpar_falhas(ident):
    registro = current_app.extensions.setdefault("tentativas_login", {})
    with _trava_tentativas:
        registro.pop(_chave_tentativa(ident), None)


def id_usuario_atual():
    u = usuario_atual()
    return u["id"] if u else None


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if unicodedata.category(c) != "Mn")


def _funcao(cargo):
    """Descrição personalizada da função, ou "" se o cargo salvo for vazio ou só um nível de acesso."""
    cargo = str(cargo or "").strip()
    return "" if _sem_acento(cargo).lower() in CARGOS_GENERICOS else cargo


def _cargo_exibido(u):
    return _funcao(u["cargo"]) or PERFIS[u["perfil"]]


def _sessao_json(u):
    return {"id": u["id"], "nome": u["nome"], "usuario": u["usuario"], "email": u["email"],
            "cargo": _cargo_exibido(u), "perfil": u["perfil"]}


def _negado(status, mensagem):
    return jsonify({"ok": False, "mensagem": mensagem}), status


def verificar_acesso():
    """Executado antes de cada requisição: exige login na API e aplica as permissões do perfil."""
    caminho, metodo = request.path.rstrip("/"), request.method
    if not caminho.startswith("/api/") or not current_app.config.get("LOGIN_OBRIGATORIO", True):
        return None
    if metodo in ("OPTIONS", "HEAD") or (metodo, caminho) in PUBLICAS:
        return None
    u = usuario_atual()
    if not u:
        session.clear()
        return _negado(401, "Sessão expirada ou inexistente. Faça login novamente.")
    if u["perfil"] == "gerente":
        return None
    def dentro(prefixos):
        return any(caminho == p or caminho.startswith(p + "/") for p in prefixos)
    if metodo == "GET" and dentro(FUNCIONARIO_GET):
        return None
    if metodo == "POST" and dentro(FUNCIONARIO_POST):
        if caminho == "/api/documentos" and (request.get_json(silent=True) or {}).get("tipo") != "venda":
            return _negado(403, "Funcionários só podem emitir comprovantes de venda.")
        return None
    return _negado(403, "Você não tem permissão para esta operação (exclusiva do gerente).")


# ---------------------------------------------------------------- validação de usuários
def _validar_usuario(dados, editando_id=None, senha_obrigatoria=True):
    erros = {}
    nome = str(dados.get("nome") or "").strip()
    usuario = str(dados.get("usuario") or "").strip().lower()
    email = str(dados.get("email") or "").strip().lower()
    senha = str(dados.get("senha") or "")
    confirmacao = str(dados.get("confirmacao") if dados.get("confirmacao") is not None else senha)
    cargo = str(dados.get("cargo") or "").strip()[:60]

    if len(nome) < 3:
        erros["nome"] = "Informe o nome completo (mínimo 3 caracteres)."
    elif len(nome) > 80:
        erros["nome"] = "O nome deve ter no máximo 80 caracteres."
    if not RE_USUARIO.match(usuario):
        erros["usuario"] = "Usuário: 3 a 30 caracteres (letras minúsculas, números, ponto, hífen ou _)."
    if not RE_EMAIL.match(email) or len(email) > 120:
        erros["email"] = "Informe um e-mail válido."
    if senha or senha_obrigatoria:
        if len(senha) < 6:
            erros["senha"] = "A senha deve ter pelo menos 6 caracteres."
        elif senha != confirmacao:
            erros["confirmacao"] = "A confirmação não confere com a senha."

    db = get_db()
    if "usuario" not in erros and db.execute(
            "SELECT 1 FROM usuarios WHERE lower(usuario) = ? AND id IS NOT ?", (usuario, editando_id)).fetchone():
        erros["usuario"] = "Este nome de usuário já está em uso."
    if "email" not in erros and db.execute(
            "SELECT 1 FROM usuarios WHERE lower(email) = ? AND id IS NOT ?", (email, editando_id)).fetchone():
        erros["email"] = "Este e-mail já está cadastrado."
    return {"nome": nome, "usuario": usuario, "email": email, "senha": senha, "cargo": cargo}, erros


def _usuario_json(u):
    return {"id": u["id"], "nome": u["nome"], "usuario": u["usuario"], "email": u["email"], "perfil": u["perfil"],
            "perfilRotulo": PERFIS[u["perfil"]], "cargo": _cargo_exibido(u), "funcao": _funcao(u["cargo"]),
            "ativo": bool(u["ativo"]),
            "criadoEm": iso(u["criado_em"])}


def _obter_usuario(uid):
    return get_db().execute("SELECT * FROM usuarios WHERE id = ?", (uid,)).fetchone()


def _gerentes_ativos(excluir_id):
    return get_db().execute(
        "SELECT COUNT(*) FROM usuarios WHERE perfil = 'gerente' AND ativo = 1 AND id <> ?", (excluir_id,)
    ).fetchone()[0]


# ---------------------------------------------------------------- autenticação
@bp.post("/auth/cadastro")
def solicitar_cadastro():
    """Solicitação de cadastro de funcionário: fica inativa até o gerente aprovar."""
    dados = (_dados_json() or {})
    v, erros = _validar_usuario(dados)
    if erros:
        return _erro("Verifique os campos destacados.", 400, erros=erros)
    db = get_db()
    db.execute(
        """INSERT INTO usuarios (nome, usuario, email, senha_hash, perfil, cargo, ativo, criado_em)
           VALUES (?, ?, ?, ?, 'usuario', ?, 0, ?)""",
        (v["nome"], v["usuario"], v["email"], generate_password_hash(v["senha"], method=METODO_HASH),
         "Funcionário", agora()),  # o cargo é definido pelo gerente, não por quem solicita
    )
    db.commit()
    return jsonify({"ok": True, "mensagem": "Cadastro enviado! O acesso será liberado após a aprovação do gerente."}), 201


@bp.post("/auth/login")
def login():
    dados = (_dados_json() or {})
    ident = str(dados.get("identificador") or "").strip().lower()
    senha = str(dados.get("senha") or "")
    perfil_esperado = dados.get("perfil")
    if not ident or not senha:
        return _erro("Informe o usuário/e-mail e a senha.", 400)
    espera = _bloqueado(ident)
    if espera:
        minutos = max(1, round(espera / 60))
        return _negado(429, f"Muitas tentativas de login sem sucesso. Aguarde cerca de {minutos} minuto(s) "
                            "e tente novamente.")
    u = get_db().execute(
        "SELECT * FROM usuarios WHERE lower(usuario) = ? OR lower(email) = ?", (ident, ident)
    ).fetchone()
    if not u or not check_password_hash(u["senha_hash"], senha):
        _registrar_falha(ident)
        return _negado(401, "E-mail/usuário ou senha incorretos.")
    _limpar_falhas(ident)
    if not u["ativo"]:
        return _negado(403, "Conta inativa ou aguardando aprovação do gerente.")
    if perfil_esperado in PERFIS and u["perfil"] != perfil_esperado:
        return _negado(403, f"Esta conta não possui acesso de {PERFIS[perfil_esperado]}. "
                            "Volte e selecione o perfil correto.")
    session.clear()
    session["uid"] = u["id"]
    session["sv"] = u["sessao_versao"]
    session.permanent = bool(dados.get("lembrar"))
    return jsonify({"ok": True, "sessao": _sessao_json(u)})


@bp.post("/auth/logout")
def logout():
    """Encerra a sessão. Também invalida cópias do cookie (e outras sessões abertas deste usuário)."""
    u = usuario_atual()
    if u:
        db = get_db()
        _revogar_sessoes(db, u["id"])
        db.commit()
    session.clear()
    return jsonify({"ok": True})


@bp.get("/auth/sessao")
def sessao_atual():
    u = usuario_atual()
    if not u:
        return _negado(401, "Nenhuma sessão ativa.")
    return jsonify({"ok": True, "sessao": _sessao_json(u)})


# ---------------------------------------------------------------- usuários (somente gerente)
@bp.get("/usuarios")
def listar_usuarios():
    linhas = get_db().execute("SELECT * FROM usuarios ORDER BY ativo, nome COLLATE PTBR").fetchall()
    return jsonify([_usuario_json(u) for u in linhas])


@bp.post("/usuarios")
def criar_usuario():
    dados = (_dados_json() or {})
    v, erros = _validar_usuario(dados)
    perfil = dados.get("perfil") or "usuario"
    if perfil not in PERFIS:
        erros["perfil"] = "Cargo inválido: escolha Gerente ou Funcionário."
    if erros:
        return _erro("Verifique os campos destacados.", 400, erros=erros)
    db = get_db()
    cur = db.execute(
        """INSERT INTO usuarios (nome, usuario, email, senha_hash, perfil, cargo, ativo, criado_em)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (v["nome"], v["usuario"], v["email"], generate_password_hash(v["senha"], method=METODO_HASH), perfil,
         _funcao(v["cargo"]) or PERFIS[perfil], 0 if dados.get("ativo") is False else 1, agora()),
    )
    db.commit()
    return jsonify({"ok": True, "usuario": _usuario_json(_obter_usuario(cur.lastrowid)),
                    "mensagem": f"Usuário \"{v['nome']}\" cadastrado como {PERFIS[perfil]}."}), 201


@bp.put("/usuarios/<int:uid>")
def editar_usuario(uid):
    atual = _obter_usuario(uid)
    if not atual:
        return _negado(404, "Usuário não encontrado.")
    dados = (_dados_json() or {})
    v, erros = _validar_usuario(dados, editando_id=uid, senha_obrigatoria=False)
    perfil = dados.get("perfil") or atual["perfil"]
    if perfil not in PERFIS:
        erros["perfil"] = "Cargo inválido: escolha Gerente ou Funcionário."
    elif atual["perfil"] == "gerente" and perfil != "gerente":
        if uid == id_usuario_atual():
            erros["perfil"] = "Você não pode remover o seu próprio cargo de gerente."
        elif atual["ativo"] and _gerentes_ativos(uid) == 0:
            erros["perfil"] = "Não é possível rebaixar: o sistema precisa de pelo menos um gerente ativo."
    if erros:
        # Erro só no cargo: a mensagem principal já diz o motivo.
        mensagem = erros["perfil"] if list(erros) == ["perfil"] else "Verifique os campos destacados."
        return _erro(mensagem, 400, erros=erros)
    db = get_db()
    db.execute("UPDATE usuarios SET nome = ?, usuario = ?, email = ?, perfil = ?, cargo = ? WHERE id = ?",
               (v["nome"], v["usuario"], v["email"], perfil, _funcao(v["cargo"]) or PERFIS[perfil], uid))
    if v["senha"]:
        db.execute("UPDATE usuarios SET senha_hash = ? WHERE id = ?",
                   (generate_password_hash(v["senha"], method=METODO_HASH), uid))
        # Senha nova: sessões abertas com a senha antiga são encerradas (menos a do próprio gerente).
        nova_versao = _revogar_sessoes(db, uid)
        if uid == id_usuario_atual():
            session["sv"] = nova_versao
    db.commit()
    if perfil != atual["perfil"]:
        mensagem = (f"\"{v['nome']}\" agora é {PERFIS[perfil]}. As permissões já foram atualizadas; "
                    f"no login, escolha \"Entrar como {PERFIS[perfil]}\".")
    else:
        mensagem = f"Usuário \"{v['nome']}\" atualizado."
    return jsonify({"ok": True, "usuario": _usuario_json(_obter_usuario(uid)), "mensagem": mensagem})


@bp.post("/usuarios/<int:uid>/ativo")
def alterar_ativo(uid):
    atual = _obter_usuario(uid)
    if not atual:
        return _negado(404, "Usuário não encontrado.")
    ativo = bool((_dados_json() or {}).get("ativo"))
    if not ativo:
        if uid == id_usuario_atual():
            return _erro("Você não pode desativar a sua própria conta.", 400)
        if atual["perfil"] == "gerente" and _gerentes_ativos(uid) == 0:
            return _erro("O sistema precisa de pelo menos um gerente ativo.", 400)
    db = get_db()
    db.execute("UPDATE usuarios SET ativo = ? WHERE id = ?", (1 if ativo else 0, uid))
    db.commit()
    return jsonify({"ok": True, "usuario": _usuario_json(_obter_usuario(uid))})


# ---------------------------------------------------------------- configurações
def ler_configuracoes():
    salvas = dict(get_db().execute("SELECT chave, valor FROM configuracoes WHERE chave NOT LIKE '\\_%' ESCAPE '\\'"))
    return {k: salvas.get(k, padrao) for k, (_r, _t, padrao) in CONFIGURACOES.items()}


@bp.get("/configuracoes")
def obter_configuracoes():
    return jsonify(ler_configuracoes())


@bp.put("/configuracoes")
def salvar_configuracoes():
    dados = (_dados_json() or {})
    erros, valores = {}, {}
    for chave, (rotulo, tamanho, _p) in CONFIGURACOES.items():
        valor = str(dados.get(chave) if dados.get(chave) is not None else "").strip()
        if len(valor) > tamanho:
            erros[chave] = f"{rotulo}: máximo de {tamanho} caracteres."
        valores[chave] = valor
    if not valores["empresa_nome"]:
        erros["empresa_nome"] = "Informe o nome da empresa."
    if valores["empresa_email"] and not RE_EMAIL.match(valores["empresa_email"]):
        erros["empresa_email"] = "Informe um e-mail válido."
    if erros:
        return _erro("Verifique os campos destacados.", 400, erros=erros)
    db = get_db()
    for chave, valor in valores.items():
        db.execute(
            """INSERT INTO configuracoes (chave, valor, atualizado_em) VALUES (?, ?, ?)
               ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor, atualizado_em = excluded.atualizado_em""",
            (chave, valor, agora()),
        )
    db.commit()
    return jsonify({"ok": True, "configuracoes": ler_configuracoes()})
