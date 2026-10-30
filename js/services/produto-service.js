/**
 * Serviço de produtos (camada de dados separada da interface).
 *
 * Hoje: persistência demonstrativa no localStorage.
 * Futuro: trocar `ler`/`gravar` (ou cada método) por chamadas à API do banco,
 * mantendo os mesmos retornos — as telas não precisam mudar.
 *
 * Permissões: somente o perfil "gerente" pode criar, editar e excluir.
 * O perfil é lido da sessão autenticada (AuthService), nunca da tela.
 */
(function () {
  const CHAVE = 'vertice.produtos';
  const EVENTO = 'produtos:alterados';

  const CATEGORIAS = ['Periféricos', 'Monitores', 'Armazenamento', 'Cabos e Adaptadores', 'Áudio', 'Componentes', 'Outros'];
  const UNIDADES = ['un', 'cx', 'pct', 'kg', 'm'];

  // ---------- Persistência ----------
  function ler() {
    try {
      const bruto = localStorage.getItem(CHAVE);
      if (bruto) return JSON.parse(bruto);
    } catch {}
    return semear();
  }

  function gravar(lista) {
    localStorage.setItem(CHAVE, JSON.stringify(lista));
    try {
      window.dispatchEvent(new CustomEvent(EVENTO));
    } catch {}
  }

  function semear() {
    const agora = Date.now();
    const lista = (window.PRODUTOS_SEED || []).map((p, i) => ({
      ...p,
      id: i + 1,
      criadoEm: agora,
      atualizadoEm: agora,
    }));
    try {
      localStorage.setItem(CHAVE, JSON.stringify(lista));
    } catch {}
    return lista;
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

  const num = (v) => (v === '' || v === null || v === undefined ? NaN : Number(String(v).replace(',', '.')));

  function normalizar(d) {
    return {
      codigo: String(d.codigo || '').trim().toUpperCase(),
      nome: String(d.nome || '').trim(),
      categoria: String(d.categoria || '').trim(),
      unidade: String(d.unidade || 'un').trim(),
      fornecedor: String(d.fornecedor || '').trim(),
      descricao: String(d.descricao || '').trim(),
      precoCusto: num(d.precoCusto),
      precoVenda: num(d.precoVenda),
      quantidade: num(d.quantidade),
      estoqueMinimo: num(d.estoqueMinimo),
    };
  }

  function validar(p, idAtual) {
    const erros = {};
    if (!p.codigo) erros.codigo = 'Informe o código.';
    else if (!/^[A-Z0-9-]{2,20}$/.test(p.codigo)) erros.codigo = 'Use de 2 a 20 letras, números ou hífen.';
    else if (ler().some((x) => x.codigo === p.codigo && x.id !== idAtual)) erros.codigo = 'Já existe um produto com este código.';

    if (!p.nome) erros.nome = 'Informe o nome do produto.';
    else if (p.nome.length < 2) erros.nome = 'Nome muito curto.';
    if (!CATEGORIAS.includes(p.categoria)) erros.categoria = 'Selecione uma categoria.';
    if (!UNIDADES.includes(p.unidade)) erros.unidade = 'Unidade inválida.';

    if (!(p.precoCusto >= 0)) erros.precoCusto = 'Informe um valor válido.';
    if (!(p.precoVenda >= 0)) erros.precoVenda = 'Informe um valor válido.';
    else if (p.precoCusto >= 0 && p.precoVenda < p.precoCusto) erros.precoVenda = 'O preço de venda está abaixo do custo.';

    if (!Number.isInteger(p.quantidade) || p.quantidade < 0) erros.quantidade = 'Informe um número inteiro ≥ 0.';
    if (!Number.isInteger(p.estoqueMinimo) || p.estoqueMinimo < 0) erros.estoqueMinimo = 'Informe um número inteiro ≥ 0.';
    return erros;
  }

  // Gera o alerta automático quando o produto fica abaixo do mínimo.
  function alertaDe(p) {
    const s = status(p);
    if (s === 'zerado') return { nivel: 'zerado', mensagem: `"${p.nome}" está sem estoque.` };
    if (s === 'baixo') return { nivel: 'baixo', mensagem: `Estoque baixo: "${p.nome}" (${p.quantidade}/${p.estoqueMinimo} ${p.unidade}).` };
    return null;
  }

  // ---------- Consultas (todos os perfis) ----------
  function listar(filtros = {}) {
    const termo = String(filtros.busca || '').trim().toLowerCase();
    return ler()
      .filter((p) => !filtros.categoria || p.categoria === filtros.categoria)
      .filter((p) => !filtros.status || filtros.status === 'todos' || (filtros.status === 'alerta' ? status(p) !== 'ok' : status(p) === filtros.status))
      .filter((p) => !termo || [p.codigo, p.nome, p.categoria, p.fornecedor].some((c) => String(c).toLowerCase().includes(termo)))
      .sort((a, b) => a.nome.localeCompare(b.nome, 'pt-BR'));
  }

  function obter(id) {
    return ler().find((p) => p.id === Number(id)) || null;
  }

  function alertas() {
    return ler()
      .filter((p) => status(p) !== 'ok')
      .sort((a, b) => a.quantidade / (a.estoqueMinimo || 1) - b.quantidade / (b.estoqueMinimo || 1));
  }

  function resumo() {
    const lista = ler();
    return {
      skus: lista.length,
      unidades: lista.reduce((s, p) => s + p.quantidade, 0),
      valorCusto: lista.reduce((s, p) => s + p.quantidade * p.precoCusto, 0),
      valorVenda: lista.reduce((s, p) => s + p.quantidade * p.precoVenda, 0),
      baixo: lista.filter((p) => status(p) === 'baixo').length,
      zerado: lista.filter((p) => status(p) === 'zerado').length,
      categorias: new Set(lista.map((p) => p.categoria)).size,
    };
  }

  // ---------- Escrita (somente gerente) ----------
  function criar(dados) {
    if (!ehGerente()) return semPermissao();
    const p = normalizar(dados);
    const erros = validar(p, null);
    if (Object.keys(erros).length) return { ok: false, erros, mensagem: 'Corrija os campos destacados.' };

    const lista = ler();
    const agora = Date.now();
    const novo = { ...p, id: lista.reduce((m, x) => Math.max(m, x.id), 0) + 1, criadoEm: agora, atualizadoEm: agora };
    lista.push(novo);
    gravar(lista);
    return { ok: true, produto: novo, alerta: alertaDe(novo) };
  }

  function atualizar(id, dados) {
    if (!ehGerente()) return semPermissao();
    const lista = ler();
    const i = lista.findIndex((x) => x.id === Number(id));
    if (i < 0) return { ok: false, mensagem: 'Produto não encontrado.' };

    const p = normalizar(dados);
    const erros = validar(p, lista[i].id);
    if (Object.keys(erros).length) return { ok: false, erros, mensagem: 'Corrija os campos destacados.' };

    lista[i] = { ...lista[i], ...p, atualizadoEm: Date.now() };
    gravar(lista);
    return { ok: true, produto: lista[i], alerta: alertaDe(lista[i]) };
  }

  function excluir(id) {
    if (!ehGerente()) return semPermissao();
    const lista = ler();
    const p = lista.find((x) => x.id === Number(id));
    if (!p) return { ok: false, mensagem: 'Produto não encontrado.' };
    gravar(lista.filter((x) => x.id !== p.id));
    return { ok: true, produto: p };
  }

  function restaurarDemo() {
    if (!ehGerente()) return semPermissao();
    localStorage.removeItem(CHAVE);
    semear();
    gravar(ler());
    return { ok: true };
  }

  window.ProdutoService = {
    CHAVE, EVENTO, CATEGORIAS, UNIDADES,
    listar, obter, alertas, resumo, status,
    criar, atualizar, excluir, restaurarDemo,
    podeEditar: ehGerente,
  };
})();
