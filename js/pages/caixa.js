(function () {
  const ctx = Layout.iniciar('caixa');
  if (!ctx) return;

  const { ehGerente } = ctx;
  const { escapar, moeda, toast, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  const ORIGENS = { venda: { rotulo: 'Venda', icone: 'cart' }, compra: { rotulo: 'Compra', icone: 'truck' }, manual: { rotulo: 'Manual', icone: 'pencil' } };
  UI.prepararModais();

  // Lançamento manual só para o gerente (permissão demonstrativa).
  if (ehGerente) {
    $('acoes-topo').innerHTML = `<button type="button" class="btn btn-primario" id="btn-novo">${Icons.svg('plus', 18)} Novo lançamento</button>`;
    $('btn-novo').addEventListener('click', abrirLancamento);
  } else {
    $('titulo').textContent = 'Consultar Fluxo de Caixa';
    $('acoes-topo').innerHTML = `<span class="selo-consulta">${Icons.svg('lock', 14)} Somente consulta</span>`;
  }

  // ---------- Resumo e histórico ----------
  const filtros = { busca: '', tipo: '' };
  let consulta = 0;
  async function carregar() {
    const n = ++consulta;
    let d;
    try {
      d = await Api.consultar('/api/financeiro', filtros);
    } catch (erro) {
      if (n === consulta) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consulta) return;
    renderKpis(d.resumo);
    renderTabela(d.lancamentos);
  }

  function renderKpis(r) {
    const cards = [
      { rotulo: 'Entradas', valor: moeda(r.entradas), icone: 'arrow-down-left', classe: 'positivo' },
      { rotulo: 'Saídas', valor: moeda(r.saidas), icone: 'arrow-up-right', classe: 'negativo' },
      { rotulo: 'Saldo', valor: moeda(r.saldo), icone: 'wallet', classe: r.saldo < 0 ? 'negativo' : 'positivo' },
      { rotulo: 'Saldo do mês', valor: moeda(r.saldoMes), icone: 'trending-up', classe: r.saldoMes < 0 ? 'negativo' : '' },
    ];
    $('mini-kpis').innerHTML = cards
      .map((c) => `<div class="mini-kpi ${c.classe || ''}"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${c.valor}</strong></div></div>`)
      .join('');
  }

  function renderTabela(lista) {
    $('contagem').textContent = `${lista.length} lançamento(s)`;
    $('vazio').hidden = lista.length > 0;
    $('tabela-historico').hidden = lista.length === 0;
    $('tabela').innerHTML = lista
      .map((l) => {
        const entrada = l.tipo === 'receita';
        const o = ORIGENS[l.origem];
        return `
        <tr>
          <td class="muted">${dataHora(l.data)}</td>
          <td>${escapar(l.descricao)}</td>
          <td class="muted">${escapar(l.categoria || '—')}</td>
          <td><span class="tag origem">${Icons.svg(o.icone, 13)} ${o.rotulo}</span></td>
          <td class="muted">${escapar(l.responsavel)}</td>
          <td class="${entrada ? 'valor-entrada' : 'valor-saida'}">${entrada ? '+' : '−'} ${moeda(l.valor)}</td>
        </tr>`;
      })
      .join('');
  }

  let debounce;
  $('filtro-busca').addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      filtros.busca = e.target.value.trim();
      carregar();
    }, 200);
  });
  $('filtro-tipo').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-valor]');
    if (!b) return;
    filtros.tipo = b.dataset.valor;
    document.querySelectorAll('#filtro-tipo button').forEach((x) => x.classList.toggle('ativo', x === b));
    carregar();
  });

  // ---------- Lançamento manual ----------
  const form = $('form-lancamento');
  function abrirLancamento() {
    form.reset();
    UI.limparErrosForm(form);
    const hoje = new Date();
    $('f-data').value = `${hoje.getFullYear()}-${String(hoje.getMonth() + 1).padStart(2, '0')}-${String(hoje.getDate()).padStart(2, '0')}`;
    UI.abrirModal($('modal-lancamento'), $('f-tipo'));
  }
  form.querySelectorAll('.input').forEach((el) => el.addEventListener('input', () => el.closest('.campo').classList.remove('invalido')));

  let salvando = false;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (salvando || !ehGerente) return;
    UI.limparErrosForm(form);
    salvando = true;
    $('btn-salvar').disabled = true;
    const dados = Object.fromEntries(['tipo', 'descricao', 'valor', 'categoria', 'data'].map((c) => [c, form.elements.namedItem(c).value]));
    const r = await Api.enviar('/api/financeiro', dados);
    salvando = false;
    $('btn-salvar').disabled = false;
    if (!r.ok) return UI.mostrarErrosForm(form, r);
    UI.fecharModais();
    toast(`${dados.tipo === 'receita' ? 'Entrada' : 'Saída'} de ${moeda(dados.valor)} registrada.`, 'check', 'sucesso');
    carregar();
  });

  Icons.render();
  carregar();
  window.addEventListener(ProdutoService.EVENTO, carregar);
})();
