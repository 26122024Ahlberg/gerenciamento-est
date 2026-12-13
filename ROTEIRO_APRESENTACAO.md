# Roteiro de apresentação — Vértice ERP (≈ 10 minutos)

**Antes de começar:**
1. Faça um backup do banco (comando na seção "Backup e restauração" do README).
2. No Terminal, `cd` para a pasta do projeto e `.venv/bin/python app.py`. Se uma versão antiga estiver
   rodando, o `app.py` a substitui sozinho. Reinicie o servidor depois de qualquer atualização do código.
3. Abra **http://127.0.0.1:5050**. Deixe o README aberto para mostrar a estrutura do banco, se pedirem.
4. Ensaie o roteiro uma vez no navegador: a interface não tem testes automatizados.

## 1. Abertura (1 min)
- Objetivo: controle de estoque integrado a vendas, compras e caixa.
- Tecnologias: HTML/CSS/JavaScript no front-end, Python + Flask na API, SQLite como banco.
- Os dados ficam gravados no banco e continuam lá depois de reiniciar o sistema.

## 2. Perfis e permissões (1 min)
- Tela inicial → **Gerente** → login `admin` / `admin123`.
- Mostrar o menu completo do gerente. Comentar que o funcionário (`funcionario` / `func123`) tem um
  menu reduzido, telas de consulta e não vê preço de custo.
- O login é validado **no servidor**: a senha fica com hash no banco, a sessão é um cookie assinado e o
  servidor recusa (HTTP 403) operações de gerente feitas por um funcionário, mesmo fora das telas.
  Escolher o perfil errado na tela inicial não dá acesso: o servidor confere o perfil da conta.
- Se pedirem: após 5 senhas erradas em 5 minutos o login é bloqueado temporariamente, e "Sair" invalida
  o cookie da sessão.

## 3. Dashboard (1 min)
- Indicadores calculados no banco: unidades e valor em estoque, alertas de estoque baixo, vendas do mês,
  gráfico mensal e últimas movimentações.

## 4. Produtos e alerta de estoque (1 min)
- **Produtos** → pesquisar "memoria" (encontra "Memória", sem acento).
- Mostrar a faixa de alerta e o contador no menu (SSD e Memória RAM abaixo do mínimo).
- O botão "Restaurar demo" só funciona enquanto não há vendas nem compras. Depois da venda do passo 6
  ele recusa com uma explicação: voltar as quantidades deixaria o estoque inconsistente com o caixa.

## 5. Cadastros (1 min)
- **Clientes** → "Novo cliente": tentar salvar vazio (campos obrigatórios), depois cadastrar
  (ex.: Maria Souza, CPF 529.982.247-25, telefone 11 98765-4321).
- **Fornecedores** → mostrar que "ConectaBR" não pode ser excluído (tem produtos vinculados).

## 6. Venda (2 min)
- **Vendas** → "Nova venda": cliente Maria Souza, 2× Teclado Mecânico, total calculado na hora.
- Tentar adicionar 10 SSD (só há 3): a tela bloqueia por estoque insuficiente.
- Registrar a venda. Mostrar:
  - **Produtos**: estoque do teclado caiu 2;
  - **Movimentações**: saída com origem "Venda #";
  - **Fluxo de Caixa**: entrada da venda.
- Explicar: tudo isso é gravado numa única transação — ou grava tudo, ou nada.

## 7. Compra (1 min)
- **Compras** → "Nova compra": produto Memória RAM (estava sem estoque), fornecedor sugerido
  automaticamente, 20 unidades. Registrar.
- O alerta da Memória RAM some; o caixa mostra a saída; a movimentação aparece como "Compra #".

## 8. Comprovante (1 min)
- Em **Vendas**, clicar no ícone de comprovante da venda feita → abre o comprovante.
- Destacar o aviso **"Documento demonstrativo - sem validade fiscal"** (não é NF-e, não há SEFAZ).
- "Imprimir / Salvar PDF" → no destino da impressão escolher "Salvar como PDF".

## 9. Relatórios (1 min)
- **Relatórios** → Vendas → filtrar o período de hoje. Mostrar o resumo.
- "Exportar CSV" (abre no Excel) e "Imprimir / PDF".

## 10. Encerramento (30 s)
- Persistência: parar o servidor (`Ctrl+C`), iniciar de novo e mostrar que a venda continua lá.
- Testes automatizados: `.venv/bin/python -m unittest discover -s tests -v` → **64 testes** (41 da versão
  auditada + 14 de regressão das correções + 9 de promoção/rebaixamento de cargo), todos com banco temporário (≈ 1,5 min).
- Limitações e próximos passos (situação real): cancelamento/estorno de vendas e compras; entrada/saída
  avulsa de estoque com motivo; edição de lançamentos do caixa; permissões configuráveis por usuário;
  recuperação de senha por e-mail; NF-e real (hoje o comprovante é demonstrativo, sem validade fiscal);
  testes automatizados da interface.

## Perguntas prováveis
- **Por que a exclusão de produto/cliente/fornecedor às vezes é bloqueada?** Para preservar o histórico:
  o banco usa chaves estrangeiras com `RESTRICT` e a API responde 409 explicando o vínculo.
- **Como o estoque nunca fica negativo?** A baixa usa `UPDATE ... WHERE quantidade >= ?` dentro de uma
  transação `BEGIN IMMEDIATE`, e a tabela tem `CHECK (quantidade >= 0)`.
- **Onde ficam os dados?** `database/estoque.db` (SQLite). Esquema em `backend/schema.sql`.
- **E se digitarem um valor absurdo?** O servidor valida limites (ex.: até 1.000.000 unidades por item) e
  responde 400 com mensagem; nunca grava nada nem dá erro 500.
- **E o backup?** Cópia do arquivo `.db` com a API de backup do SQLite; restauração testada (README).
