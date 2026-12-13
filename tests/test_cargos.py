"""Promoção e rebaixamento de cargo (perfil) de usuários: persistência no SQLite e permissões.

Executar:  .venv/bin/python -m unittest discover -s tests -v
"""
import os
import shutil
import sqlite3
import tempfile
import unittest

from backend import create_app


class CargosTest(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.banco = os.path.join(self.pasta, "teste.db")
        self.app = create_app({"DATABASE": self.banco, "TESTING": True})

    def tearDown(self):
        shutil.rmtree(self.pasta, ignore_errors=True)

    def entrar(self, ident, senha, perfil):
        c = self.app.test_client()
        r = c.post("/api/auth/login", json={"identificador": ident, "senha": senha, "perfil": perfil})
        return c, r

    def gerente(self):
        c, r = self.entrar("admin", "admin123", "gerente")
        self.assertEqual(r.status_code, 200)
        return c

    def linha(self, usuario):
        return sqlite3.connect(self.banco).execute(
            "SELECT perfil, cargo, ativo FROM usuarios WHERE usuario = ?", (usuario,)).fetchone()

    def solicitar_e_aprovar(self, g):
        """Fluxo real: solicitação pública de cadastro -> gerente aprova."""
        r = self.app.test_client().post("/api/auth/cadastro", json={
            "nome": "Maria Souza", "usuario": "maria", "email": "maria@t.com", "senha": "maria123",
            "confirmacao": "maria123"})
        self.assertEqual(r.status_code, 201)
        uid = sqlite3.connect(self.banco).execute("SELECT id FROM usuarios WHERE usuario = 'maria'").fetchone()[0]
        self.assertEqual(g.post(f"/api/usuarios/{uid}/ativo", json={"ativo": True}).status_code, 200)
        return uid

    def editar(self, g, uid, perfil, cargo):
        """Envia exatamente o que a tela de usuários envia ao salvar o modal."""
        u = next(x for x in g.get("/api/usuarios").get_json() if x["id"] == uid)
        return g.put(f"/api/usuarios/{uid}", json={"nome": u["nome"], "usuario": u["usuario"], "email": u["email"],
                                                    "perfil": perfil, "cargo": cargo, "senha": "", "confirmacao": ""})

    def test_promocao_apos_aprovacao(self):
        g = self.gerente()
        uid = self.solicitar_e_aprovar(g)
        u = next(x for x in g.get("/api/usuarios").get_json() if x["id"] == uid)
        self.assertEqual((u["perfil"], u["cargo"], u["funcao"]), ("usuario", "Funcionário", ""))
        # funcionário: sem acesso a compras
        f, _ = self.entrar("maria", "maria123", "usuario")
        self.assertEqual(f.get("/api/compras").status_code, 403)

        r = self.editar(g, uid, "gerente", u["funcao"])
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertIn("agora é Gerente", r.get_json()["mensagem"])
        # persistido no banco (perfil e descrição coerentes)
        self.assertEqual(self.linha("maria"), ("gerente", "Gerente", 1))
        # listagem mostra o cargo novo
        u = next(x for x in g.get("/api/usuarios").get_json() if x["id"] == uid)
        self.assertEqual((u["perfil"], u["perfilRotulo"], u["cargo"]), ("gerente", "Gerente", "Gerente"))
        # a sessão já aberta passa a ter as permissões novas (o servidor lê o perfil a cada requisição)
        self.assertEqual(f.get("/api/compras").status_code, 200)
        # sair e entrar de novo: só entra como gerente
        f.post("/api/auth/logout")
        self.assertEqual(self.entrar("maria", "maria123", "usuario")[1].status_code, 403)
        c, r = self.entrar("maria", "maria123", "gerente")
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.get_json()["sessao"]["perfil"], r.get_json()["sessao"]["cargo"]), ("gerente", "Gerente"))
        self.assertEqual(c.get("/api/usuarios").status_code, 200)
        self.assertEqual(c.post("/api/compras", json={"fornecedor": "X", "itens": [
            {"produtoId": 1, "quantidade": 1, "custoUnitario": 1}]}).status_code, 201)

    def test_rebaixamento(self):
        g = self.gerente()
        uid = self.solicitar_e_aprovar(g)
        self.assertEqual(self.editar(g, uid, "gerente", "").status_code, 200)
        m, _ = self.entrar("maria", "maria123", "gerente")
        self.assertEqual(m.get("/api/usuarios").status_code, 200)

        r = self.editar(g, uid, "usuario", "")
        self.assertEqual(r.status_code, 200, r.get_json())
        self.assertIn("agora é Funcionário", r.get_json()["mensagem"])
        self.assertEqual(self.linha("maria"), ("usuario", "Funcionário", 1))
        # a sessão aberta perde o acesso de gerente na hora
        self.assertEqual(m.get("/api/usuarios").status_code, 403)
        self.assertEqual(m.get("/api/produtos").status_code, 200)
        m.post("/api/auth/logout")
        self.assertEqual(self.entrar("maria", "maria123", "gerente")[1].status_code, 403)
        c, r = self.entrar("maria", "maria123", "usuario")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(c.get("/api/compras").status_code, 403)

    def test_cargo_generico_digitado_segue_o_perfil(self):
        """Causa do bug: "GERENTE" digitado no campo de texto não dava permissão e ficava contraditório."""
        g = self.gerente()
        uid = self.solicitar_e_aprovar(g)
        self.assertEqual(self.editar(g, uid, "usuario", "GERENTE").status_code, 200)
        self.assertEqual(self.linha("maria"), ("usuario", "Funcionário", 1))
        u = next(x for x in g.get("/api/usuarios").get_json() if x["id"] == uid)
        self.assertEqual(u["cargo"], "Funcionário")
        # descrição personalizada é mantida nos dois sentidos
        self.assertEqual(self.editar(g, uid, "gerente", "Supervisora de Loja").status_code, 200)
        self.assertEqual(self.linha("maria"), ("gerente", "Supervisora de Loja", 1))
        self.assertEqual(self.editar(g, uid, "usuario", "Supervisora de Loja").status_code, 200)
        self.assertEqual(self.linha("maria"), ("usuario", "Supervisora de Loja", 1))

    def test_dado_antigo_inconsistente_e_exibido_pelo_perfil(self):
        conn = sqlite3.connect(self.banco)
        conn.execute("UPDATE usuarios SET cargo = 'GERENTE' WHERE usuario = 'funcionario'")
        conn.commit()
        g = self.gerente()
        u = next(x for x in g.get("/api/usuarios").get_json() if x["usuario"] == "funcionario")
        self.assertEqual((u["perfilRotulo"], u["cargo"], u["funcao"]), ("Funcionário", "Funcionário", ""))
        _c, r = self.entrar("funcionario", "func123", "usuario")
        self.assertEqual(r.get_json()["sessao"]["cargo"], "Funcionário")

    def test_somente_gerente_altera_cargo(self):
        f, _ = self.entrar("funcionario", "func123", "usuario")
        r = f.put("/api/usuarios/2", json={"nome": "Carlos Mendes", "usuario": "funcionario",
                                            "email": "funcionario@vertice.com", "perfil": "gerente"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.linha("funcionario")[0], "usuario")
        anon = self.app.test_client()
        self.assertEqual(anon.put("/api/usuarios/2", json={"perfil": "gerente"}).status_code, 401)
        self.assertEqual(self.linha("funcionario")[0], "usuario")

    def test_nunca_fica_sem_gerente_ativo(self):
        g = self.gerente()
        # o próprio gerente não se rebaixa
        r = self.editar(g, 1, "usuario", "")
        self.assertEqual(r.status_code, 400)
        self.assertIn("próprio cargo", r.get_json()["mensagem"])
        # com dois gerentes, um rebaixa o outro; o último que restar não pode ser rebaixado nem desativado
        uid = self.solicitar_e_aprovar(g)
        self.editar(g, uid, "gerente", "")
        m, _ = self.entrar("maria", "maria123", "gerente")
        self.assertEqual(self.editar(m, 1, "usuario", "").status_code, 200)  # admin rebaixado por maria
        self.assertEqual(self.linha("admin")[0], "usuario")
        a, _ = self.entrar("admin", "admin123", "usuario")
        r = self.editar(m, uid, "usuario", "")
        self.assertEqual(r.status_code, 400)  # maria é a última gerente ativa (e é ela mesma)
        r = a.put(f"/api/usuarios/{uid}", json={"perfil": "usuario"})
        self.assertEqual(r.status_code, 403)  # admin, agora funcionário, não pode mais alterar cargos
        self.assertEqual(m.post(f"/api/usuarios/{uid}/ativo", json={"ativo": False}).status_code, 400)
        n = sqlite3.connect(self.banco).execute(
            "SELECT COUNT(*) FROM usuarios WHERE perfil = 'gerente' AND ativo = 1").fetchone()[0]
        self.assertEqual(n, 1)

    def test_ultimo_gerente_ativo_nao_e_rebaixado_por_outro(self):
        g = self.gerente()
        uid = self.solicitar_e_aprovar(g)
        self.editar(g, uid, "gerente", "")
        m, _ = self.entrar("maria", "maria123", "gerente")
        # admin desativa a si mesmo? não pode; maria desativa o admin -> maria é a única gerente ativa
        self.assertEqual(m.post("/api/usuarios/1/ativo", json={"ativo": False}).status_code, 200)
        # outro gerente inativo existe, mas ainda assim maria não pode ser rebaixada por ninguém
        r = self.editar(m, uid, "usuario", "")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(self.linha("maria")[0], "gerente")

    def test_cargo_invalido(self):
        g = self.gerente()
        r = g.put("/api/usuarios/2", json={"nome": "Carlos Mendes", "usuario": "funcionario",
                                            "email": "funcionario@vertice.com", "perfil": "admin"})
        self.assertEqual(r.status_code, 400)
        self.assertIn("perfil", r.get_json()["erros"])
        self.assertIn("Cargo inválido", r.get_json()["mensagem"])
        self.assertEqual(self.linha("funcionario")[0], "usuario")

    def test_senha_nao_e_alterada_ao_mudar_cargo(self):
        g = self.gerente()
        antes = sqlite3.connect(self.banco).execute("SELECT senha_hash FROM usuarios WHERE id = 2").fetchone()
        self.assertEqual(self.editar(g, 2, "gerente", "Operador de Estoque").status_code, 200)
        depois = sqlite3.connect(self.banco).execute("SELECT senha_hash FROM usuarios WHERE id = 2").fetchone()
        self.assertEqual(antes, depois)
        self.assertEqual(self.linha("funcionario"), ("gerente", "Operador de Estoque", 1))


if __name__ == "__main__":
    unittest.main()
