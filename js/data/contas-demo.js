/**
 * Atalhos de preenchimento da tela de login (apresentação).
 * NÃO são usados para autenticar: o login é validado no servidor, contra a tabela `usuarios`
 * (senhas com hash). Estas são as duas contas iniciais criadas pelo backend.
 */
window.CONTAS_DEMO = [
  {
    id: 1,
    nome: 'Ana Ribeiro',
    usuario: 'admin',
    email: 'admin@vertice.com',
    senha: 'admin123',
    perfil: 'gerente',
    cargo: 'Gerente Administrativa',
  },
  {
    id: 2,
    nome: 'Carlos Mendes',
    usuario: 'funcionario',
    email: 'funcionario@vertice.com',
    senha: 'func123',
    perfil: 'usuario',
    cargo: 'Operador de Estoque',
  },
];
