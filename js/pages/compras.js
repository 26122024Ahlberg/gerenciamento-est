(function () {
  const ctx = Layout.iniciar('compras'); // só existe no menu do gerente
  if (!ctx) return;

  const { escapar, moeda, numero, toast, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  UI.prepararModais();

  $('acoes-topo').innerHTML = `<button type="button" class="btn btn-primario" id="btn-novo">${Icons.svg('plus', 18)} Nova compra</button>`;
  $('btn-novo').addEventListener('click', abrirNovaCompra);

  // ---------- Histórico ----------
  let busca = '';
  let consulta = 0;
  async function carregar() {
    const n = ++consulta;
    let d;
    try {
      d = await Api.consultar('/api/compras', { busca });
    } catch (erro) {
      if (n === consulta) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consulta) return;
    renderKpis(d.resumo);
    renderTabela(d.compras);
  }

  function renderKpis(r) {
    const cards = [
      { rotulo: 'Compras no mês', valor: moeda(r.mesTotal), icone: 'truck' },
      { rotulo: 'Pedidos de compra (mês)', valor: numero(r.mesQtd), icone: 'file-text' },
      { rotulo: 'Unidades recebidas (mês)', valor: numero(r.mesUnidades), icone: 'package' },
      { rotulo: 'Fornecedores', valor: numero(r.fornecedores), icone: 'building' },
    ];
    $('mini-kpis').innerHTML = cards
      .map((c) => `<div class="mini-kpi"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${c.valor}</strong></div></div>`)
      .join('');
  }

  function renderTabela(compras) {
    $('contagem').textContent = `${compras.length} compra(s)${busca ? ' encontrada(s)' : ' registrada(s)'}`;
    $('vazio').hidden = compras.length > 0;
    $('tabela-historico').hidden = compras.length === 0;
    $('tabela').innerHTML = compras
      .map((c) => {
        const qtd = c.itens.reduce((s, i) => s + i.quantidade, 0);
        const resumo = c.itens.map((i) => `${i.quantidade}× ${escapar(i.produto)} (${moeda(i.custoUnitario)})`).join(' · ');
        return `
        <tr>
          <td><code class="codigo">#${c.id}</code></td>
          <td class="muted">${dataHora(c.data)}</td>
          <td>${escapar(c.fornecedor)}</td>
          <td>${escapar(c.numeroNota || '—')}</td>
          <td>${numero(qtd)} un.<span class="itens-resumo">${resumo}</span></td>
          <td class="muted">${escapar(c.responsavel || '—')}</td>
          <td><strong>${moeda(c.total)}</strong></td>
          <td class="col-acoes"><div class="acoes-linha">${botaoComprovante(c)}</div></td>
        </tr>`;
      })
      .join('');
  }

  // Comprovante demonstrativo: abre o existente ou gera um novo.
  function botaoComprovante(c) {
    return c.documentoId
      ? `<a class="acao destaque" href="comprovante.html?id=${c.documentoId}&voltar=compras" title="Abrir comprovante" aria-label="Abrir comprovante da compra ${c.id}">${Icons.svg('printer', 16)}</a>`
      : `<button type="button" class="acao" data-comprovante="${c.id}" title="Gerar comprovante" aria-label="Gerar comprovante da compra ${c.id}">${Icons.svg('file-text', 16)}</button>`;
  }
  $('tabela').addEventListener('click', async (e) => {
    const b = e.target.closest('[data-comprovante]');
    if (!b) return;
    b.disabled = true;
    const r = await Api.requisitar('/api/documentos', { metodo: 'POST', corpo: { tipo: 'compra', operacaoId: Number(b.dataset.comprovante) } });
    b.disabled = false;
    if (!r.ok) return toast(r.mensagem, 'alert-circle', 'erro');
    location.href = `comprovante.html?id=${r.dados.documento.id}&voltar=compras`;
  });

  let debounce;
  $('filtro-busca').addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      busca = e.target.value.trim();
      carregar();
    }, 200);
  });

  // ---------- Nova compra ----------
  const modal = $('modal-compra');
  const form = $('form-operacao');
  let produtos = [];
  let itens = []; // { produtoId, quantidade, custoUnitario }
  const produtoPorId = (id) => produtos.find((p) => p.id === Number(id));

  async function abrirNovaCompra() {
    let fornecedores;
    try {
      [produtos, fornecedores] = await Promise.all([ProdutoService.listar(), Api.consultar('/api/fornecedores')]);
    } catch (erro) {
      return toast(erro.message, 'alert-circle', 'erro');
    }
    $('f-produto').innerHTML =
      '<option value="">Selecione um produto...</option>' +
      produtos.map((p) => `<option value="${p.id}">${escapar(p.nome)} (${escapar(p.codigo)}) — estoque: ${p.quantidade} ${escapar(p.unidade)}</option>`).join('');
    $('f-fornecedor').innerHTML =
      '<option value="">Selecione o fornecedor...</option>' +
      fornecedores.map((f) => `<option value="${f.id}">${escapar(f.nome)}${f.documentoFormatado ? ` — ${escapar(f.documentoFormatado)}` : ''}</option>`).join('');
    if (!fornecedores.length) toast('Nenhum fornecedor cadastrado. Cadastre em "Fornecedores".', 'alert', 'aviso');
    form.reset();
    UI.limparErrosForm(form);
    $('f-qtd').value = 1;
    itens = [];
    renderItens();
    UI.abrirModal(modal, $('f-fornecedor'));
    $('f-fornecedor').addEventListener('change', () => $('f-fornecedor').closest('.campo').classList.remove('invalido'), { once: true });
  }

  // Sugere o custo cadastrado do produto (pode ser alterado).
  $('f-produto').addEventListener('change', () => {
    const p = produtoPorId($('f-produto').value);
    $('f-custo').value = p ? p.precoCusto.toFixed(2) : '';
    const fornecedor = $('f-fornecedor');
    if (p && p.fornecedorId && !fornecedor.value) fornecedor.value = String(p.fornecedorId);
  });

  const erroItem = (msg) => UI.mostrarErrosForm(form, { mensagem: msg });

  $('btn-adicionar-item').addEventListener('click', () => {
    UI.limparErrosForm(form);
    const p = produtoPorId($('f-produto').value);
    const qtd = Number($('f-qtd').value);
    const custo = Number(String($('f-custo').value).replace(',', '.'));
    if (!p) return erroItem('Selecione um produto.');
    if (!Number.isInteger(qtd) || qtd <= 0) return erroItem('A quantidade deve ser um número inteiro maior que zero.');
    if ($('f-custo').value === '' || !(custo >= 0)) return erroItem('Informe um custo unitário válido.');
    const custoUnitario = Math.round(custo * 100) / 100;
    const existente = itens.find((i) => i.produtoId === p.id && i.custoUnitario === custoUnitario);
    if (existente) existente.quantidade += qtd;
    else itens.push({ produtoId: p.id, quantidade: qtd, custoUnitario });
    $('f-qtd').value = 1;
    $('f-produto').value = '';
    $('f-custo').value = '';
    renderItens();
    $('f-produto').focus();
  });

  function renderItens() {
    let total = 0;
    $('itens').innerHTML = itens
      .map((i, idx) => {
        const p = produtoPorId(i.produtoId);
        const subtotal = i.custoUnitario * i.quantidade;
        total += subtotal;
        return `
        <tr>
          <td>${escapar(p.nome)} <small class="muted">${escapar(p.codigo)}</small></td>
          <td>${numero(i.quantidade)}</td>
          <td>${moeda(i.custoUnitario)}</td>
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
    if (!$('f-fornecedor').value) return UI.mostrarErrosForm(form, { mensagem: 'Selecione o fornecedor.', erros: { fornecedorId: 'Selecione o fornecedor.' } });
    if (!itens.length) return erroItem('Adicione pelo menos um produto à compra.');

    salvando = true;
    $('btn-salvar').disabled = true;
    const r = await Api.enviar('/api/compras', {
      fornecedorId: Number($('f-fornecedor').value),
      numeroNota: $('f-nota').value,
      observacao: $('f-observacao').value,
      itens,
    });
    salvando = false;
    $('btn-salvar').disabled = false;
    if (!r.ok) return UI.mostrarErrosForm(form, r);

    UI.fecharModais();
    toast(`Compra #${r.compra.id} registrada: ${moeda(r.compra.total)}. Estoque atualizado.`, 'check', 'sucesso');
    carregar();
  });

  // ---------- Inicialização ----------
  Icons.render();
  carregar();
  window.addEventListener(ProdutoService.EVENTO, carregar);
})();
