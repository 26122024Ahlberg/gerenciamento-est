/**
 * Menus por perfil. Itens com `href` já estão implementados;
 * os demais mostram "em desenvolvimento". Páginas fora do menu do perfil redirecionam ao dashboard.
 */
window.MENUS = {
  gerente: [
    { id: 'dashboard', rotulo: 'Dashboard', icone: 'dashboard', href: 'dashboard.html' },
    { id: 'produtos', rotulo: 'Produtos', icone: 'package', href: 'produtos.html' },
    { id: 'movimentacoes', rotulo: 'Movimentações de Estoque', icone: 'arrow-left-right', href: 'movimentacoes.html' },
    { id: 'vendas', rotulo: 'Vendas', icone: 'cart', href: 'vendas.html' },
    { id: 'compras', rotulo: 'Compras / Entradas', icone: 'truck', href: 'compras.html' },
    { id: 'notas', rotulo: 'Comprovantes', icone: 'file-text', href: 'notas.html' },
    { id: 'caixa', rotulo: 'Fluxo de Caixa', icone: 'wallet', href: 'caixa.html' },
    { id: 'clientes', rotulo: 'Clientes', icone: 'users', href: 'clientes.html' },
    { id: 'fornecedores', rotulo: 'Fornecedores', icone: 'building', href: 'fornecedores.html' },
    { id: 'relatorios', rotulo: 'Relatórios', icone: 'chart', href: 'relatorios.html' },
    { id: 'usuarios', rotulo: 'Usuários e Permissões', icone: 'user-cog', href: 'usuarios.html' },
    { id: 'configuracoes', rotulo: 'Configurações', icone: 'settings', href: 'configuracoes.html' },
  ],
  usuario: [
    { id: 'dashboard', rotulo: 'Dashboard', icone: 'dashboard', href: 'dashboard.html' },
    { id: 'produtos', rotulo: 'Consultar Produtos', icone: 'package', href: 'produtos.html' },
    { id: 'movimentacoes', rotulo: 'Movimentações de Estoque', icone: 'arrow-left-right', href: 'movimentacoes.html' },
    { id: 'vendas', rotulo: 'Vendas', icone: 'cart', href: 'vendas.html' },
    { id: 'notas', rotulo: 'Comprovantes de Venda', icone: 'file-text', href: 'notas.html' },
    { id: 'caixa', rotulo: 'Consultar Fluxo de Caixa', icone: 'wallet', href: 'caixa.html' },
    { id: 'clientes', rotulo: 'Consultar Clientes', icone: 'users', href: 'clientes.html' },
  ],
};
