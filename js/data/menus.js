/**
 * Menus por perfil. Itens com `href` já estão implementados;
 * os demais mostram "em desenvolvimento".
 */
window.MENUS = {
  gerente: [
    { id: 'dashboard', rotulo: 'Dashboard', icone: 'dashboard', href: 'dashboard.html' },
    { id: 'produtos', rotulo: 'Produtos', icone: 'package', href: 'produtos.html' },
    { id: 'movimentacoes', rotulo: 'Movimentações de Estoque', icone: 'arrow-left-right' },
    { id: 'vendas', rotulo: 'Vendas', icone: 'cart' },
    { id: 'compras', rotulo: 'Compras / Entradas', icone: 'truck' },
    { id: 'notas', rotulo: 'Notas Fiscais', icone: 'file-text' },
    { id: 'caixa', rotulo: 'Fluxo de Caixa', icone: 'wallet' },
    { id: 'clientes', rotulo: 'Clientes', icone: 'users' },
    { id: 'fornecedores', rotulo: 'Fornecedores', icone: 'building' },
    { id: 'relatorios', rotulo: 'Relatórios', icone: 'chart' },
    { id: 'usuarios', rotulo: 'Usuários e Permissões', icone: 'user-cog' },
    { id: 'configuracoes', rotulo: 'Configurações', icone: 'settings' },
  ],
  usuario: [
    { id: 'dashboard', rotulo: 'Dashboard', icone: 'dashboard', href: 'dashboard.html' },
    { id: 'produtos', rotulo: 'Consultar Produtos', icone: 'package', href: 'produtos.html' },
    { id: 'movimentacoes', rotulo: 'Movimentações de Estoque', icone: 'arrow-left-right' },
    { id: 'vendas', rotulo: 'Vendas', icone: 'cart' },
    { id: 'notas', rotulo: 'Emissão de Notas Fiscais', icone: 'file-text' },
    { id: 'caixa', rotulo: 'Consultar Fluxo de Caixa', icone: 'wallet' },
    { id: 'clientes', rotulo: 'Consultar Clientes', icone: 'users' },
  ],
};
