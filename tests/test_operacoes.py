"""Testes de vendas, compras, movimentações e fluxo de caixa (banco temporário).

Executar:  .venv/bin/python -m unittest discover -s tests -v
"""
import os
import tempfile
import unittest

from backend import create_app

H = {"X-Usuario-Id": "1"}


class OperacoesTest(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.banco = os.path.join(self.pasta.name, "teste.db")
        self.c = create_app({"LOGIN_OBRIGATORIO": False, "DATABASE": self.banco, "TESTING": True}).test_client()
        # Produtos semeados: id 1 Teclado (42, R$ 329,90), id 3 SSD (3), id 4 Cabo HDMI (160, R$ 34,90)

    def tearDown(self):
        self.pasta.cleanup()

    def estoque(self, pid):
        return self.c.get(f"/api/produtos/{pid}").get_json()["quantidade"]

    def caixa(self):
        return self.c.get("/api/financeiro").get_json()

    def vender(self, itens, **extra):
        return self.c.post("/api/vendas", json={"itens": itens, "formaPagamento": "pix", **extra}, headers=H)

    # ---------- Vendas ----------
    def test_venda_com_estoque_suficiente(self):
        r = self.vender([{"produtoId": 1, "quantidade": 2}, {"produtoId": 4, "quantidade": 5}], cliente="Maria")
        self.assertEqual(r.status_code, 201, r.get_json())
        self.assertEqual(r.get_json()["venda"]["total"], round(2 * 329.9 + 5 * 34.9, 2))
        self.assertEqual(self.estoque(1), 40)
        self.assertEqual(self.estoque(4), 155)

        movs = self.c.get("/api/movimentacoes?origem=venda").get_json()["movimentacoes"]
        self.assertEqual(sorted((m["produtoId"], m["tipo"], m["quantidade"]) for m in movs),
                         [(1, "saida", 2), (4, "saida", 5)])
        self.assertTrue(all(m["origemDescricao"] == "Venda #1" for m in movs))

        fin = self.caixa()
        self.assertEqual(fin["lancamentos"][0]["tipo"], "receita")
        self.assertEqual(fin["lancamentos"][0]["vendaId"], 1)
        self.assertEqual(fin["resumo"]["entradas"], 834.3)

        hist = self.c.get("/api/vendas").get_json()
        self.assertEqual(hist["vendas"][0]["cliente"], "Maria")
        self.assertEqual(len(hist["vendas"][0]["itens"]), 2)
        self.assertEqual(hist["resumo"]["mesQtd"], 1)

    def test_venda_com_estoque_insuficiente_nao_grava_nada(self):
        r = self.vender([{"produtoId": 1, "quantidade": 1}, {"produtoId": 3, "quantidade": 4}])
        self.assertEqual(r.status_code, 409)
        self.assertIn("Estoque insuficiente", r.get_json()["mensagem"])
        self.assertEqual(self.estoque(1), 42)  # nada foi baixado (transação desfeita)
        self.assertEqual(self.estoque(3), 3)
        self.assertEqual(self.c.get("/api/vendas").get_json()["vendas"], [])
        self.assertEqual(self.caixa()["lancamentos"], [])

    def test_venda_mesmo_produto_repetido_soma_quantidade(self):
        r = self.vender([{"produtoId": 3, "quantidade": 2}, {"produtoId": 3, "quantidade": 2}])
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.vender([{"produtoId": 3, "quantidade": 3}]).status_code, 201)
        self.assertEqual(self.estoque(3), 0)

    def test_venda_validacoes(self):
        self.assertEqual(self.vender([]).status_code, 400)
        self.assertEqual(self.vender([{"produtoId": 1, "quantidade": 0}]).status_code, 400)
        self.assertEqual(self.vender([{"produtoId": 1, "quantidade": 1.5}]).status_code, 400)
        self.assertEqual(self.vender([{"produtoId": 999, "quantidade": 1}]).status_code, 404)
        self.assertEqual(self.vender([{"produtoId": 1, "quantidade": 1}], formaPagamento="cheque").status_code, 400)

    def test_produto_vendido_nao_pode_ser_excluido(self):
        self.vender([{"produtoId": 1, "quantidade": 1}])
        self.assertEqual(self.c.delete("/api/produtos/1").status_code, 409)

    # ---------- Compras ----------
    def test_compra_aumenta_estoque_e_gera_saida(self):
        r = self.c.post("/api/compras", headers=H, json={
            "fornecedor": "Distribuidora Nova", "numeroNota": "NF-55",
            "itens": [{"produtoId": 3, "quantidade": 20, "custoUnitario": "300,50"},
                      {"produtoId": 5, "quantidade": 10, "custoUnitario": 180}],
        })
        self.assertEqual(r.status_code, 201, r.get_json())
        self.assertEqual(r.get_json()["compra"]["total"], 20 * 300.5 + 10 * 180)
        self.assertEqual(self.estoque(3), 23)
        self.assertEqual(self.estoque(5), 10)

        movs = self.c.get("/api/movimentacoes?origem=compra&tipo=entrada").get_json()["movimentacoes"]
        self.assertEqual(len(movs), 2)
        self.assertTrue(all(m["origemDescricao"] == "Compra #1" for m in movs))

        fin = self.caixa()
        self.assertEqual(fin["lancamentos"][0]["tipo"], "despesa")
        self.assertEqual(fin["resumo"]["saidas"], 7810.0)
        self.assertIn("Distribuidora Nova", [f["nome"] for f in self.c.get("/api/fornecedores").get_json()])
        self.assertEqual(self.c.get("/api/compras").get_json()["compras"][0]["numeroNota"], "NF-55")

    def test_compra_validacoes(self):
        ok_item = [{"produtoId": 1, "quantidade": 1, "custoUnitario": 10}]
        self.assertEqual(self.c.post("/api/compras", json={"itens": ok_item}).status_code, 400)  # sem fornecedor
        self.assertEqual(self.c.post("/api/compras", json={"fornecedor": "X", "itens": []}).status_code, 400)
        r = self.c.post("/api/compras", json={"fornecedor": "X", "itens": [{"produtoId": 1, "quantidade": 1, "custoUnitario": -1}]})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.estoque(1), 42)

    # ---------- Fluxo de caixa ----------
    def test_saldo_e_lancamento_manual(self):
        self.vender([{"produtoId": 4, "quantidade": 10}])  # +349,00
        self.c.post("/api/compras", json={"fornecedor": "ConectaBR",
                                          "itens": [{"produtoId": 4, "quantidade": 10, "custoUnitario": 12.5}]})  # −125,00
        r = self.c.post("/api/financeiro", headers=H,
                        json={"tipo": "despesa", "descricao": "Energia", "valor": "100,00", "data": "2026-11-02"})
        self.assertEqual(r.status_code, 201)
        r = self.c.post("/api/financeiro", json={"tipo": "receita", "descricao": "Aporte", "valor": 1000})
        self.assertEqual(r.status_code, 201)
        resumo = self.caixa()["resumo"]
        self.assertEqual(resumo["entradas"], 1349.0)
        self.assertEqual(resumo["saidas"], 225.0)
        self.assertEqual(resumo["saldo"], 1124.0)
        self.assertEqual(len(self.c.get("/api/financeiro?tipo=despesa").get_json()["lancamentos"]), 2)
        self.assertEqual(self.c.get("/api/financeiro?busca=energia").get_json()["lancamentos"][0]["origem"], "manual")

        r = self.c.post("/api/financeiro", json={"tipo": "x", "descricao": "", "valor": 0, "data": "31/02"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.get_json()["erros"]), {"tipo", "descricao", "valor", "data"})

    def test_dashboard_reflete_vendas(self):
        self.vender([{"produtoId": 1, "quantidade": 1}])
        d = self.c.get("/api/dashboard").get_json()
        self.assertEqual(d["vendasMes"]["total"], 329.9)
        self.assertEqual(d["vendasMes"]["pedidos"], 1)
        self.assertEqual(d["vendasMensais"][-1]["valor"], 329.9)
        self.assertEqual(d["movimentacoes"][0]["motivo"], "Venda #1")

    def test_persistencia_apos_reinicio(self):
        self.vender([{"produtoId": 1, "quantidade": 3}])
        self.c.post("/api/compras", json={"fornecedor": "F", "itens": [{"produtoId": 1, "quantidade": 7, "custoUnitario": 1}]})
        c2 = create_app({"LOGIN_OBRIGATORIO": False, "DATABASE": self.banco}).test_client()  # simula reinício do servidor
        self.assertEqual(c2.get("/api/produtos/1").get_json()["quantidade"], 46)
        self.assertEqual(len(c2.get("/api/vendas").get_json()["vendas"]), 1)
        self.assertEqual(len(c2.get("/api/compras").get_json()["compras"]), 1)
        self.assertEqual(c2.get("/api/financeiro").get_json()["resumo"]["saldo"], round(3 * 329.9 - 7, 2))

    def test_paginas_novas(self):
        for url in ["/vendas.html", "/compras.html", "/movimentacoes.html", "/caixa.html",
                    "/js/pages/vendas.js", "/js/pages/compras.js", "/js/pages/movimentacoes.js",
                    "/js/pages/caixa.js", "/js/services/api.js"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()


if __name__ == "__main__":
    unittest.main()
