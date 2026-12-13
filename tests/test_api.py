"""Testes da API (usam um banco temporário, nunca o banco real).

Executar:  .venv/bin/python -m unittest discover -s tests -v
"""
import os
import sqlite3
import tempfile
import unittest

from backend import create_app

PRODUTO = {
    "codigo": "tst-001", "nome": "Produto Teste", "categoria": "Outros", "unidade": "un",
    "fornecedor": "Fornecedor Teste", "precoCusto": "10,50", "precoVenda": "20",
    "quantidade": "8", "estoqueMinimo": "5", "descricao": "criado no teste",
}


class ApiProdutosTest(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.banco = os.path.join(self.pasta.name, "teste.db")
        self.app = create_app({"LOGIN_OBRIGATORIO": False, "DATABASE": self.banco, "TESTING": True})
        self.c = self.app.test_client()

    def tearDown(self):
        self.pasta.cleanup()

    def criar(self, **extra):
        return self.c.post("/api/produtos", json={**PRODUTO, **extra}, headers={"X-Usuario-Id": "1"})

    # ---------- Banco ----------
    def test_cria_tabelas_e_semeia_cinco_produtos(self):
        conn = sqlite3.connect(self.banco)
        tabelas = {l[0] for l in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        for t in ["usuarios", "produtos", "movimentacoes_estoque", "clientes", "fornecedores", "vendas",
                  "itens_venda", "compras", "itens_compra", "lancamentos_financeiros"]:
            self.assertIn(t, tabelas)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM produtos").fetchone()[0], 5)
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0], 2)
        conn.close()

    def test_reiniciar_nao_duplica_nem_apaga(self):
        self.assertEqual(self.criar().status_code, 201)
        app2 = create_app({"LOGIN_OBRIGATORIO": False, "DATABASE": self.banco})  # simula reinício do servidor
        lista = app2.test_client().get("/api/produtos").get_json()
        self.assertEqual(len(lista), 6)
        self.assertIn("TST-001", [p["codigo"] for p in lista])

    def test_nao_semeia_se_banco_tem_produtos(self):
        for p in self.c.get("/api/produtos").get_json():
            self.c.delete(f"/api/produtos/{p['id']}")
        self.criar()
        create_app({"LOGIN_OBRIGATORIO": False, "DATABASE": self.banco})
        self.assertEqual(len(self.c.get("/api/produtos").get_json()), 1)

    # ---------- CRUD ----------
    def test_cadastrar(self):
        r = self.criar()
        self.assertEqual(r.status_code, 201)
        p = r.get_json()["produto"]
        self.assertEqual(p["codigo"], "TST-001")
        self.assertEqual(p["precoCusto"], 10.5)
        self.assertEqual(p["quantidade"], 8)
        self.assertEqual(p["fornecedor"], "Fornecedor Teste")
        self.assertEqual(self.c.get(f"/api/produtos/{p['id']}").get_json()["nome"], "Produto Teste")

    def test_validacoes(self):
        r = self.criar(codigo="", nome="", categoria="X", precoVenda="5", quantidade="1.5", estoqueMinimo="-1")
        self.assertEqual(r.status_code, 400)
        erros = r.get_json()["erros"]
        self.assertEqual(set(erros), {"codigo", "nome", "categoria", "precoVenda", "quantidade", "estoqueMinimo"})
        self.assertEqual(self.c.post("/api/produtos", data="x").status_code, 400)

    def test_codigo_duplicado(self):
        self.criar()
        r = self.criar()
        self.assertEqual(r.status_code, 400)
        self.assertIn("codigo", r.get_json()["erros"])

    def test_editar_e_registrar_movimentacao(self):
        pid = self.criar().get_json()["produto"]["id"]
        r = self.c.put(f"/api/produtos/{pid}", json={**PRODUTO, "nome": "Editado", "quantidade": 3})
        self.assertEqual(r.status_code, 200)
        corpo = r.get_json()
        self.assertEqual(corpo["produto"]["nome"], "Editado")
        self.assertEqual(corpo["alerta"]["nivel"], "baixo")
        conn = sqlite3.connect(self.banco)
        movs = conn.execute(
            "SELECT tipo, quantidade, saldo_posterior FROM movimentacoes_estoque WHERE produto_id=? ORDER BY id",
            (pid,)).fetchall()
        conn.close()
        self.assertEqual(movs, [("entrada", 8, 8), ("saida", 5, 3)])
        self.assertEqual(self.c.put("/api/produtos/9999", json=PRODUTO).status_code, 404)

    def test_excluir(self):
        pid = self.criar().get_json()["produto"]["id"]
        self.assertEqual(self.c.delete(f"/api/produtos/{pid}").status_code, 200)
        self.assertEqual(self.c.get(f"/api/produtos/{pid}").status_code, 404)
        self.assertEqual(self.c.delete(f"/api/produtos/{pid}").status_code, 404)

    def test_excluir_respeita_vendas(self):
        pid = self.criar().get_json()["produto"]["id"]
        conn = sqlite3.connect(self.banco)
        conn.execute("PRAGMA foreign_keys = ON")
        vid = conn.execute("INSERT INTO vendas (total) VALUES (20)").lastrowid
        conn.execute("INSERT INTO itens_venda (venda_id, produto_id, quantidade, preco_unitario, subtotal) "
                     "VALUES (?, ?, 1, 20, 20)", (vid, pid))
        conn.commit()
        conn.close()
        r = self.c.delete(f"/api/produtos/{pid}")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.c.get(f"/api/produtos/{pid}").status_code, 200)

    # ---------- Pesquisa e alertas ----------
    def test_pesquisa(self):
        self.criar()
        nomes = lambda q: [p["nome"] for p in self.c.get("/api/produtos" + q).get_json()]
        self.assertEqual(nomes("?busca=memoria"), ["Memória RAM 16GB DDR4"])  # sem acento
        self.assertEqual(nomes("?busca=tst-001"), ["Produto Teste"])
        self.assertEqual(nomes("?busca=fornecedor teste"), ["Produto Teste"])
        self.assertEqual(nomes("?categoria=Monitores"), ['Monitor 24" Full HD'])
        self.assertEqual(nomes("?status=zerado"), ["Memória RAM 16GB DDR4"])
        self.assertEqual(self.c.get("/api/produtos?status=xyz").status_code, 400)

    def test_alertas_estoque_baixo(self):
        alertas = self.c.get("/api/produtos/estoque-baixo").get_json()
        self.assertEqual([p["codigo"] for p in alertas], ["COM-002", "ARM-001"])
        r = self.criar(quantidade="2", estoqueMinimo="5")
        self.assertEqual(r.get_json()["alerta"]["nivel"], "baixo")
        self.assertEqual(len(self.c.get("/api/produtos/estoque-baixo").get_json()), 3)

    def test_dashboard_atualiza(self):
        antes = self.c.get("/api/dashboard").get_json()
        self.assertEqual(antes["estoque"]["skus"], 5)
        self.assertEqual(antes["estoque"]["zerado"], 1)
        self.assertEqual(len(antes["vendasMensais"]), 7)
        self.criar(quantidade="0")
        depois = self.c.get("/api/dashboard").get_json()
        self.assertEqual(depois["estoque"]["skus"], 6)
        self.assertEqual(depois["estoque"]["zerado"], 2)
        self.assertEqual(len(depois["alertas"]), 3)

    def test_restaurar_demo(self):
        self.criar()
        self.assertEqual(self.c.post("/api/produtos/restaurar-demo").status_code, 200)
        self.assertEqual(len(self.c.get("/api/produtos").get_json()), 5)

    # ---------- Páginas ----------
    def test_serve_front_e_protege_arquivos(self):
        for url in ["/", "/dashboard.html", "/produtos.html", "/css/style.css", "/js/pages/produtos.js"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()
        for url in ["/app.py", "/backend/db.py", "/database/estoque.db", "/../app.py", "/requirements.txt"]:
            self.assertEqual(self.c.get(url).status_code, 404, url)


if __name__ == "__main__":
    unittest.main()
