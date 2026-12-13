(function () {
  const ctx = Layout.iniciar('dashboard');
  if (!ctx) return;

  const { sessao, ehGerente, menu } = ctx;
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
        { id: 'vendas', rotulo: 'Nova venda', icone: 'plus', classe: 'btn-primario', params: 'novo=1' },
      ];
  $('acoes-topo').innerHTML = acoes
    .map((a) => `<button type="button" class="btn ${a.classe}" data-modulo="${a.id}"${a.params ? ` data-params="${a.params}"` : ''}>${Icons.svg(a.icone, 18)} ${a.rotulo}</button>`)
    .join('');

  // ---------- Indicadores (calculados no banco via /api/dashboard) ----------
  function renderKpis(d, animar) {
    const r = d.estoque;
    const alertas = r.baixo + r.zerado;
    const vm = d.vendasMes;
    const kpis = [
      { rotulo: 'Produtos em estoque', valor: numero(r.unidades), icone: 'package', detalhe: `${r.skus} produtos cadastrados`, params: '' },
      { rotulo: 'Vendas do mês', valor: moeda(vm.total), icone: 'cart', detalhe: `${numero(vm.pedidos)} pedido(s)`, variacao: vm.variacao },
      {
        rotulo: 'Estoque baixo', valor: numero(alertas), icone: 'alert', alerta: alertas > 0, params: 'status=alerta',
        detalhe: alertas ? `${r.zerado} sem estoque · ${r.baixo} abaixo do mínimo` : 'Tudo dentro do mínimo',
      },
      ehGerente
        ? { rotulo: 'Valor em estoque', valor: moeda(r.valorCusto), icone: 'wallet', detalhe: `${moeda(r.valorVenda)} a preço de venda`, params: '' }
        : { rotulo: 'Movimentações hoje', valor: numero(d.movimentacoesHoje), icone: 'arrow-left-right', detalhe: 'Entradas e saídas de estoque' },
    ];

    $('kpis').innerHTML = kpis
      .map((k, i) => {
        let selo = `<span class="variacao vivo">● ao vivo</span>`;
        if (typeof k.variacao === 'number') {
          const pos = k.variacao >= 0;
          selo = `<span class="variacao ${pos ? 'pos' : 'neg'}">${Icons.svg(pos ? 'trending-up' : 'trending-down', 14)} ${pos ? '+' : ''}${String(k.variacao).replace('.', ',')}%</span>`;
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
          <div class="kpi-detalhe">${escapar(k.detalhe)}</div>
        </article>`;
      })
      .join('');
  }

  // ---------- Alertas de estoque ----------
  function renderAlertas(lista) {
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

  // ---------- Gráfico de vendas (vendas concluídas por mês) ----------
  function renderGrafico(meses) {
    const max = Math.max(0, ...meses.map((v) => v.valor));
    const mil = (v) => (v / 1000).toLocaleString('pt-BR', { maximumFractionDigits: 1 });
    $('grafico').innerHTML = meses
      .map(
        (v) => `
      <div class="barra-col">
        <div class="barra-trilho"><div class="barra" data-altura="${max ? (v.valor / max) * 100 : 0}"><span>R$ ${mil(v.valor)}k</span></div></div>
        <small>${v.mes}</small>
      </div>`
      )
      .join('');
    requestAnimationFrame(() =>
      setTimeout(() => document.querySelectorAll('.barra').forEach((b) => (b.style.height = b.dataset.altura + '%')), 150)
    );
  }

  // ---------- Últimas movimentações de estoque ----------
  function dataCurta(iso) {
    const d = new Date(iso);
    const hora = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
    const hoje = new Date();
    const ontem = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() - 1);
    if (d.toDateString() === hoje.toDateString()) return `Hoje, ${hora}`;
    if (d.toDateString() === ontem.toDateString()) return `Ontem, ${hora}`;
    return `${d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' })}, ${hora}`;
  }

  function renderMovimentacoes(lista) {
    if (!lista.length) {
      $('tabela-mov').innerHTML = `<tr><td colspan="5" class="muted">Nenhuma movimentação registrada.</td></tr>`;
      return;
    }
    $('tabela-mov').innerHTML = lista
      .map((m) => {
        const entrada = m.tipo === 'entrada';
        return `
      <tr title="${escapar(m.motivo)}">
        <td><span class="tag ${m.tipo}">${Icons.svg(entrada ? 'arrow-down-left' : 'arrow-up-right', 14)} ${entrada ? 'Entrada' : 'Saída'}</span></td>
        <td>${escapar(m.produto)}</td>
        <td>${numero(m.quantidade)}</td>
        <td class="muted">${escapar(m.responsavel)}</td>
        <td class="muted">${dataCurta(m.data)}</td>
      </tr>`;
      })
      .join('');
  }

  let primeiraCarga = true;
  async function carregar() {
    let d;
    try {
      d = await ProdutoService.dashboard();
    } catch (erro) {
      UI.toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    renderKpis(d, primeiraCarga);
    renderAlertas(d.alertas);
    renderMovimentacoes(d.movimentacoes);
    if (primeiraCarga) renderGrafico(d.vendasMensais);
    primeiraCarga = false;
  }

  // ---------- Atalhos ----------
  $('atalhos').innerHTML = menu
    .filter((i) => i.id !== 'dashboard')
    .slice(0, 6)
    .map((i) => `<button type="button" class="atalho" data-modulo="${i.id}">${Icons.svg(i.icone, 22)}<span>${i.rotulo}</span></button>`)
    .join('');

  carregar();

  // Acessibilidade: Enter nos KPIs clicáveis
  $('kpis').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && e.target.matches('.kpi.clicavel')) e.target.click();
  });

  // Busca os dados de novo quando os produtos mudarem ou a aba voltar a ficar visível
  window.addEventListener(ProdutoService.EVENTO, carregar);
})();
