/**
 * Relatórios (somente gerente): dados reais do banco, filtro de período,
 * exportação CSV (abre no Excel) e impressão / PDF pelo navegador.
 */
(function () {
  const ctx = Layout.iniciar('relatorios');
  if (!ctx) return;
  const { escapar, moeda, numero, toast, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);

  $('acoes-topo').innerHTML = `
    <button type="button" class="btn btn-contorno" id="btn-csv" disabled>${Icons.svg('download', 18)} Exportar CSV</button>
    <button type="button" class="btn btn-primario" id="btn-imprimir" disabled>${Icons.svg('printer', 18)} Imprimir / PDF</button>`;

  const TIPOS = ['produtos', 'estoque-baixo', 'vendas', 'compras', 'movimentacoes', 'financeiro'];
  const estado = { tipo: TIPOS.includes(params.get('tipo')) ? params.get('tipo') : 'produtos', inicio: '', fim: '' };
  let atual = null;
  let consulta = 0;

  function formatar(valor, formato) {
    if (valor === null || valor === undefined || valor === '') return '';
    if (formato === 'moeda') return moeda(valor);
    if (formato === 'numero') return numero(valor);
    if (formato === 'data') return dataHora(valor);
    return String(valor);
  }

  async function carregar() {
    const n = ++consulta;
    let r;
    try {
      r = await Api.consultar(`/api/relatorios/${estado.tipo}`, { inicio: estado.inicio, fim: estado.fim });
    } catch (erro) {
      if (n === consulta) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consulta) return;
    atual = r;
    render();
  }

  function render() {
    const r = atual;
    $('filtro-datas').hidden = !r.periodo;
    $('rel-titulo').textContent = `Relatório de ${r.titulo.charAt(0).toLowerCase()}${r.titulo.slice(1)}`;
    $('rel-descricao').textContent = [r.periodo ? `Período: ${r.periodoDescricao}` : '', r.descricao || '', `${r.linhas.length} registro(s)`]
      .filter(Boolean)
      .join(' · ');
    $('rel-gerado').textContent = `Gerado em ${dataHora(r.geradoEm)}`;

    $('mini-kpis').innerHTML = r.resumo
      .map((c) => `<div class="mini-kpi"><div class="kpi-icone">${Icons.svg(c.formato === 'moeda' ? 'wallet' : 'chart', 20)}</div><div><small>${escapar(c.rotulo)}</small><strong>${formatar(c.valor, c.formato) || '0'}</strong></div></div>`)
      .join('');

    const num = (c) => (c.formato === 'moeda' || c.formato === 'numero' ? ' class="num"' : '');
    $('rel-cabecalho').innerHTML = `<tr>${r.colunas.map((c) => `<th${num(c)}>${escapar(c.rotulo)}</th>`).join('')}</tr>`;
    $('tabela').innerHTML = r.linhas
      .map((l) => `<tr>${r.colunas.map((c) => `<td${num(c)}>${escapar(formatar(l[c.chave], c.formato))}</td>`).join('')}</tr>`)
      .join('');
    $('vazio').hidden = r.linhas.length > 0;
    $('tabela-historico').hidden = r.linhas.length === 0;
    $('btn-csv').disabled = $('btn-imprimir').disabled = false;
  }

  // ---------- CSV (separador ";" e vírgula decimal, como o Excel em português espera) ----------
  function csv() {
    const r = atual;
    const celula = (v, formato) => {
      let t = '';
      if (v !== null && v !== undefined) {
        if (formato === 'moeda' || formato === 'numero') t = String(v).replace('.', ',');
        else if (formato === 'data') t = dataHora(v);
        else t = String(v);
      }
      return /[";\n]/.test(t) ? `"${t.replace(/"/g, '""')}"` : t;
    };
    const linhas = [
      r.colunas.map((c) => celula(c.rotulo)).join(';'),
      ...r.linhas.map((l) => r.colunas.map((c) => celula(l[c.chave], c.formato)).join(';')),
    ];
    const blob = new Blob(['﻿' + linhas.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    const hoje = new Date().toISOString().slice(0, 10);
    a.href = URL.createObjectURL(blob);
    a.download = `relatorio-${r.tipo}-${hoje}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    toast(`CSV exportado: ${a.download}`, 'download', 'sucesso');
  }

  // ---------- Eventos ----------
  $('filtro-relatorio').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-valor]');
    if (!b) return;
    estado.tipo = b.dataset.valor;
    document.querySelectorAll('#filtro-relatorio button').forEach((x) => x.classList.toggle('ativo', x === b));
    carregar();
  });
  document.querySelectorAll('#filtro-relatorio button').forEach((x) => x.classList.toggle('ativo', x.dataset.valor === estado.tipo));

  ['f-inicio', 'f-fim'].forEach((id) =>
    $(id).addEventListener('change', () => {
      estado.inicio = $('f-inicio').value;
      estado.fim = $('f-fim').value;
      carregar();
    })
  );
  $('btn-limpar-datas').addEventListener('click', () => {
    $('f-inicio').value = $('f-fim').value = '';
    estado.inicio = estado.fim = '';
    carregar();
  });
  $('btn-csv').addEventListener('click', () => atual && csv());
  $('btn-imprimir').addEventListener('click', () => window.print());

  Icons.render();
  carregar();
})();
