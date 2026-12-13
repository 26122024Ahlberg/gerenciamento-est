/**
 * Comprovantes demonstrativos de venda e compra (SEM validade fiscal).
 * Funcionário vê e gera apenas comprovantes de venda (permissão demonstrativa).
 */
(function () {
  const ctx = Layout.iniciar('notas');
  if (!ctx) return;
  const { ehGerente } = ctx;
  const { escapar, moeda, numero, toast, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  UI.prepararModais();

  $('acoes-topo').innerHTML = `<button type="button" class="btn btn-primario" id="btn-gerar-novo">${Icons.svg('file-text', 18)} Gerar comprovante</button>`;
  $('btn-gerar-novo').addEventListener('click', abrirGerar);

  const filtros = { busca: '', tipo: ehGerente ? '' : 'venda' };
  if (!ehGerente) $('filtro-tipo').hidden = true;

  let consulta = 0;
  async function carregar() {
    const n = ++consulta;
    let docs, pend;
    try {
      [docs, pend] = await Promise.all([Api.consultar('/api/documentos', filtros), Api.consultar('/api/documentos/pendentes')]);
    } catch (erro) {
      if (n === consulta) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consulta) return;
    pendentes = pend;
    renderKpis(docs, pend);
    renderTabela(docs);
  }

  function renderKpis(docs, pend) {
    const semComprovante = pend.vendas.length + (ehGerente ? pend.compras.length : 0);
    const cards = [
      { rotulo: 'Comprovantes listados', valor: docs.length, icone: 'file-text' },
      { rotulo: 'De vendas', valor: docs.filter((d) => d.tipo === 'venda').length, icone: 'cart' },
      ehGerente
        ? { rotulo: 'De compras', valor: docs.filter((d) => d.tipo === 'compra').length, icone: 'truck' }
        : { rotulo: 'Valor total', valor: null, texto: moeda(docs.reduce((s, d) => s + d.total, 0)), icone: 'wallet' },
      { rotulo: 'Operações sem comprovante', valor: semComprovante, icone: 'alert', alerta: semComprovante > 0 },
    ];
    $('mini-kpis').innerHTML = cards
      .map((c) => `<div class="mini-kpi${c.alerta ? ' alerta' : ''}"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${c.texto || numero(c.valor)}</strong></div></div>`)
      .join('');
  }

  function renderTabela(docs) {
    $('contagem').textContent = `${docs.length} comprovante(s)`;
    $('vazio').hidden = docs.length > 0;
    $('tabela-historico').hidden = docs.length === 0;
    $('tabela').innerHTML = docs
      .map((d) => {
        const venda = d.tipo === 'venda';
        return `
        <tr>
          <td><code class="codigo">${d.numero}</code></td>
          <td><span class="tag ${venda ? 'saida' : 'entrada'}">${Icons.svg(venda ? 'cart' : 'truck', 13)} ${venda ? 'Venda' : 'Compra'}</span></td>
          <td>${venda ? 'Venda' : 'Compra'} #${d.operacaoId}</td>
          <td>${escapar(d.parte)}</td>
          <td class="muted">${dataHora(d.dataOperacao)}</td>
          <td class="muted">${dataHora(d.emitidoEm)}</td>
          <td><strong>${moeda(d.total)}</strong></td>
          <td class="col-acoes"><div class="acoes-linha"><a class="acao destaque" href="comprovante.html?id=${d.id}" title="Abrir / imprimir" aria-label="Abrir comprovante ${d.numero}">${Icons.svg('printer', 16)}</a></div></td>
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

  // ---------- Gerar comprovante ----------
  let pendentes = { vendas: [], compras: [] };
  const form = $('form-gerar');
  const opcao = (o) => `<option value="${o.tipo}:${o.id}">${o.tipo === 'venda' ? 'Venda' : 'Compra'} #${o.id} — ${escapar(o.parte)} — ${moeda(o.total)} (${dataHora(o.data)})</option>`;

  async function abrirGerar() {
    try {
      pendentes = await Api.consultar('/api/documentos/pendentes');
    } catch (erro) {
      return toast(erro.message, 'alert-circle', 'erro');
    }
    const compras = ehGerente ? pendentes.compras : [];
    if (!pendentes.vendas.length && !compras.length) {
      return toast('Todas as vendas e compras já possuem comprovante.', 'check', 'sucesso');
    }
    UI.limparErrosForm(form);
    $('f-operacao').innerHTML =
      (pendentes.vendas.length ? `<optgroup label="Vendas">${pendentes.vendas.map(opcao).join('')}</optgroup>` : '') +
      (compras.length ? `<optgroup label="Compras">${compras.map(opcao).join('')}</optgroup>` : '');
    $('gerar-info').textContent = `${pendentes.vendas.length + compras.length} operação(ões) sem comprovante`;
    UI.abrirModal($('modal-gerar'), $('f-operacao'));
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const [tipo, operacaoId] = $('f-operacao').value.split(':');
    if (!tipo) return UI.mostrarErrosForm(form, { mensagem: 'Selecione uma operação.' });
    $('btn-gerar').disabled = true;
    const r = await Api.requisitar('/api/documentos', { metodo: 'POST', corpo: { tipo, operacaoId: Number(operacaoId) } });
    $('btn-gerar').disabled = false;
    if (!r.ok) return UI.mostrarErrosForm(form, r);
    location.href = `comprovante.html?id=${r.dados.documento.id}`;
  });

  Icons.render();
  carregar();
})();
