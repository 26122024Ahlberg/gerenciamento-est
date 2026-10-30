/**
 * Dados fictícios do dashboard para módulos ainda não implementados
 * (vendas, notas, caixa, movimentações). Os indicadores de estoque
 * já são calculados a partir do módulo de Produtos (ProdutoService).
 */
window.DASHBOARD_MOCK = {
  vendasMes: { valor: 'R$ 87.450', variacao: 12.8, detalhe: '214 pedidos' },
  notasMes: { valor: '96', variacao: 8.4, detalhe: 'neste mês' },
  vendasMensais: [
    { mes: 'Abr', valor: 52 }, { mes: 'Mai', valor: 61 }, { mes: 'Jun', valor: 58 },
    { mes: 'Jul', valor: 70 }, { mes: 'Ago', valor: 66 }, { mes: 'Set', valor: 78 }, { mes: 'Out', valor: 87 },
  ],
  movimentacoes: [
    { tipo: 'entrada', produto: 'Teclado Mecânico K2', qtd: 40, responsavel: 'Ana R.', data: 'Hoje, 14:32' },
    { tipo: 'saida', produto: 'Monitor 24" Full HD', qtd: 6, responsavel: 'Carlos M.', data: 'Hoje, 11:08' },
    { tipo: 'saida', produto: 'Mouse sem fio M330', qtd: 15, responsavel: 'Carlos M.', data: 'Ontem, 17:45' },
    { tipo: 'entrada', produto: 'Cabo HDMI 2m', qtd: 120, responsavel: 'Ana R.', data: 'Ontem, 09:20' },
    { tipo: 'saida', produto: 'Headset Pro X', qtd: 4, responsavel: 'Julia S.', data: '21/10, 16:10' },
  ],
};
