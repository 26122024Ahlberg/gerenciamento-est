(function () {
  const ctx = Layout.iniciar('dashboard');
  if (!ctx) return;

  const { sessao, ehGerente, menu } = ctx;
  const dados = window.DASHBOARD_MOCK;
  const $ = (id) => document.getElementById(id);
  const { escapar, moeda, numero } = UI;

  // ---------- Saudação ----------
  const hora = new Date().getHours();
  const periodo = hora < 12 ? 'Bom dia' : hora < 18 ? 'Boa tarde' : 'Boa noite';
  $('saudacao').textContent = `${periodo}, ${sessao.nome.split(' ')[0]}`;
  const hoje = new Date().toLocaleDateString('pt-BR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
  $('data-hoje').textContent = `${hoje.charAt(0).toUpperCase() + hoje.slice(1)} · Visão geral da operação`;

  // ---------- Ações do topo ----------
  const acoes = ehGerente
    ? [
        { id: 'relatorios', rotulo: 'Relatórios', icone: 'chart', classe: 'btn-contorno' },
        { id: 'produtos', rotulo: 'Novo produto', icone: 'plus', classe: 'btn-primario', params: 'novo=1' },
      ]
    : [
        { id: 'produtos', rotulo: 'Consultar estoque', icone: 'search', classe: 'btn-contorno' },
        { id: 'vendas', rotulo: 'Nova venda', icone: 'plus', classe: 'btn-primario' },
      ];
  $('acoes-topo').innerHTML = acoes
    .map((a) => `<button type="button" class="btn ${a.classe}" data-modulo="${a.id}"${a.params ? ` data-params="${a.params}"` : ''}>${Icons.svg(a.icone, 18)} ${a.rotulo}</button>`)
    .join('');

  // ---------- Indicadores (estoque calculado a partir dos produtos) ----------
  function renderKpis(animar) {
    const r = ProdutoService.resumo();
    const alertas = r.baixo + r.zerado;
    const kpis = [
      { rotulo: 'Produtos em estoque', valor: numero(r.unidades), icone: 'package', detalhe: `${r.skus} produtos cadastrados`, ao_vivo: true, params: '' },
      { rotulo: 'Vendas do mês', valor: dados.vendasMes.valor, icone: 'cart', detalhe: dados.vendasMes.detalhe, variacao: dados.vendasMes.variacao },
      {
        rotulo: 'Estoque baixo', valor: numero(alertas), icone: 'alert', ao_vivo: true, alerta: alertas > 0, params: 'status=alerta',
        detalhe: alertas ? `${r.zerado} sem estoque · ${r.baixo} abaixo do mínimo` : 'Tudo dentro do mínimo',
      },
      ehGerente
        ? { rotulo: 'Valor em estoque', valor: moeda(r.valorCusto), icone: 'wallet', detalhe: `${moeda(r.valorVenda)} a preço de venda`, ao_vivo: true, params: '' }
        : { rotulo: 'Notas emitidas', valor: dados.notasMes.valor, icone: 'file-text', detalhe: dados.notasMes.detalhe, variacao: dados.notasMes.variacao },
    ];

    $('kpis').innerHTML = kpis
      .map((k, i) => {
        let selo = '';
        if (k.ao_vivo) selo = `<span class="variacao vivo">● ao vivo</span>`;
        else {
          const pos = k.variacao >= 0;
          selo = `<span class="variacao ${pos ? 'pos' : 'neg'}">${Icons.svg(pos ? 'trending-up' : 'trending-down', 14)} ${pos ? '+' : ''}${k.variacao}%</span>`;
        }
        const clicavel = k.params !== undefined;
        return `
        <article class="card kpi${animar ? ` anim d${i + 1}` : ''}${k.alerta ? ' alerta' : ''}${clicavel ? ' clicavel' : ''}"
          ${clicavel ? `data-modulo="produtos" data-params="${k.params}" tabindex="0" role="link"` : ''}>
          <div class="kpi-topo">
            <div class="kpi-icone">${Icons.svg(k.icone, 22)}</div>
            ${selo}
          </div>
          <div class="kpi-rotulo">${k.rotulo}</div>
          <div class="kpi-valor">${k.valor}</div>
          <div class="kpi-detalhe">${k.detalhe}</div>
        </article>`;
      })
      .join('');
  }

  // ---------- Alertas de estoque ----------
  function renderAlertas() {
    const lista = ProdutoService.alertas().slice(0, 5);
    if (!lista.length) {
      $('lista-baixo').innerHTML = `<div class="vazio pequeno">${Icons.svg('check', 28)}<p>Nenhum produto abaixo do estoque mínimo.</p></div>`;
      return;
    }
    $('lista-baixo').innerHTML = lista
      .map((p) => {
        const pct = p.estoqueMinimo ? Math.min(100, (p.quantidade / p.estoqueMinimo) * 100) : 0;
        const zerado = ProdutoService.status(p) === 'zerado';
        return `
        <div>
          <div class="item-baixo-topo">
            <span>${escapar(p.nome)}${zerado ? ' <span class="tag zerado mini">Sem estoque</span>' : ''}</span>
            <small>${p.quantidade} / ${p.estoqueMinimo} ${escapar(p.unidade)}</small>
          </div>
          <div class="progresso"><div data-largura="${pct}"></div></div>
        </div>`;
      })
      .join('');
    requestAnimationFrame(() =>
      setTimeout(() => document.querySelectorAll('[data-largura]').forEach((b) => (b.style.width = b.dataset.largura + '%')), 100)
    );
  }

  // ---------- Gráfico de vendas (fictício até o módulo de Vendas) ----------
  const max = Math.max(...dados.vendasMensais.map((v) => v.valor));
  $('grafico').innerHTML = dados.vendasMensais
    .map(
      (v) => `
      <div class="barra-col">
        <div class="barra-trilho"><div class="barra" data-altura="${(v.valor / max) * 100}"><span>R$ ${v.valor}k</span></div></div>
        <small>${v.mes}</small>
      </div>`
    )
    .join('');

  // ---------- Movimentações (fictício até o módulo de Movimentações) ----------
  $('tabela-mov').innerHTML = dados.movimentacoes
    .map((m) => {
      const entrada = m.tipo === 'entrada';
      return `
      <tr>
        <td><span class="tag ${m.tipo}">${Icons.svg(entrada ? 'arrow-down-left' : 'arrow-up-right', 14)} ${entrada ? 'Entrada' : 'Saída'}</span></td>
        <td>${escapar(m.produto)}</td>
        <td>${m.qtd}</td>
        <td class="muted">${escapar(m.responsavel)}</td>
        <td class="muted">${m.data}</td>
      </tr>`;
    })
    .join('');

  // ---------- Atalhos ----------
  $('atalhos').innerHTML = menu
    .filter((i) => i.id !== 'dashboard')
    .slice(0, 6)
    .map((i) => `<button type="button" class="atalho" data-modulo="${i.id}">${Icons.svg(i.icone, 22)}<span>${i.rotulo}</span></button>`)
    .join('');

  renderKpis(true);
  renderAlertas();

  requestAnimationFrame(() =>
    setTimeout(() => document.querySelectorAll('.barra').forEach((b) => (b.style.height = b.dataset.altura + '%')), 150)
  );

  // Acessibilidade: Enter nos KPIs clicáveis
  $('kpis').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.target.matches('.kpi.clicavel')) e.target.click();
  });

  // Recalcula quando os produtos mudarem (inclusive em outra aba)
  window.addEventListener(ProdutoService.EVENTO, () => {
    renderKpis(false);
    renderAlertas();
  });
})();
