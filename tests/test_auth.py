"""Cadastro, login no servidor, sessão, permissões por perfil, usuários e configurações."""
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import create_app  # noqa: E402

NOVO = {"nome": "Bruno Lima", "usuario": "bruno", "email": "bruno@vertice.com", "senha": "segredo1",
        "confirmacao": "segredo1"}


class TestAutenticacao(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.banco = os.path.join(self.pasta, "teste.db")
        self.app = create_app({"DATABASE": self.banco, "TESTING": True})
        self.c = self.app.test_client()

    def tearDown(self):
        shutil.rmtree(self.pasta, ignore_errors=True)

    def entrar(self, cliente, ident, senha, perfil=None):
        return cliente.post("/api/auth/login", json={"identificador": ident, "senha": senha, "perfil": perfil})

    def gerente(self):
        c = self.app.test_client()
        self.assertEqual(self.entrar(c, "admin", "admin123", "gerente").status_code, 200)
        return c

    def funcionario(self):
        c = self.app.test_client()
        self.assertEqual(self.entrar(c, "funcionario", "func123", "usuario").status_code, 200)
        return c

    def test_api_exige_login(self):
        for url in ("/api/produtos", "/api/vendas", "/api/clientes", "/api/usuarios", "/api/dashboard"):
            self.assertEqual(self.c.get(url).status_code, 401, url)
        self.assertEqual(self.c.post("/api/produtos", json={}).status_code, 401)
        self.assertEqual(self.c.get("/api/saude").status_code, 200)
        self.assertEqual(self.c.get("/").status_code, 200)  # páginas continuam públicas

    def test_contas_demonstrativas_e_perfil(self):
        r = self.entrar(self.c, "admin@vertice.com", "admin123", "gerente")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["sessao"]["perfil"], "gerente")
        self.assertEqual(self.c.get("/api/auth/sessao").get_json()["sessao"]["usuario"], "admin")
        self.assertEqual(self.entrar(self.app.test_client(), "admin", "errada").status_code, 401)
        self.assertEqual(self.entrar(self.app.test_client(), "funcionario", "func123", "gerente").status_code, 403)
        r = self.entrar(self.app.test_client(), "funcionario", "func123", "usuario")
        self.assertEqual(r.get_json()["sessao"]["perfil"], "usuario")

    def test_logout_encerra_sessao(self):
        c = self.gerente()
        self.assertEqual(c.get("/api/produtos").status_code, 200)
        self.assertEqual(c.post("/api/auth/logout").status_code, 200)
        self.assertEqual(c.get("/api/produtos").status_code, 401)
        self.assertEqual(c.get("/api/auth/sessao").status_code, 401)

    def test_solicitar_cadastro_hash_duplicidade_e_aprovacao(self):
        r = self.c.post("/api/auth/cadastro", json=NOVO)
        self.assertEqual(r.status_code, 201, r.get_json())
        linha = sqlite3.connect(self.banco).execute(
            "SELECT senha_hash, perfil, ativo FROM usuarios WHERE usuario = 'bruno'").fetchone()
        self.assertNotIn("segredo1", linha[0])
        self.assertTrue(linha[0].startswith("pbkdf2:sha256"))
        self.assertEqual(linha[1:], ("usuario", 0))
        # duplicidade de usuário e e-mail (sem diferenciar maiúsculas)
        r = self.c.post("/api/auth/cadastro", json={**NOVO, "usuario": "BRUNO", "email": "BRUNO@vertice.com"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(set(r.get_json()["erros"]), {"usuario", "email"})
        r = self.c.post("/api/auth/cadastro", json={**NOVO, "usuario": "outro", "email": "o@v.com", "confirmacao": "x"})
        self.assertIn("confirmacao", r.get_json()["erros"])
        # pendente não entra; gerente aprova; então entra como funcionário
        self.assertEqual(self.entrar(self.app.test_client(), "bruno", "segredo1").status_code, 403)
        g = self.gerente()
        uid = next(u["id"] for u in g.get("/api/usuarios").get_json() if u["usuario"] == "bruno")
        self.assertEqual(g.post(f"/api/usuarios/{uid}/ativo", json={"ativo": True}).status_code, 200)
        r = self.entrar(self.app.test_client(), "bruno", "segredo1", "usuario")
        self.assertEqual(r.status_code, 200)

    def test_permissoes_do_funcionario_no_backend(self):
        f = self.funcionario()
        for url in ("/api/produtos", "/api/vendas", "/api/clientes", "/api/financeiro", "/api/documentos",
                    "/api/dashboard", "/api/movimentacoes"):
            self.assertEqual(f.get(url).status_code, 200, url)
        bloqueadas = [
            ("post", "/api/produtos"), ("put", "/api/produtos/1"), ("delete", "/api/produtos/1"),
            ("post", "/api/compras"), ("get", "/api/compras"), ("post", "/api/financeiro"),
            ("post", "/api/clientes"), ("get", "/api/fornecedores"), ("get", "/api/relatorios/vendas"),
            ("get", "/api/usuarios"), ("post", "/api/usuarios"), ("put", "/api/configuracoes"),
            ("post", "/api/produtos/restaurar-demo"),
        ]
        for metodo, url in bloqueadas:
            self.assertEqual(getattr(f, metodo)(url, json={}).status_code, 403, f"{metodo} {url}")
        # o funcionário vende, e a venda fica registrada em nome dele
        r = f.post("/api/vendas", json={"formaPagamento": "pix", "itens": [{"produtoId": 1, "quantidade": 1}]})
        self.assertEqual(r.status_code, 201, r.get_json())
        venda_id = r.get_json()["venda"]["id"]
        self.assertEqual(sqlite3.connect(self.banco).execute(
            "SELECT usuario_id FROM vendas WHERE id = ?", (venda_id,)).fetchone()[0], 2)
        self.assertEqual(f.post("/api/documentos", json={"tipo": "venda", "operacaoId": venda_id}).status_code, 201)
        self.assertEqual(f.post("/api/documentos", json={"tipo": "compra", "operacaoId": 1}).status_code, 403)
        # comprovante de compra: o gerente emite; o funcionário não lista nem abre
        g = self.gerente()
        r = g.post("/api/compras", json={"fornecedorId": 1, "itens": [{"produtoId": 1, "quantidade": 2, "custoUnitario": 10}]})
        doc = g.post("/api/documentos", json={"tipo": "compra", "operacaoId": r.get_json()["compra"]["id"]}).get_json()
        self.assertEqual(f.get(f"/api/documentos/{doc['documento']['id']}").status_code, 403)
        self.assertEqual({d["tipo"] for d in f.get("/api/documentos").get_json()}, {"venda"})
        self.assertEqual(f.get("/api/documentos/pendentes").get_json()["compras"], [])
        self.assertEqual(len(g.get("/api/documentos").get_json()), 2)

    def test_comprovante_vinculado_e_com_dados_da_empresa(self):
        g = self.gerente()
        cli = g.post("/api/clientes", json={"nome": "Maria Souza", "documento": "52998224725",
                                            "telefone": "11987654321"}).get_json()["registro"]
        g.put("/api/configuracoes", json={"empresa_nome": "Loja Exemplo", "empresa_cnpj": "11.222.333/0001-81"})
        v = g.post("/api/vendas", json={"clienteId": cli["id"], "formaPagamento": "pix",
                                        "itens": [{"produtoId": 1, "quantidade": 1}]}).get_json()["venda"]
        doc_id = g.post("/api/documentos", json={"tipo": "venda", "operacaoId": v["id"]}).get_json()["documento"]["id"]
        d = g.get(f"/api/documentos/{doc_id}").get_json()
        self.assertEqual(d["emitente"]["nome"], "Loja Exemplo")
        self.assertEqual(d["emitente"]["cnpj"], "11.222.333/0001-81")
        self.assertEqual(d["parteDados"]["nome"], "Maria Souza")
        self.assertEqual(d["operacao"]["id"], v["id"])
        self.assertEqual(d["aviso"], "Documento demonstrativo - sem validade fiscal")
        self.assertIn("sem validade fiscal", d["emitente"]["observacao"])

    def test_gerente_administra_usuarios(self):
        g = self.gerente()
        r = g.post("/api/usuarios", json={**NOVO, "perfil": "usuario", "cargo": "Vendedor"})
        self.assertEqual(r.status_code, 201, r.get_json())
        u = r.get_json()["usuario"]
        self.assertTrue(u["ativo"])
        r = g.put(f"/api/usuarios/{u['id']}", json={**NOVO, "nome": "Bruno Lima Souza", "senha": "", "perfil": "usuario"})
        self.assertEqual(r.get_json()["usuario"]["nome"], "Bruno Lima Souza")
        self.assertEqual(self.entrar(self.app.test_client(), "bruno", "segredo1").status_code, 200)  # senha mantida
        g.put(f"/api/usuarios/{u['id']}", json={**NOVO, "senha": "novaSenha", "confirmacao": "novaSenha"})
        self.assertEqual(self.entrar(self.app.test_client(), "bruno", "novaSenha").status_code, 200)
        # desativar encerra o acesso, inclusive de quem já está logado
        logado = self.app.test_client()
        self.entrar(logado, "bruno", "novaSenha")
        self.assertEqual(g.post(f"/api/usuarios/{u['id']}/ativo", json={"ativo": False}).status_code, 200)
        self.assertEqual(logado.get("/api/produtos").status_code, 401)
        self.assertEqual(self.entrar(self.app.test_client(), "bruno", "novaSenha").status_code, 403)
        # proteções: não se desativa nem se rebaixa; sempre há um gerente ativo
        self.assertEqual(g.post("/api/usuarios/1/ativo", json={"ativo": False}).status_code, 400)
        r = g.put("/api/usuarios/1", json={"nome": "Ana Ribeiro", "usuario": "admin", "email": "admin@vertice.com",
                                            "perfil": "usuario"})
        self.assertEqual(r.status_code, 400)

    def test_configuracoes_persistem_e_sessao_sobrevive_ao_reinicio(self):
        g = self.gerente()
        self.assertEqual(g.get("/api/configuracoes").get_json()["empresa_nome"], "Vértice ERP")
        r = g.put("/api/configuracoes", json={"empresa_nome": "Loja Exemplo", "empresa_cnpj": "11.222.333/0001-81",
                                              "empresa_email": "contato@loja.com"})
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertEqual(g.put("/api/configuracoes", json={"empresa_nome": ""}).status_code, 400)
        g.post("/api/auth/cadastro", json=NOVO)
        # reinício do servidor: mesmos dados e o cookie de sessão continua válido
        app2 = create_app({"DATABASE": self.banco})
        c2 = app2.test_client()
        self.assertEqual(c2.get("/api/configuracoes").status_code, 401)
        self.assertEqual(self.entrar(c2, "admin", "admin123").status_code, 200)
        self.assertEqual(c2.get("/api/configuracoes").get_json()["empresa_nome"], "Loja Exemplo")
        self.assertIn("bruno", [u["usuario"] for u in c2.get("/api/usuarios").get_json()])
        self.assertNotIn("_secret_key", c2.get("/api/configuracoes").get_json())
        self.assertEqual(app2.secret_key, self.app.secret_key)


if __name__ == "__main__":
    unittest.main()
