"""Testes de clientes, fornecedores, comprovantes demonstrativos e relatórios (banco temporário).

Executar:  .venv/bin/python -m unittest discover -s tests -v
"""
import os
import sqlite3
import tempfile
import unittest

from backend import create_app

H = {"X-Usuario-Id": "1"}
CLIENTE = {"nome": "Maria Souza", "documento": "123.456.789-09", "telefone": "(11) 98765-4321",
           "email": "maria@exemplo.com", "endereco": "Rua A, 10 - São Paulo/SP"}
FORNECEDOR = {"nome": "Distribuidora Alfa Ltda", "documento": "12.345.678/0001-90", "telefone": "1133334444",
              "email": "contato@alfa.com", "endereco": "Av. B, 200"}


class CadastrosTest(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.banco = os.path.join(self.pasta.name, "teste.db")
        self.c = create_app({"LOGIN_OBRIGATORIO": False, "DATABASE": self.banco, "TESTING": True}).test_client()

    def tearDown(self):
        self.pasta.cleanup()

    def novo(self, entidade, dados):
        r = self.c.post(f"/api/{entidade}", json=dados, headers=H)
        self.assertEqual(r.status_code, 201, r.get_json())
        return r.get_json()["registro"]

    # ---------- Clientes ----------
    def test_cliente_crud_e_pesquisa(self):
        cli = self.novo("clientes", CLIENTE)
        self.assertEqual(cli["documento"], "12345678909")
        self.assertEqual(cli["documentoFormatado"], "123.456.789-09")
        self.assertEqual(cli["telefone"], "(11) 98765-4321")

        r = self.c.put(f"/api/clientes/{cli['id']}", json={**CLIENTE, "nome": "Maria S. Lima", "email": ""})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["registro"]["nome"], "Maria S. Lima")
        self.assertEqual(r.get_json()["registro"]["email"], "")

        self.novo("clientes", {**CLIENTE, "nome": "João Pereira", "documento": "98765432100", "telefone": "21912345678"})
        nomes = lambda q: [x["nome"] for x in self.c.get("/api/clientes?busca=" + q).get_json()]
        self.assertEqual(nomes("joao"), ["João Pereira"])          # sem acento
        self.assertEqual(nomes("987.654"), ["João Pereira"])        # por documento formatado
        self.assertEqual(len(nomes("")), 2)

        self.assertEqual(self.c.delete(f"/api/clientes/{cli['id']}").status_code, 200)
        self.assertEqual(self.c.get(f"/api/clientes/{cli['id']}").status_code, 404)

    def test_cliente_validacoes_e_documento_duplicado(self):
        r = self.c.post("/api/clientes", json={"nome": "", "documento": "123", "telefone": "", "email": "x@"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.get_json()["erros"]), {"nome", "documento", "telefone", "email"})
        self.assertIn("documento", self.c.post("/api/clientes", json={**CLIENTE, "documento": "11111111111"}).get_json()["erros"])

        self.novo("clientes", CLIENTE)
        r = self.c.post("/api/clientes", json={**CLIENTE, "nome": "Outra", "documento": "12345678909"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("Já existe", r.get_json()["erros"]["documento"])

    def test_cliente_com_venda_nao_pode_ser_excluido(self):
        cli = self.novo("clientes", CLIENTE)
        r = self.c.post("/api/vendas", json={"clienteId": cli["id"], "itens": [{"produtoId": 1, "quantidade": 1}]})
        self.assertEqual(r.status_code, 201)
        hist = self.c.get("/api/vendas").get_json()["vendas"][0]
        self.assertEqual((hist["clienteId"], hist["cliente"]), (cli["id"], "Maria Souza"))
        self.assertIn("Maria Souza", self.c.get("/api/financeiro").get_json()["lancamentos"][0]["descricao"])

        r = self.c.delete(f"/api/clientes/{cli['id']}")
        self.assertEqual(r.status_code, 409)
        self.assertIn("1 venda(s)", r.get_json()["mensagem"])
        self.assertEqual(self.c.post("/api/vendas", json={"clienteId": 999, "itens": [{"produtoId": 1, "quantidade": 1}]}).status_code, 400)

    # ---------- Fornecedores ----------
    def test_fornecedor_crud_e_vinculos(self):
        forn = self.novo("fornecedores", FORNECEDOR)
        self.assertEqual(forn["documentoFormatado"], "12.345.678/0001-90")
        self.assertEqual(self.c.post("/api/fornecedores", json={**FORNECEDOR, "documento": "98765432000110"}).status_code, 400)  # nome repetido

        r = self.c.post("/api/compras", json={"fornecedorId": forn["id"],
                                              "itens": [{"produtoId": 3, "quantidade": 4, "custoUnitario": 300}]})
        self.assertEqual(r.status_code, 201)
        compra = self.c.get("/api/compras").get_json()["compras"][0]
        self.assertEqual((compra["fornecedorId"], compra["fornecedor"]), (forn["id"], "Distribuidora Alfa Ltda"))
        self.assertEqual(self.c.delete(f"/api/fornecedores/{forn['id']}").status_code, 409)

        # Fornecedor vinculado a produto também não pode ser excluído
        seed = [f for f in self.c.get("/api/fornecedores").get_json() if f["nome"] == "ConectaBR"][0]
        self.assertFalse(seed["podeExcluir"])
        self.assertEqual(self.c.delete(f"/api/fornecedores/{seed['id']}").status_code, 409)

        livre = self.novo("fornecedores", {**FORNECEDOR, "nome": "Sem Vínculo SA", "documento": "11222333000181"})
        self.assertEqual(self.c.delete(f"/api/fornecedores/{livre['id']}").status_code, 200)
        self.assertEqual(self.c.post("/api/compras", json={"fornecedorId": 999, "itens": [{"produtoId": 1, "quantidade": 1, "custoUnitario": 1}]}).status_code, 400)

    def test_migracao_banco_antigo_sem_endereco(self):
        caminho = os.path.join(self.pasta.name, "antigo.db")
        conn = sqlite3.connect(caminho)
        conn.execute("CREATE TABLE fornecedores (id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT NOT NULL UNIQUE COLLATE NOCASE, "
                     "cnpj TEXT UNIQUE, email TEXT, telefone TEXT, criado_em TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
        conn.execute("INSERT INTO fornecedores (nome) VALUES ('Antigo Ltda')")
        conn.commit()
        conn.close()
        c = create_app({"LOGIN_OBRIGATORIO": False, "DATABASE": caminho}).test_client()
        nomes = [f["nome"] for f in c.get("/api/fornecedores").get_json()]
        self.assertIn("Antigo Ltda", nomes)  # dado existente preservado
        antigo = [f for f in c.get("/api/fornecedores").get_json() if f["nome"] == "Antigo Ltda"][0]
        r = c.put(f"/api/fornecedores/{antigo['id']}", json={**FORNECEDOR, "nome": "Antigo Ltda"})
        self.assertEqual(r.get_json()["registro"]["endereco"], "Av. B, 200")

    # ---------- Comprovantes ----------
    def test_comprovantes_demonstrativos(self):
        cli = self.novo("clientes", CLIENTE)
        venda = self.c.post("/api/vendas", json={"clienteId": cli["id"], "formaPagamento": "pix",
                                                 "itens": [{"produtoId": 1, "quantidade": 2}]}).get_json()["venda"]
        compra = self.c.post("/api/compras", json={"fornecedor": "ConectaBR", "numeroNota": "NF-9",
                                                   "itens": [{"produtoId": 4, "quantidade": 5, "custoUnitario": 12.5}]}).get_json()["compra"]
        pend = self.c.get("/api/documentos/pendentes").get_json()
        self.assertEqual(([v["id"] for v in pend["vendas"]], [c["id"] for c in pend["compras"]]), ([venda["id"]], [compra["id"]]))

        r = self.c.post("/api/documentos", json={"tipo": "venda", "operacaoId": venda["id"]}, headers=H)
        self.assertEqual(r.status_code, 201)
        doc_id = r.get_json()["documento"]["id"]
        again = self.c.post("/api/documentos", json={"tipo": "venda", "operacaoId": venda["id"]})
        self.assertEqual((again.status_code, again.get_json()["documento"]["id"]), (200, doc_id))  # não duplica

        doc = self.c.get(f"/api/documentos/{doc_id}").get_json()
        self.assertEqual(doc["aviso"], "Documento demonstrativo - sem validade fiscal")
        self.assertEqual(doc["parteDados"]["nome"], "Maria Souza")
        self.assertEqual(doc["parteDados"]["documento"], "123.456.789-09")
        self.assertEqual(doc["itens"][0]["quantidade"], 2)
        self.assertEqual(doc["operacao"]["total"], venda["total"])
        self.assertEqual(doc["operacao"]["pagamento"], "Pix")
        self.assertEqual(self.c.get("/api/vendas").get_json()["vendas"][0]["documentoId"], doc_id)

        r = self.c.post("/api/documentos", json={"tipo": "compra", "operacaoId": compra["id"]})
        doc_c = self.c.get(f"/api/documentos/{r.get_json()['documento']['id']}").get_json()
        self.assertEqual((doc_c["parteRotulo"], doc_c["parteDados"]["nome"], doc_c["operacao"]["numeroNota"]),
                         ("Fornecedor", "ConectaBR", "NF-9"))
        self.assertEqual(len(self.c.get("/api/documentos").get_json()), 2)
        self.assertEqual(len(self.c.get("/api/documentos?tipo=compra").get_json()), 1)
        self.assertEqual(self.c.post("/api/documentos", json={"tipo": "venda", "operacaoId": 999}).status_code, 404)
        self.assertEqual(self.c.get("/api/documentos/999").status_code, 404)

    # ---------- Relatórios ----------
    def test_relatorios_com_dados_reais_e_periodo(self):
        self.c.post("/api/vendas", json={"itens": [{"produtoId": 4, "quantidade": 10}]})                     # +349,00
        self.c.post("/api/compras", json={"fornecedor": "ConectaBR", "itens": [{"produtoId": 4, "quantidade": 4, "custoUnitario": 12.5}]})  # −50
        conn = sqlite3.connect(self.banco)  # uma venda antiga, fora do período filtrado
        conn.execute("INSERT INTO vendas (data, total) VALUES ('2025-01-15 10:00:00', 99)")
        conn.commit()
        conn.close()

        rel = lambda t, q="": self.c.get(f"/api/relatorios/{t}{q}").get_json()
        self.assertEqual(rel("produtos")["resumo"][0]["valor"], 5)
        self.assertEqual([l["codigo"] for l in rel("estoque-baixo")["linhas"]], ["COM-002", "ARM-001"])
        self.assertEqual(len(rel("vendas")["linhas"]), 2)
        filtrado = rel("vendas", "?inicio=2026-01-01")
        self.assertEqual(len(filtrado["linhas"]), 1)
        self.assertEqual(filtrado["resumo"][2]["valor"], 349.0)
        self.assertEqual(len(rel("vendas", "?fim=2025-12-31")["linhas"]), 1)
        self.assertEqual(rel("compras")["resumo"][2]["valor"], 50.0)
        self.assertEqual(rel("movimentacoes")["resumo"][1]["valor"], 4 + 219)  # entradas: compra + saldos iniciais
        fin = rel("financeiro")
        self.assertEqual([r["valor"] for r in fin["resumo"]], [349.0, 50.0, 299.0])
        self.assertEqual(self.c.get("/api/relatorios/vendas?inicio=2026-13-01").status_code, 400)
        self.assertEqual(self.c.get("/api/relatorios/inexistente").status_code, 404)

    def test_paginas_novas(self):
        for url in ["/clientes.html", "/fornecedores.html", "/notas.html", "/relatorios.html", "/comprovante.html",
                    "/js/pages/pessoas.js", "/js/pages/notas.js", "/js/pages/relatorios.js", "/js/pages/comprovante.js"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 200, url)
            r.close()


if __name__ == "__main__":
    unittest.main()
