/**
 * Cliente da API Flask usado pelos módulos de vendas, compras, movimentações e caixa.
 * Mesmo formato de resposta do ProdutoService: { ok, dados } ou { ok: false, mensagem, erros }.
 */
(function () {
  const ERRO_CONEXAO = 'Não foi possível conectar ao servidor. Verifique se o sistema está em execução (python app.py).';

  async function requisitar(caminho, opcoes = {}) {
    const headers = { Accept: 'application/json' };
    if (opcoes.corpo !== undefined) headers['Content-Type'] = 'application/json';
    let resp;
    try {
      resp = await fetch(caminho, {
        method: opcoes.metodo || 'GET',
        credentials: 'same-origin',
        headers,
        body: opcoes.corpo !== undefined ? JSON.stringify(opcoes.corpo) : undefined,
      });
    } catch {
      return { ok: false, http: 0, mensagem: ERRO_CONEXAO };
    }
    let dados = null;
    try {
      dados = await resp.json();
    } catch {}
    // Sessão expirada ou conta desativada: volta para a tela inicial.
    if (resp.status === 401 && window.AuthService) AuthService.sessaoExpirada();
    if (!resp.ok) {
      return { ok: false, http: resp.status, erros: dados && dados.erros, mensagem: (dados && dados.mensagem) || `Erro ${resp.status} no servidor.` };
    }
    return { ok: true, http: resp.status, dados };
  }

  // GET: devolve os dados ou lança erro com mensagem amigável.
  async function consultar(caminho, params) {
    const qs = new URLSearchParams(Object.entries(params || {}).filter(([, v]) => v !== '' && v != null)).toString();
    const r = await requisitar(caminho + (qs ? '?' + qs : ''));
    if (!r.ok) throw new Error(r.mensagem);
    return r.dados;
  }

  // POST: em caso de sucesso avisa as telas (badge de alertas, dashboard) que o estoque mudou.
  async function enviar(caminho, corpo) {
    const r = await requisitar(caminho, { metodo: 'POST', corpo });
    if (r.ok) {
      try {
        window.dispatchEvent(new CustomEvent('produtos:alterados'));
      } catch {}
      return { ok: true, ...r.dados };
    }
    return r;
  }

  window.Api = { requisitar, consultar, enviar };
})();
