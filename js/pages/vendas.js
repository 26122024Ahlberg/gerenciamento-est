(function () {
  const ctx = Layout.iniciar('vendas');
  if (!ctx) return;

  const { escapar, moeda, numero, toast, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);
  const FORMAS = {
    dinheiro: 'Dinheiro', pix: 'Pix', cartao_debito: 'Cartão de débito', cartao_credito: 'Cartão de crédito', boleto: 'Boleto',
  };
  UI.prepararModais();

  $('acoes-topo').innerHTML = `<button type="button" class="btn btn-primario" id="btn-novo">${Icons.svg('plus', 18)} Nova venda</button>`;
  $('btn-novo').addEventListener('click', abrirNovaVenda);

  // ---------- Histórico ----------
  let busca = '';
  let consulta = 0;
  async function carregar() {
    const n = ++consulta;
    let d;
    try {
      d = await Api.consultar('/api/vendas', { busca });
    } catch (erro) {
      if (n === consulta) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consulta) return;
    renderKpis(d.resumo);
    renderTabela(d.vendas);
  }

  function renderKpis(r) {
    const cards = [
      { rotulo: 'Vendas hoje', valor: moeda(r.hojeTotal), icone: 'cart' },
      { rotulo: 'Vendas no mês', valor: moeda(r.mesTotal), icone: 'trending-up' },
      { rotulo: 'Pedidos no mês', valor: numero(r.mesQtd), icone: 'file-text' },
      { rotulo: 'Ticket médio (mês)', valor: moeda(r.ticketMedio), icone: 'wallet' },
    ];
    $('mini-kpis').innerHTML = cards
      .map((c) => `<div class="mini-kpi"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${c.valor}</strong></div></div>`)
      .join('');
  }

  function renderTabela(vendas) {
    $('contagem').textContent = `${vendas.length} venda(s)${busca ? ' encontrada(s)' : ' registrada(s)'}`;
    $('vazio').hidden = vendas.length > 0;
    $('tabela-historico').hidden = vendas.length === 0;
    $('tabela').innerHTML = vendas
      .map((v) => {
        const qtd = v.itens.reduce((s, i) => s + i.quantidade, 0);
        const resumo = v.itens.map((i) => `${i.quantidade}× ${escapar(i.produto)}`).join(' · ');
        return `
        <tr>
          <td><code class="codigo">#${v.id}</code></td>
          <td class="muted">${dataHora(v.data)}</td>
          <td>${escapar(v.cliente || 'Consumidor final')}</td>
          <td>${numero(qtd)} un.<span class="itens-resumo">${resumo}</span></td>
          <td>${escapar(v.formaPagamentoRotulo)}</td>
          <td class="muted">${escapar(v.vendedor || '—')}</td>
          <td><strong>${moeda(v.total)}</strong></td>
          <td class="col-acoes"><div class="acoes-linha">${botaoComprovante(v)}</div></td>
        </tr>`;
      })
      .join('');
  }

  // Comprovante demonstrativo: abre o existente ou gera um novo.
  function botaoComprovante(v) {
    return v.documentoId
      ? `<a class="acao destaque" href="comprovante.html?id=${v.documentoId}&voltar=vendas" title="Abrir comprovante" aria-label="Abrir comprovante da venda ${v.id}">${Icons.svg('printer', 16)}</a>`
      : `<button type="button" class="acao" data-comprovante="${v.id}" title="Gerar comprovante" aria-label="Gerar comprovante da venda ${v.id}">${Icons.svg('file-text', 16)}</button>`;
  }
  $('tabela').addEventListener('click', async (e) => {
    const b = e.target.closest('[data-comprovante]');
    if (!b) return;
    b.disabled = true;
    const r = await Api.requisitar('/api/documentos', { metodo: 'POST', corpo: { tipo: 'venda', operacaoId: Number(b.dataset.comprovante) } });
    b.disabled = false;
    if (!r.ok) return toast(r.mensagem, 'alert-circle', 'erro');
    location.href = `comprovante.html?id=${r.dados.documento.id}&voltar=vendas`;
  });

  let debounce;
  $('filtro-busca').addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      busca = e.target.value.trim();
      carregar();
    }, 200);
  });

  // ---------- Nova venda ----------
  const modal = $('modal-venda');
  const form = $('form-operacao');
  let produtos = [];
  let itens = []; // { produtoId, quantidade }
  $('f-pagamento').innerHTML = Object.entries(FORMAS).map(([v, r]) => `<option value="${v}">${r}</option>`).join('');

  const produtoPorId = (id) => produtos.find((p) => p.id === Number(id));

  async function carregarProdutos() {
    produtos = await ProdutoService.listar();
    const sel = $('f-produto');
    const atual = sel.value;
    sel.innerHTML =
      '<option value="">Selecione um produto...</option>' +
      produtos
        .map((p) => `<option value="${p.id}"${p.quantidade <= 0 ? ' disabled' : ''}>${escapar(p.nome)} (${escapar(p.codigo)}) — ${p.quantidade <= 0 ? 'sem estoque' : `estoque: ${p.quantidade} ${escapar(p.unidade)}`}</option>`)
        .join('');
    if (produtoPorId(atual)) sel.value = atual;
    atualizarPreco();
  }

  async function carregarClientes() {
    const clientes = await Api.consultar('/api/clientes');
    $('f-cliente').innerHTML =
      '<option value="">Consumidor final (sem cadastro)</option>' +
      clientes.map((c) => `<option value="${c.id}">${escapar(c.nome)}${c.documentoFormatado ? ` — ${escapar(c.documentoFormatado)}` : ''}</option>`).join('');
  }

  async function abrirNovaVenda() {
    try {
      await Promise.all([carregarProdutos(), carregarClientes()]);
    } catch (erro) {
      return toast(erro.message, 'alert-circle', 'erro');
    }
    form.reset();
    UI.limparErrosForm(form);
    $('f-qtd').value = 1;
    itens = [];
    renderItens();
    atualizarPreco();
    UI.abrirModal(modal, $('f-produto'));
  }

  function atualizarPreco() {
    const p = produtoPorId($('f-produto').value);
    $('f-preco').textContent = p ? moeda(p.precoVenda) : '—';
  }
  $('f-produto').addEventListener('change', atualizarPreco);

  function erroItem(msg) {
    UI.mostrarErrosForm(form, { mensagem: msg });
  }

  $('btn-adicionar-item').addEventListener('click', () => {
    UI.limparErrosForm(form);
    const p = produtoPorId($('f-produto').value);
    const qtd = Number($('f-qtd').value);
    if (!p) return erroItem('Selecione um produto.');
    if (!Number.isInteger(qtd) || qtd <= 0) return erroItem('A quantidade deve ser um número inteiro maior que zero.');
    const existente = itens.find((i) => i.produtoId === p.id);
    const total = qtd + (existente ? existente.quantidade : 0);
    if (total > p.quantidade) {
      return erroItem(`Estoque insuficiente para "${p.nome}": disponível ${p.quantidade} ${p.unidade}${existente ? `, já no carrinho ${existente.quantidade}` : ''}.`);
    }
    if (existente) existente.quantidade = total;
    else itens.push({ produtoId: p.id, quantidade: qtd });
    $('f-qtd').value = 1;
    $('f-produto').value = '';
    atualizarPreco();
    renderItens();
    $('f-produto').focus();
  });

  function renderItens() {
    let total = 0;
    $('itens').innerHTML = itens
      .map((i, idx) => {
        const p = produtoPorId(i.produtoId);
        const subtotal = p.precoVenda * i.quantidade;
        total += subtotal;
        return `
        <tr>
          <td>${escapar(p.nome)} <small class="muted">${escapar(p.codigo)}</small></td>
          <td>${numero(i.quantidade)}</td>
          <td>${moeda(p.precoVenda)}</td>
          <td><strong>${moeda(subtotal)}</strong></td>
          <td class="col-acoes"><div class="acoes-linha"><button type="button" class="acao perigo" data-remover="${idx}" title="Remover" aria-label="Remover ${escapar(p.nome)}">${Icons.svg('trash', 16)}</button></div></td>
        </tr>`;
      })
      .join('');
    $('itens-vazio').hidden = itens.length > 0;
    $('total-operacao').textContent = moeda(total);
  }

  $('itens').addEventListener('click', (e) => {
    const b = e.target.closest('[data-remover]');
    if (!b) return;
    itens.splice(Number(b.dataset.remover), 1);
    renderItens();
  });

  let salvando = false;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (salvando) return;
    UI.limparErrosForm(form);
    if (!itens.length) return erroItem('Adicione pelo menos um produto à venda.');

    salvando = true;
    $('btn-salvar').disabled = true;
    const r = await Api.enviar('/api/vendas', {
      clienteId: $('f-cliente').value || null,
      formaPagamento: $('f-pagamento').value,
      observacao: $('f-observacao').value,
      itens,
    });
    salvando = false;
    $('btn-salvar').disabled = false;

    if (!r.ok) {
      UI.mostrarErrosForm(form, r);
      if (r.http === 409) carregarProdutos().catch(() => {}); // estoque mudou: atualiza a lista
      return;
    }

    // Alerta automático para produtos que ficaram no mínimo ou abaixo dele.
    const alertas = itens
      .map((i) => ({ p: produtoPorId(i.produtoId), resta: produtoPorId(i.produtoId).quantidade - i.quantidade }))
      .filter((x) => x.resta <= x.p.estoqueMinimo);

    UI.fecharModais();
    toast(`Venda #${r.venda.id} registrada: ${moeda(r.venda.total)}.`, 'check', 'sucesso');
    alertas.forEach((x, n) =>
      setTimeout(() => toast(x.resta <= 0 ? `"${x.p.nome}" ficou sem estoque.` : `Estoque baixo: "${x.p.nome}" (${x.resta}/${x.p.estoqueMinimo} ${x.p.unidade}).`, 'alert', 'aviso'), 350 * (n + 1))
    );
    carregar();
  });

  // ---------- Inicialização ----------
  Icons.render();
  carregar();
  window.addEventListener(ProdutoService.EVENTO, carregar);
  if (params.get('novo') === '1') {
    history.replaceState(null, '', 'vendas.html');
    abrirNovaVenda();
  }
})();
