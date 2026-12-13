"""Regressão das correções da auditoria de 13/11/2026 (banco temporário, login obrigatório).

Executar:  .venv/bin/python -m unittest discover -s tests -v
"""
import os
import shutil
import sqlite3
import tempfile
import unittest

from backend import create_app

PRODUTO = {"codigo": "COR-001", "nome": "Produto Correção", "categoria": "Outros", "unidade": "un",
           "fornecedor": "Forn Correção", "precoCusto": "10", "precoVenda": "20", "quantidade": "10",
           "estoqueMinimo": "2", "descricao": ""}


class CorrecoesTest(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.banco = os.path.join(self.pasta, "teste.db")
        self.app = create_app({"DATABASE": self.banco, "TESTING": True})

    def tearDown(self):
        shutil.rmtree(self.pasta, ignore_errors=True)

    def entrar(self, ident="admin", senha="admin123", perfil="gerente", cliente=None):
        c = cliente or self.app.test_client()
        r = c.post("/api/auth/login", json={"identificador": ident, "senha": senha, "perfil": perfil})
        return c, r

    def gerente(self):
        c, r = self.entrar()
        self.assertEqual(r.status_code, 200)
        return c

    def funcionario(self):
        c, r = self.entrar("funcionario", "func123", "usuario")
        self.assertEqual(r.status_code, 200)
        return c

    def qtd(self, pid):
        return sqlite3.connect(self.banco).execute("SELECT quantidade FROM produtos WHERE id = ?", (pid,)).fetchone()[0]

    # ---------- B1: "Restaurar demo" não pode desfazer o estoque de vendas/compras ----------
    def test_restaurar_demo_bloqueado_quando_ha_vendas(self):
        g = self.gerente()
        self.assertEqual(g.post("/api/vendas", json={"itens": [{"produtoId": 4, "quantidade": 5}]}).status_code, 201)
        r = g.post("/api/produtos/restaurar-demo")
        self.assertEqual(r.status_code, 409)
        self.assertIn("inconsistente", r.get_json()["mensagem"])
        self.assertEqual(self.qtd(4), 155)  # estoque continua coerente com a venda

    def test_restaurar_demo_bloqueado_quando_ha_compras(self):
        g = self.gerente()
        g.post("/api/compras", json={"fornecedor": "X", "itens": [{"produtoId": 5, "quantidade": 3, "custoUnitario": 1}]})
        self.assertEqual(g.post("/api/produtos/restaurar-demo").status_code, 409)
        self.assertEqual(self.qtd(5), 3)

    def test_restaurar_demo_funciona_sem_operacoes(self):
        g = self.gerente()
        g.put("/api/produtos/1", json={**PRODUTO, "codigo": "PER-001", "quantidade": "1"})
        self.assertEqual(g.post("/api/produtos/restaurar-demo").status_code, 200)
        self.assertEqual(self.qtd(1), 42)

    # ---------- B2: entradas fora do limite → 400 (nunca 500) ----------
    def test_quantidades_e_valores_fora_do_limite(self):
        g = self.gerente()
        casos = [
            ("post", "/api/produtos", {**PRODUTO, "quantidade": "99999999999999999999"}),
            ("post", "/api/produtos", {**PRODUTO, "estoqueMinimo": "1e12"}),
            ("post", "/api/produtos", {**PRODUTO, "precoCusto": "1e15", "precoVenda": "2e15"}),
            ("put", "/api/produtos/1", {**PRODUTO, "codigo": "PER-001", "quantidade": 1e19}),
            ("post", "/api/compras", {"fornecedor": "X", "itens": [{"produtoId": 1, "quantidade": 1e19, "custoUnitario": 1}]}),
            ("post", "/api/compras", {"fornecedor": "X", "itens": [{"produtoId": 1, "quantidade": 1, "custoUnitario": 1e300}]}),
            ("post", "/api/compras", {"fornecedor": "X", "itens": [{"produtoId": 1e19, "quantidade": 1, "custoUnitario": 1}]}),
            ("post", "/api/vendas", {"itens": [{"produtoId": 1, "quantidade": 1e19}]}),
            ("post", "/api/vendas", {"itens": [{"produtoId": 99999999999999999999, "quantidade": 1}]}),
            ("post", "/api/documentos", {"tipo": "venda", "operacaoId": 99999999999999999999}),
            ("post", "/api/financeiro", {"tipo": "receita", "descricao": "Teste", "valor": 1e300}),
        ]
        for metodo, url, corpo in casos:
            r = getattr(g, metodo)(url, json=corpo)
            self.assertEqual(r.status_code, 400, f"{metodo} {url} {corpo} -> {r.status_code}")
            self.assertFalse(r.get_json()["ok"])
        for url in ("/api/produtos/99999999999999999999", "/api/clientes/99999999999999999999"):
            r = g.get(url)
            self.assertEqual(r.status_code, 400, url)
            self.assertIn("limite", r.get_json()["mensagem"])
        self.assertEqual(self.qtd(1), 42)  # nada foi gravado

    def test_limites_validos_continuam_aceitos(self):
        g = self.gerente()
        r = g.post("/api/produtos", json={**PRODUTO, "quantidade": "1000000000", "precoVenda": "1000000000"})
        self.assertEqual(r.status_code, 201, r.get_json())
        r = g.post("/api/compras", json={"fornecedor": "X", "itens": [{"produtoId": 3, "quantidade": 1000000, "custoUnitario": 1}]})
        self.assertEqual(r.status_code, 201, r.get_json())

    # ---------- B3: ids inválidos → 400 ----------
    def test_cliente_e_fornecedor_invalidos(self):
        g = self.gerente()
        for valor in ("abc", 0, -1, 1.5):
            r = g.post("/api/vendas", json={"clienteId": valor, "itens": [{"produtoId": 1, "quantidade": 1}]})
            self.assertEqual(r.status_code, 400, valor)
            self.assertIn("clienteId", r.get_json()["erros"])
            r = g.post("/api/compras", json={"fornecedorId": valor, "itens": [{"produtoId": 1, "quantidade": 1, "custoUnitario": 1}]})
            self.assertEqual(r.status_code, 400, valor)
        self.assertEqual(sqlite3.connect(self.banco).execute("SELECT COUNT(*) FROM vendas").fetchone()[0], 0)
        # sem cliente (consumidor final) continua permitido
        self.assertEqual(g.post("/api/vendas", json={"clienteId": "", "itens": [{"produtoId": 1, "quantidade": 1}]}).status_code, 201)

    # ---------- B4: custo não é enviado ao funcionário ----------
    def test_funcionario_nao_recebe_custo(self):
        f, g = self.funcionario(), self.gerente()
        self.assertNotIn("precoCusto", f.get("/api/produtos").get_json()[0])
        self.assertNotIn("precoCusto", f.get("/api/produtos/1").get_json())
        self.assertNotIn("precoCusto", f.get("/api/produtos/estoque-baixo").get_json()[0])
        self.assertNotIn("valorCusto", f.get("/api/produtos/resumo").get_json())
        d = f.get("/api/dashboard").get_json()
        self.assertNotIn("valorCusto", d["estoque"])
        self.assertNotIn("precoCusto", d["alertas"][0])
        self.assertIn("precoVenda", f.get("/api/produtos/1").get_json())  # o funcionário vende: precisa do preço
        self.assertIn("precoCusto", g.get("/api/produtos/1").get_json())
        self.assertIn("valorCusto", g.get("/api/dashboard").get_json()["estoque"])

    # ---------- B5: logout revoga o cookie; limite de tentativas ----------
    def test_logout_invalida_copia_do_cookie(self):
        c = self.gerente()
        cookie = c.get_cookie("session").value
        copia = self.app.test_client()
        copia.set_cookie("session", cookie)
        self.assertEqual(copia.get("/api/produtos").status_code, 200)
        c.post("/api/auth/logout")
        self.assertEqual(copia.get("/api/produtos").status_code, 401)
        self.assertEqual(self.entrar()[1].status_code, 200)  # novo login funciona normalmente

    def test_sessao_antiga_sem_versao_continua_valida(self):
        c = self.app.test_client()
        with c.session_transaction() as s:  # cookie emitido antes da correção (só com "uid")
            s["uid"] = 1
        self.assertEqual(c.get("/api/produtos").status_code, 200)

    def test_troca_de_senha_encerra_outras_sessoes(self):
        g = self.gerente()
        f = self.funcionario()
        r = g.put("/api/usuarios/2", json={"nome": "Carlos Mendes", "usuario": "funcionario", "email": "funcionario@vertice.com",
                                            "perfil": "usuario", "senha": "nova123", "confirmacao": "nova123"})
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(f.get("/api/produtos").status_code, 401)
        self.assertEqual(self.entrar("funcionario", "nova123", "usuario")[1].status_code, 200)
        # o gerente que troca a própria senha continua logado
        r = g.put("/api/usuarios/1", json={"nome": "Ana Ribeiro", "usuario": "admin", "email": "admin@vertice.com",
                                            "perfil": "gerente", "senha": "admin456", "confirmacao": "admin456"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(g.get("/api/produtos").status_code, 200)

    def test_limite_de_tentativas_de_login(self):
        for _ in range(5):
            self.assertEqual(self.entrar(senha="errada")[1].status_code, 401)
        r = self.entrar()[1]  # mesmo com a senha certa, bloqueado
        self.assertEqual(r.status_code, 429)
        self.assertIn("Aguarde", r.get_json()["mensagem"])
        self.assertEqual(self.entrar("funcionario", "func123", "usuario")[1].status_code, 200)  # outro login não é afetado
        # a janela expira
        for chave, falhas in self.app.extensions["tentativas_login"].items():
            self.app.extensions["tentativas_login"][chave] = [t - 301 for t in falhas]
        self.assertEqual(self.entrar()[1].status_code, 200)

    def test_acerto_zera_contador(self):
        for _ in range(4):
            self.entrar(senha="errada")
        self.assertEqual(self.entrar()[1].status_code, 200)
        for _ in range(4):
            self.entrar(senha="errada")
        self.assertEqual(self.entrar()[1].status_code, 200)

    # ---------- B6: cargo do cadastro público ----------
    def test_cadastro_publico_ignora_cargo(self):
        c = self.app.test_client()
        r = c.post("/api/auth/cadastro", json={"nome": "Teste Cargo", "usuario": "tcargo", "email": "tc@t.com",
                                                "senha": "abc123", "confirmacao": "abc123", "cargo": "Gerente Geral",
                                                "perfil": "gerente"})
        self.assertEqual(r.status_code, 201)
        linha = sqlite3.connect(self.banco).execute(
            "SELECT perfil, cargo, ativo FROM usuarios WHERE usuario = 'tcargo'").fetchone()
        self.assertEqual(linha, ("usuario", "Funcionário", 0))

    # ---------- Migração: banco antigo recebe a coluna nova sem perder dados ----------
    def test_migracao_adiciona_sessao_versao(self):
        caminho = os.path.join(self.pasta, "antigo.db")
        conn = sqlite3.connect(caminho)
        conn.execute("CREATE TABLE usuarios (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL, "
                     "usuario TEXT NOT NULL UNIQUE, email TEXT NOT NULL UNIQUE, senha_hash TEXT NOT NULL, "
                     "perfil TEXT NOT NULL, cargo TEXT, ativo INTEGER NOT NULL DEFAULT 1, "
                     "criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
        conn.commit()
        conn.close()
        app = create_app({"DATABASE": caminho})
        colunas = {l[1] for l in sqlite3.connect(caminho).execute("PRAGMA table_info(usuarios)")}
        self.assertIn("sessao_versao", colunas)
        c = app.test_client()
        r = c.post("/api/auth/login", json={"identificador": "admin", "senha": "admin123", "perfil": "gerente"})
        self.assertEqual(r.status_code, 200)


if __name__ == "__main__":
    unittest.main()
