(function () {
  const ctx = Layout.iniciar('movimentacoes');
  if (!ctx) return;

  const { escapar, numero, toast, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  const ORIGEM_ICONE = { venda: 'cart', compra: 'truck', ajuste: 'pencil' };

  $('acoes-topo').innerHTML = `<span class="selo-consulta">${Icons.svg('lock', 14)} Somente consulta</span>`;

  const filtros = { busca: '', tipo: '', origem: '' };
  let consulta = 0;

  async function carregar() {
    const n = ++consulta;
    let d;
    try {
      d = await Api.consultar('/api/movimentacoes', filtros);
    } catch (erro) {
      if (n === consulta) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consulta) return;
    renderKpis(d.resumo);
    renderTabela(d.movimentacoes);
  }

  function renderKpis(r) {
    const cards = [
      { rotulo: 'Unidades que entraram', valor: numero(r.entradas), icone: 'arrow-down-left', classe: 'positivo' },
      { rotulo: 'Unidades que saíram', valor: numero(r.saidas), icone: 'arrow-up-right' },
      { rotulo: 'Movimentações hoje', valor: numero(r.hoje), icone: 'arrow-left-right' },
      { rotulo: 'Total de registros', valor: numero(r.total), icone: 'file-text' },
    ];
    $('mini-kpis').innerHTML = cards
      .map((c) => `<div class="mini-kpi ${c.classe || ''}"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${c.valor}</strong></div></div>`)
      .join('');
  }

  function renderTabela(lista) {
    $('contagem').textContent = `Exibindo ${lista.length} movimentação(ões)${lista.length === 500 ? ' (as 500 mais recentes)' : ''}`;
    $('vazio').hidden = lista.length > 0;
    $('tabela-historico').hidden = lista.length === 0;
    $('tabela').innerHTML = lista
      .map((m) => {
        const entrada = m.tipo === 'entrada';
        return `
        <tr>
          <td class="muted">${dataHora(m.data)}</td>
          <td><span class="tag ${m.tipo}">${Icons.svg(entrada ? 'arrow-down-left' : 'arrow-up-right', 14)} ${entrada ? 'Entrada' : 'Saída'}</span></td>
          <td><div class="produto-nome">${escapar(m.produto)}</div><small class="muted">${escapar(m.codigo)}</small></td>
          <td><strong>${entrada ? '+' : '−'}${numero(m.quantidade)}</strong> <small class="muted">${escapar(m.unidade)}</small></td>
          <td class="muted">${numero(m.saldoAnterior)} → ${numero(m.saldoPosterior)}</td>
          <td><span class="tag origem">${Icons.svg(ORIGEM_ICONE[m.origem], 13)} ${escapar(m.origemDescricao)}</span></td>
          <td class="muted">${escapar(m.responsavel)}</td>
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
  $('filtro-origem').addEventListener('change', (e) => {
    filtros.origem = e.target.value;
    carregar();
  });
  $('filtro-tipo').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-valor]');
    if (!b) return;
    filtros.tipo = b.dataset.valor;
    document.querySelectorAll('#filtro-tipo button').forEach((x) => x.classList.toggle('ativo', x === b));
    carregar();
  });

  Icons.render();
  carregar();
  window.addEventListener(ProdutoService.EVENTO, carregar);
})();
