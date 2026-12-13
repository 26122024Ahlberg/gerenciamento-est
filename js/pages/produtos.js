(function () {
  const ctx = Layout.iniciar('produtos');
  if (!ctx) return;

  const { ehGerente } = ctx;
  const S = ProdutoService;
  const { escapar, moeda, numero, toast } = UI;
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);

  const STATUS_INFO = {
    ok: { rotulo: 'Normal', icone: 'check' },
    baixo: { rotulo: 'Estoque baixo', icone: 'alert' },
    zerado: { rotulo: 'Sem estoque', icone: 'x' },
  };

  const filtros = {
    busca: params.get('busca') || '',
    categoria: '',
    status: ['ok', 'alerta', 'zerado'].includes(params.get('status')) ? params.get('status') : 'todos',
  };

  // ---------- Cabeçalho conforme o perfil ----------
  if (!ehGerente) {
    $('titulo').textContent = 'Consultar Produtos';
    $('subtitulo').textContent = 'Consulta dos produtos e níveis de estoque.';
    $('acoes-topo').innerHTML = `<span class="selo-consulta">${Icons.svg('lock', 14)} Somente consulta</span>`;
    // Preço de custo e margem são exclusivos do gerente (a API nem envia o custo ao funcionário).
    $('f-precoCusto').closest('.campo').hidden = true;
    $('f-margem').closest('.campo').hidden = true;
  } else {
    $('acoes-topo').innerHTML = `
      <button type="button" class="btn btn-contorno" id="btn-restaurar" title="Volta aos produtos de exemplo">${Icons.svg('rotate', 18)} Restaurar demo</button>
      <button type="button" class="btn btn-primario" id="btn-novo">${Icons.svg('plus', 18)} Novo produto</button>`;
    $('btn-novo').addEventListener('click', () => abrirModal('novo'));
    $('btn-restaurar').addEventListener('click', async () => {
      if (!confirm('Restaurar os produtos de exemplo?\n\nOs produtos de exemplo voltam às quantidades originais e os demais produtos são removidos. Só é permitido enquanto não houver vendas nem compras registradas.')) return;
      const r = await S.restaurarDemo();
      if (!r.ok) return toast(r.mensagem, 'lock', 'erro');
      toast('Produtos de demonstração restaurados.', 'rotate', 'sucesso');
      if (r.mantidos) setTimeout(() => toast(`${r.mantidos} produto(s) com vendas ou compras foram mantidos.`, 'info'), 350);
    });
  }

  // ---------- Filtros ----------
  const selCat = $('filtro-categoria');
  selCat.innerHTML += S.CATEGORIAS.map((c) => `<option value="${escapar(c)}">${escapar(c)}</option>`).join('');
  $('filtro-busca').value = filtros.busca;
  document.querySelectorAll('#filtro-status button').forEach((b) => b.classList.toggle('ativo', b.dataset.status === filtros.status));

  let debounce;
  $('filtro-busca').addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      filtros.busca = e.target.value;
      renderTabela();
    }, 150);
  });
  selCat.addEventListener('change', () => {
    filtros.categoria = selCat.value;
    renderTabela();
  });
  $('filtro-status').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-status]');
    if (!b) return;
    filtros.status = b.dataset.status;
    document.querySelectorAll('#filtro-status button').forEach((x) => x.classList.toggle('ativo', x === b));
    renderTabela();
  });

  // ---------- Renderização ----------
  function tagStatus(p) {
    const s = S.status(p);
    return `<span class="tag ${s}">${Icons.svg(STATUS_INFO[s].icone, 13)} ${STATUS_INFO[s].rotulo}</span>`;
  }

  async function renderResumo() {
    const r = await S.resumo();
    totalProdutos = r.skus;
    const alertas = r.baixo + r.zerado;
    const cards = [
      { rotulo: 'Produtos cadastrados', valor: numero(r.skus), icone: 'package' },
      { rotulo: 'Unidades em estoque', valor: numero(r.unidades), icone: 'arrow-left-right' },
      { rotulo: 'Em alerta', valor: numero(alertas), icone: 'alert', alerta: alertas > 0 },
      ehGerente
        ? { rotulo: 'Valor em estoque (custo)', valor: moeda(r.valorCusto), icone: 'wallet' }
        : { rotulo: 'Categorias', valor: numero(r.categorias), icone: 'dashboard' },
    ];
    $('mini-kpis').innerHTML = cards
      .map((c) => `<div class="mini-kpi${c.alerta ? ' alerta' : ''}"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${c.valor}</strong></div></div>`)
      .join('');

    const banner = $('banner-alerta');
    if (alertas) {
      banner.hidden = false;
      banner.innerHTML = `${Icons.svg('alert', 20)}
        <div><strong>${alertas} produto(s) precisam de reposição.</strong>
        <span>${r.zerado ? `${r.zerado} sem estoque e ` : ''}${r.baixo} no mínimo ou abaixo dele.</span></div>
        <button type="button" class="btn btn-contorno" id="btn-ver-alertas">Ver produtos</button>`;
      $('btn-ver-alertas').onclick = () => {
        filtros.status = 'alerta';
        document.querySelectorAll('#filtro-status button').forEach((x) => x.classList.toggle('ativo', x.dataset.status === 'alerta'));
        renderTabela();
      };
    } else banner.hidden = true;
  }

  // Lista e pesquisa no banco. Respostas antigas (digitação rápida) são descartadas.
  let ultimaLista = [];
  let totalProdutos = 0;
  let consultaAtual = 0;
  async function renderTabela() {
    const n = ++consultaAtual;
    let lista;
    try {
      lista = await S.listar(filtros);
    } catch (erro) {
      if (n === consultaAtual) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consultaAtual) return;
    ultimaLista = lista;
    $('contagem').textContent = `Exibindo ${lista.length} de ${totalProdutos} produto(s)`;
    $('vazio').hidden = lista.length > 0;
    document.querySelector('.tabela-produtos').hidden = lista.length === 0;

    $('tabela').innerHTML = lista
      .map((p) => {
        const s = S.status(p);
        const pct = p.estoqueMinimo ? Math.min(100, (p.quantidade / (p.estoqueMinimo * 2)) * 100) : 100;
        const acoes = ehGerente
          ? `<button type="button" class="acao" data-acao="ver" data-id="${p.id}" title="Visualizar" aria-label="Visualizar ${escapar(p.nome)}">${Icons.svg('eye', 16)}</button>
             <button type="button" class="acao" data-acao="editar" data-id="${p.id}" title="Editar" aria-label="Editar ${escapar(p.nome)}">${Icons.svg('pencil', 16)}</button>
             <button type="button" class="acao perigo" data-acao="excluir" data-id="${p.id}" title="Excluir" aria-label="Excluir ${escapar(p.nome)}">${Icons.svg('trash', 16)}</button>`
          : `<button type="button" class="acao" data-acao="ver" data-id="${p.id}" title="Visualizar" aria-label="Visualizar ${escapar(p.nome)}">${Icons.svg('eye', 16)}</button>`;
        return `
        <tr class="linha-${s}">
          <td><code class="codigo">${escapar(p.codigo)}</code></td>
          <td><div class="produto-nome">${escapar(p.nome)}</div><small class="muted">${escapar(p.categoria)}${p.fornecedor ? ' · ' + escapar(p.fornecedor) : ''}</small></td>
          <td>
            <div class="estoque-qtd"><strong>${numero(p.quantidade)}</strong> <small class="muted">${escapar(p.unidade)} · mín. ${numero(p.estoqueMinimo)}</small></div>
            <div class="mini-barra ${s}"><div style="width:${pct}%"></div></div>
          </td>
          <td>${moeda(p.precoVenda)}</td>
          <td>${tagStatus(p)}</td>
          <td class="col-acoes"><div class="acoes-linha">${acoes}</div></td>
        </tr>`;
      })
      .join('');
  }

  async function renderTudo() {
    try {
      await renderResumo();
    } catch (erro) {
      toast(erro.message, 'alert-circle', 'erro');
    }
    await renderTabela();
  }

  $('tabela').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-acao]');
    if (!b) return;
    const p = ultimaLista.find((x) => x.id === Number(b.dataset.id));
    if (!p) return toast('Produto não encontrado.', 'alert-circle', 'erro');
    if (b.dataset.acao === 'ver') abrirModal('ver', p);
    if (b.dataset.acao === 'editar') abrirModal('editar', p);
    if (b.dataset.acao === 'excluir') abrirExclusao(p);
  });

  // ---------- Modal de produto ----------
  const modal = $('modal-produto');
  const form = $('form-produto');
  const el = (nome) => form.elements.namedItem(nome);
  const campos = ['codigo', 'nome', 'categoria', 'unidade', 'fornecedor', 'precoCusto', 'precoVenda', 'quantidade', 'estoqueMinimo', 'descricao'];
  $('f-categoria').innerHTML = '<option value="">Selecione...</option>' + S.CATEGORIAS.map((c) => `<option>${escapar(c)}</option>`).join('');
  $('f-unidade').innerHTML = S.UNIDADES.map((u) => `<option>${u}</option>`).join('');
  let modo = 'novo';
  let idEditando = null;
  let focoAnterior = null;

  function abrirModal(m, p) {
    if ((m === 'novo' || m === 'editar') && !ehGerente) {
      toast('Apenas gerentes podem cadastrar ou editar produtos.', 'lock', 'erro');
      return;
    }
    modo = m;
    idEditando = p ? p.id : null;
    focoAnterior = document.activeElement;
    limparErrosForm();
    form.reset();

    const titulos = { novo: 'Novo produto', editar: 'Editar produto', ver: 'Detalhes do produto' };
    const subs = { novo: 'Preencha os dados do produto.', editar: 'Altere os dados e salve.', ver: 'Informações cadastradas.' };
    $('modal-titulo').textContent = titulos[m];
    $('modal-sub').textContent = p && m !== 'novo' ? `${p.codigo} · ${p.nome}` : subs[m];

    if (p) campos.forEach((c) => (el(c).value = p[c] ?? ''));
    else el('unidade').value = 'un';

    const somenteLeitura = m === 'ver';
    campos.forEach((c) => (el(c).disabled = somenteLeitura));
    $('btn-salvar').hidden = somenteLeitura;
    form.querySelector('.modal-botoes [data-fechar]').textContent = somenteLeitura ? 'Fechar' : 'Cancelar';
    $('modal-info').textContent = p ? `Última atualização: ${new Date(p.atualizadoEm).toLocaleString('pt-BR')}` : '* Campos obrigatórios';

    atualizarCalculados();
    modal.hidden = false;
    document.body.classList.add('sem-rolagem');
    setTimeout(() => (somenteLeitura ? modal.querySelector('[data-fechar]') : el('codigo')).focus(), 50);
  }

  function fecharModais() {
    document.querySelectorAll('.modal-fundo').forEach((mf) => (mf.hidden = true));
    document.body.classList.remove('sem-rolagem');
    if (focoAnterior && document.contains(focoAnterior)) focoAnterior.focus();
  }

  document.querySelectorAll('.modal-fundo').forEach((mf) => {
    mf.addEventListener('click', (e) => {
      if (e.target === mf || e.target.closest('[data-fechar]')) fecharModais();
    });
  });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && document.querySelector('.modal-fundo:not([hidden])')) fecharModais();
  });

  // Margem e situação calculadas ao digitar
  function atualizarCalculados() {
    const custo = parseFloat(el('precoCusto').value);
    const venda = parseFloat(el('precoVenda').value);
    $('f-margem').textContent = custo > 0 && venda >= 0 ? `${(((venda - custo) / custo) * 100).toFixed(1).replace('.', ',')}%` : '—';

    const q = parseInt(el('quantidade').value, 10);
    const min = parseInt(el('estoqueMinimo').value, 10);
    $('f-situacao').innerHTML = Number.isInteger(q) && Number.isInteger(min) ? tagStatus({ quantidade: q, estoqueMinimo: min }) : '—';
  }
  ['precoCusto', 'precoVenda', 'quantidade', 'estoqueMinimo'].forEach((c) => el(c).addEventListener('input', atualizarCalculados));
  campos.forEach((c) =>
    el(c).addEventListener('input', () => el(c).closest('.campo').classList.remove('invalido'))
  );

  function limparErrosForm() {
    $('form-alerta').classList.remove('visivel');
    form.querySelectorAll('.campo').forEach((c) => c.classList.remove('invalido'));
  }

  function mostrarErros(r) {
    const alerta = $('form-alerta');
    alerta.querySelector('span').textContent = r.mensagem;
    alerta.classList.remove('visivel');
    void alerta.offsetWidth;
    alerta.classList.add('visivel');
    let primeiro = null;
    Object.entries(r.erros || {}).forEach(([campo, msg]) => {
      const elCampo = el(campo);
      if (!elCampo) return;
      const box = elCampo.closest('.campo');
      box.classList.add('invalido');
      box.querySelector('.erro-msg').textContent = msg;
      primeiro = primeiro || elCampo;
    });
    if (primeiro) primeiro.focus();
  }

  let salvando = false;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (modo === 'ver' || salvando) return;
    limparErrosForm();
    const dados = Object.fromEntries(campos.map((c) => [c, el(c).value]));
    salvando = true;
    $('btn-salvar').disabled = true;
    const r = await (modo === 'editar' ? S.atualizar(idEditando, dados) : S.criar(dados));
    salvando = false;
    $('btn-salvar').disabled = false;
    if (!r.ok) return mostrarErros(r);

    fecharModais();
    toast(modo === 'editar' ? `Produto "${r.produto.nome}" atualizado.` : `Produto "${r.produto.nome}" cadastrado.`, 'check', 'sucesso');
    if (r.alerta) setTimeout(() => toast(r.alerta.mensagem, 'alert', 'aviso'), 350);
  });

  // ---------- Exclusão ----------
  let idExcluir = null;
  function abrirExclusao(p) {
    if (!ehGerente) return toast('Apenas gerentes podem excluir produtos.', 'lock', 'erro');
    idExcluir = p.id;
    focoAnterior = document.activeElement;
    $('excluir-texto').innerHTML = `O produto <strong>${escapar(p.nome)}</strong> (${escapar(p.codigo)}) será removido permanentemente. Esta ação não pode ser desfeita.`;
    $('modal-excluir').hidden = false;
    document.body.classList.add('sem-rolagem');
    setTimeout(() => $('modal-excluir').querySelector('[data-fechar]').focus(), 50);
  }
  $('btn-confirmar-excluir').addEventListener('click', async () => {
    const botao = $('btn-confirmar-excluir');
    botao.disabled = true;
    const r = await S.excluir(idExcluir);
    botao.disabled = false;
    fecharModais();
    r.ok ? toast(`Produto "${r.produto.nome}" excluído.`, 'trash', 'sucesso') : toast(r.mensagem, r.http === 409 ? 'alert' : 'alert-circle', 'erro');
  });

  // ---------- Inicialização ----------
  Icons.render();
  renderTudo();
  window.addEventListener(S.EVENTO, renderTudo);

  if (params.get('novo') === '1' && ehGerente) {
    history.replaceState(null, '', 'produtos.html');
    abrirModal('novo');
  }
})();
