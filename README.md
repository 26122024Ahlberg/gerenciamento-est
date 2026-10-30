# Vértice ERP — Sistema de Gerenciamento Empresarial

Projeto acadêmico: estoque, vendas, compras, notas fiscais e fluxo de caixa.

## Como executar
Abra `index.html` no navegador (ou use a extensão **Live Server** do VS Code).
Não precisa instalar nada.

## Contas de demonstração
| Perfil  | Usuário       | E-mail                    | Senha      |
|---------|---------------|---------------------------|------------|
| Gerente | `admin`       | admin@vertice.com         | `admin123` |
| Usuário | `funcionario` | funcionario@vertice.com   | `func123`  |

## Estrutura
```
index.html              Tela 1 — Seleção de perfil
login.html              Tela 2 — Login (?perfil=gerente | usuario)
dashboard.html          Tela 3 — Dashboard / menu principal
produtos.html           Módulo de Produtos (cadastro, consulta, edição, exclusão)
css/style.css           Identidade visual (tema escuro + roxo)
js/icons.js             Ícones SVG embutidos
js/ui.js                Utilitários de interface (toast, moeda, escape de HTML)
js/layout.js            Menu lateral + barra superior comuns às telas internas
js/data/produtos-seed.js Produtos de exemplo da primeira execução
js/services/produto-service.js CRUD, validação, alertas e permissões de produtos ← trocar pela API
js/data/contas-demo.js  Contas de demonstração  ← trocar pelo banco
js/data/menus.js        Menus por perfil
js/data/dashboard-mock.js Dados fictícios do dashboard ← trocar pelo banco
js/services/auth-service.js Autenticação simulada ← ponto de integração com a API
js/pages/*.js           Lógica de cada tela
```

## Módulo de Produtos
- **Gerente:** cadastra, edita, exclui, consulta e pode "Restaurar demo" (volta aos produtos de exemplo).
- **Funcionário:** apenas consulta e visualiza detalhes ("Consultar Produtos").
- Pesquisa por nome, código, categoria ou fornecedor; filtros por categoria e situação.
- Validação: campos obrigatórios, código único, venda ≥ custo, quantidades inteiras.
- **Alertas automáticos:** produto com quantidade ≤ estoque mínimo fica "Estoque baixo"
  (ou "Sem estoque" se zerado). Aparece em aviso ao salvar, faixa na tela, contador no menu,
  sino de notificações e no dashboard.
- O dashboard calcula unidades em estoque, itens em alerta e valor em estoque a partir dos produtos,
  e atualiza na hora (inclusive se a alteração for feita em outra aba).
- Dados salvos no `localStorage` (chave `vertice.produtos`). Vendas, notas e movimentações do
  dashboard ainda são fictícias até seus módulos serem criados.

## Regras de acesso
- Escolher o perfil na tela inicial **não** dá permissão: só define qual tipo de conta é esperado.
- O login só é aceito se a conta pertencer ao perfil selecionado.
- O perfil da sessão vem da conta autenticada, e o dashboard monta o menu a partir dele.
- "Lembrar acesso" salva a sessão no `localStorage`; sem a opção, ela fica no `sessionStorage` e acaba ao fechar a aba.

> Observação: como tudo roda no navegador, essa verificação é apenas uma simulação.
> Na integração com o banco, a autenticação e as permissões devem ser validadas no servidor.
