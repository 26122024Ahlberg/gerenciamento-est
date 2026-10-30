/**
 * Serviço de autenticação (camada separada da interface).
 *
 * Hoje: autenticação simulada contra CONTAS_DEMO.
 * Futuro: trocar o corpo de `buscarConta` / `login` por uma chamada à API
 * (ex.: fetch('/api/auth/login')) sem alterar as telas.
 *
 * Regra importante: o perfil escolhido na tela inicial NÃO concede permissão.
 * Ele só indica qual tipo de conta se espera. Quem define o perfil da sessão
 * é sempre a conta autenticada.
 */
(function () {
  const CHAVE_SESSAO = 'vertice.sessao';
  const PERFIS = {
    gerente: { id: 'gerente', nome: 'Gerente', descricao: 'Administrador' },
    usuario: { id: 'usuario', nome: 'Usuário', descricao: 'Funcionário' },
  };

  const esperar = (ms) => new Promise((r) => setTimeout(r, ms));

  // Ponto de integração com o banco de dados.
  async function buscarConta(identificador) {
    const id = identificador.trim().toLowerCase();
    return window.CONTAS_DEMO.find(
      (c) => c.email.toLowerCase() === id || c.usuario.toLowerCase() === id
    );
  }

  /**
   * @returns {Promise<{ok: true, sessao: object} | {ok: false, campo?: string, mensagem: string}>}
   */
  async function login({ identificador, senha, perfilEsperado, lembrar }) {
    await esperar(700); // simula latência de rede

    if (!PERFIS[perfilEsperado]) {
      return { ok: false, mensagem: 'Perfil de acesso inválido.' };
    }

    const conta = await buscarConta(identificador);
    if (!conta || conta.senha !== senha) {
      return { ok: false, mensagem: 'E-mail/usuário ou senha incorretos.' };
    }

    if (conta.perfil !== perfilEsperado) {
      return {
        ok: false,
        mensagem: `Esta conta não possui acesso de ${PERFIS[perfilEsperado].nome}. Volte e selecione o perfil correto.`,
      };
    }

    const sessao = {
      id: conta.id,
      nome: conta.nome,
      email: conta.email,
      cargo: conta.cargo,
      perfil: conta.perfil, // vem da conta, não da tela
      iniciadaEm: Date.now(),
    };

    // "Lembrar acesso": localStorage persiste; sessionStorage some ao fechar a aba.
    limparSessao();
    (lembrar ? localStorage : sessionStorage).setItem(CHAVE_SESSAO, JSON.stringify(sessao));
    return { ok: true, sessao };
  }

  function obterSessao() {
    try {
      const bruto = sessionStorage.getItem(CHAVE_SESSAO) || localStorage.getItem(CHAVE_SESSAO);
      const sessao = bruto ? JSON.parse(bruto) : null;
      return sessao && PERFIS[sessao.perfil] ? sessao : null;
    } catch {
      return null;
    }
  }

  function limparSessao() {
    try {
      sessionStorage.removeItem(CHAVE_SESSAO);
      localStorage.removeItem(CHAVE_SESSAO);
    } catch {}
  }

  function logout() {
    limparSessao();
  }

  window.AuthService = { PERFIS, login, logout, obterSessao };
})();
