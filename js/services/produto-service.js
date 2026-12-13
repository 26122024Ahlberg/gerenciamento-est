/**
 * Serviço de produtos (camada de dados separada da interface).
 *
 * Os dados ficam no banco SQLite, acessado pela API Flask (/api/produtos).
 * Os métodos que acessam o servidor são assíncronos (retornam Promise).
 *
 * Permissões (demonstrativas): somente o perfil "gerente" pode criar, editar e excluir.
 * O perfil é lido da sessão autenticada (AuthService), nunca da tela.
 */
(function () {
  const API = '/api/produtos';
  const EVENTO = 'produtos:alterados';

  const CATEGORIAS = ['Periféricos', 'Monitores', 'Armazenamento', 'Cabos e Adaptadores', 'Áudio', 'Componentes', 'Outros'];
  const UNIDADES = ['un', 'cx', 'pct', 'kg', 'm'];
  const ERRO_CONEXAO = 'Não foi possível conectar ao servidor. Verifique se o sistema está em execução (python app.py).';

  // ---------- Comunicação com a API ----------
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
      return {
        ok: false,
        http: resp.status,
        erros: dados && dados.erros,
        mensagem: (dados && dados.mensagem) || `Erro ${resp.status} no servidor.`,
      };
    }
    return { ok: true, http: resp.status, dados };
  }

  // Consultas: devolve os dados ou lança um erro com mensagem amigável.
  async function consultar(caminho) {
    const r = await requisitar(caminho);
    if (!r.ok) throw new Error(r.mensagem);
    return r.dados;
  }

  function avisarAlteracao() {
    try {
      window.dispatchEvent(new CustomEvent(EVENTO));
    } catch {}
  }

  // ---------- Regras ----------
  function status(p) {
    if (p.quantidade <= 0) return 'zerado';
    if (p.quantidade <= p.estoqueMinimo) return 'baixo';
    return 'ok';
  }

  function ehGerente() {
    const s = window.AuthService && AuthService.obterSessao();
    return !!s && s.perfil === 'gerente';
  }

  function semPermissao() {
    return { ok: false, mensagem: 'Apenas gerentes podem cadastrar, editar ou excluir produtos.' };
  }

  // ---------- Consultas (todos os perfis) ----------
  function listar(filtros = {}) {
    const q = new URLSearchParams();
    const busca = String(filtros.busca || '').trim();
    if (busca) q.set('busca', busca);
    if (filtros.categoria) q.set('categoria', filtros.categoria);
    if (filtros.status && filtros.status !== 'todos') q.set('status', filtros.status);
    const qs = q.toString();
    return consultar(API + (qs ? '?' + qs : ''));
  }

  const obter = (id) => consultar(`${API}/${encodeURIComponent(id)}`);
  const alertas = () => consultar(`${API}/estoque-baixo`);
  const resumo = () => consultar(`${API}/resumo`);
  const dashboard = () => consultar('/api/dashboard');

  // ---------- Escrita (somente gerente) ----------
  // Retorna { ok, produto, alerta } ou { ok: false, mensagem, erros }.
  async function enviar(caminho, metodo, dados) {
    if (!ehGerente()) return semPermissao();
    const r = await requisitar(caminho, { metodo, corpo: dados });
    if (!r.ok) return r;
    avisarAlteracao();
    return r.dados;
  }

  const criar = (dados) => enviar(API, 'POST', dados);
  const atualizar = (id, dados) => enviar(`${API}/${encodeURIComponent(id)}`, 'PUT', dados);
  const excluir = (id) => enviar(`${API}/${encodeURIComponent(id)}`, 'DELETE');
  const restaurarDemo = () => enviar(`${API}/restaurar-demo`, 'POST', {});

  window.ProdutoService = {
    EVENTO, CATEGORIAS, UNIDADES,
    listar, obter, alertas, resumo, dashboard, status,
    criar, atualizar, excluir, restaurarDemo,
    podeEditar: ehGerente,
  };
})();
