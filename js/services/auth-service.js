/**
 * Serviço de autenticação (camada separada da interface).
 *
 * O login é validado no servidor (POST /api/auth/login): a senha é conferida pelo hash guardado
 * na tabela `usuarios` e o servidor abre uma sessão (cookie). Todas as rotas da API exigem essa
 * sessão e aplicam as permissões do perfil. No navegador fica só uma cópia dos dados de exibição
 * (nome, perfil) para montar o menu; ela não concede nenhum acesso.
 *
 * O perfil escolhido na tela inicial NÃO concede permissão: o servidor recusa o login se a conta
 * for de outro perfil.
 */
(function () {
  const CHAVE_SESSAO = 'vertice.sessao';
  const PERFIS = {
    gerente: { id: 'gerente', nome: 'Gerente', descricao: 'Administrador' },
    usuario: { id: 'usuario', nome: 'Funcionário', descricao: 'Operacional' },
  };
  const ERRO_CONEXAO = 'Não foi possível conectar ao servidor. Verifique se o sistema está em execução (python app.py).';

  async function chamar(caminho, metodo, corpo) {
    let resp;
    try {
      resp = await fetch(caminho, {
        method: metodo,
        headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
        body: corpo ? JSON.stringify(corpo) : undefined,
        credentials: 'same-origin',
      });
    } catch {
      return { ok: false, http: 0, mensagem: ERRO_CONEXAO };
    }
    let dados = {};
    try {
      dados = await resp.json();
    } catch {}
    return { ...dados, ok: resp.ok && dados.ok !== false, http: resp.status, mensagem: dados.mensagem || `Erro ${resp.status} no servidor.` };
  }

  function guardar(sessao, lembrar) {
    limparSessao();
    (lembrar ? localStorage : sessionStorage).setItem(CHAVE_SESSAO, JSON.stringify({ ...sessao, iniciadaEm: Date.now() }));
  }

  /** @returns {Promise<{ok: true, sessao: object} | {ok: false, mensagem: string}>} */
  async function login({ identificador, senha, perfilEsperado, lembrar }) {
    if (!PERFIS[perfilEsperado]) return { ok: false, mensagem: 'Perfil de acesso inválido.' };
    const r = await chamar('/api/auth/login', 'POST', { identificador, senha, perfil: perfilEsperado, lembrar });
    if (!r.ok) return { ok: false, mensagem: r.mensagem };
    guardar(r.sessao, lembrar);
    return { ok: true, sessao: r.sessao };
  }

  /** Solicitação de cadastro de funcionário (fica pendente até o gerente aprovar). */
  function cadastrar(dados) {
    return chamar('/api/auth/cadastro', 'POST', dados);
  }

  // Cópia local só para exibição (nome e menu). Quem decide o acesso é o servidor.
  function obterSessao() {
    try {
      const bruto = sessionStorage.getItem(CHAVE_SESSAO) || localStorage.getItem(CHAVE_SESSAO);
      const sessao = bruto ? JSON.parse(bruto) : null;
      return sessao && PERFIS[sessao.perfil] ? sessao : null;
    } catch {
      return null;
    }
  }

  /** Confirma no servidor se a sessão ainda vale (conta ativa, perfil atual). Retorna a sessão ou null. */
  async function verificar() {
    const r = await chamar('/api/auth/sessao', 'GET');
    if (r.http === 0) return obterSessao(); // servidor fora do ar: a própria página mostra o erro
    if (!r.ok) {
      limparSessao();
      return null;
    }
    const lembrar = !!localStorage.getItem(CHAVE_SESSAO);
    const local = obterSessao();
    if (!local || local.id !== r.sessao.id || local.perfil !== r.sessao.perfil || local.nome !== r.sessao.nome || local.cargo !== r.sessao.cargo) guardar(r.sessao, lembrar);
    return obterSessao();
  }

  function limparSessao() {
    try {
      sessionStorage.removeItem(CHAVE_SESSAO);
      localStorage.removeItem(CHAVE_SESSAO);
    } catch {}
  }

  async function logout() {
    limparSessao();
    await chamar('/api/auth/logout', 'POST');
  }

  /** Chamado pelos serviços da API quando o servidor responde 401 (sessão expirada). */
  function sessaoExpirada() {
    limparSessao();
    location.replace('index.html');
  }

  window.AuthService = { PERFIS, login, cadastrar, logout, obterSessao, verificar, sessaoExpirada };
})();
