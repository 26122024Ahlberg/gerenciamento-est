# Vértice ERP — Sistema de Gerenciamento de Estoque

Projeto acadêmico de um sistema web de gestão para pequenas empresas: produtos e estoque, vendas,
compras, clientes, fornecedores, fluxo de caixa, comprovantes demonstrativos e relatórios.

## Objetivo
Controlar o estoque de forma integrada às operações da empresa: cada venda baixa o estoque e gera
uma entrada no caixa; cada compra aumenta o estoque e gera uma saída no caixa; toda alteração de
quantidade fica registrada como movimentação. Os dados ficam salvos em um banco SQLite e continuam
disponíveis depois de fechar e abrir o sistema.

## Tecnologias
| Camada | Tecnologia |
|--------|-----------|
| Front-end | HTML5, CSS3 (tema escuro preto e roxo), JavaScript puro (sem frameworks), `fetch()` |
| Back-end | Python 3.9+ com Flask 3.1 (API REST + páginas na mesma origem) |
| Banco de dados | SQLite 3 (arquivo `database/estoque.db`), com chaves estrangeiras e transações |
| Testes | `unittest` (Python), banco temporário |

Única dependência externa: **Flask** (`requirements.txt`).

## Como instalar e executar (macOS)
Requer Python 3.9 ou superior. No Terminal, na pasta do projeto:

```bash
cd "/Users/ahlberg/Documents/Projeto gerenciamento de estoque "   # o nome da pasta termina com espaço
python3 -m venv .venv                       # só na primeira vez
.venv/bin/pip install -r requirements.txt   # só na primeira vez
.venv/bin/python app.py
```

Acesse **http://127.0.0.1:5050**. Para parar: `Ctrl+C`.
(Opcional: `source .venv/bin/activate` e depois `python app.py`.)

> Abra sempre pelo endereço acima. Abrir os `.html` direto (file://) ou pelo Live Server não funciona,
> porque as páginas dependem da API Flask.
> A porta 5050 evita conflito com o AirPlay do macOS (que usa a 5000). Para trocar: `PORTA=8000 .venv/bin/python app.py`.

### Testes automatizados
```bash
.venv/bin/python -m unittest discover -s tests -v
```
**64 testes, todos aprovados** em 13/11/2026: os 41 testes da versão auditada (produtos, vendas, compras,
movimentações, caixa, clientes, fornecedores, comprovantes, relatórios, autenticação, permissões,
persistência e migração) + 14 testes de regressão das correções da auditoria (`tests/test_correcoes.py`) + 9 testes de promoção e
rebaixamento de cargo (`tests/test_cargos.py`).
Usam um banco temporário: **não alteram o banco real**.

## Credenciais demonstrativas
| Perfil | Usuário | E-mail | Senha | Acesso |
|--------|---------|--------|-------|--------|
| Gerente | `admin` | admin@vertice.com | `admin123` | Todos os módulos |
| Funcionário | `funcionario` | funcionario@vertice.com | `func123` | Dashboard, consulta de produtos (sem preço de custo), movimentações, vendas, comprovantes de venda, consulta de caixa e de clientes |

## Funcionalidades
- **Dashboard:** unidades e valor em estoque, alertas de estoque baixo, vendas do mês, gráfico de
  vendas dos últimos 7 meses e últimas movimentações — tudo calculado no banco.
- **Produtos:** cadastro, edição, exclusão, pesquisa (sem diferenciar acentos), filtros por categoria e
  situação, validações (código único, preço de venda ≥ custo etc.) e alertas automáticos de estoque baixo
  (faixa na tela, contador no menu, sino e dashboard).
- **Vendas:** cliente cadastrado ou consumidor final, vários produtos por venda, total automático,
  bloqueio de estoque insuficiente, histórico com pesquisa e indicadores.
- **Compras:** fornecedor cadastrado, quantidade e custo por item, histórico com pesquisa.
- **Movimentações de estoque:** produto, tipo (entrada/saída), quantidade, saldo antes e depois,
  data e hora, origem (Venda #, Compra # ou ajuste) e responsável, com filtros.
- **Fluxo de caixa:** entradas, saídas, saldo total e do mês, histórico e lançamentos manuais (gerente).
- **Clientes e fornecedores:** cadastro, edição, exclusão, pesquisa; CPF/CNPJ e telefone obrigatórios,
  documento sem duplicidade; não permite excluir quem tem vendas, compras ou produtos vinculados.
- **Comprovantes:** comprovante de venda e de compra com cliente/fornecedor, produtos, quantidades,
  valores e total; histórico; impressão ou "Salvar como PDF" pelo navegador. Um comprovante por operação.
  **Documento demonstrativo - sem validade fiscal**: não é NF-e/NFC-e e não há comunicação com a SEFAZ.
- **Cadastro e login:** "Solicitar cadastro" na tela inicial cria uma conta de funcionário inativa
  (cargo "Funcionário"); o gerente aprova em **Usuários e Permissões**. Login validado no servidor
  (senha com hash), sessão em cookie e logout. Após 5 senhas erradas em 5 minutos, o login fica
  bloqueado por alguns minutos (HTTP 429). "Sair" e a troca de senha invalidam os cookies já emitidos.
- **Usuários e Permissões (gerente):** listar, cadastrar, editar, ativar/desativar e aprovar contas.
  O campo **Cargo** (Gerente/Funcionário) define as permissões e pode ser alterado nos dois sentidos;
  "Função" é só uma descrição livre. Ninguém altera o próprio cargo e o sistema nunca fica sem gerente ativo.
  As permissões são fixas por perfil (gerente ou funcionário) e verificadas no servidor (HTTP 403).
- **Configurações (gerente):** dados da empresa salvos no banco e exibidos nos comprovantes.
- **Relatórios:** produtos, estoque baixo, vendas, compras, movimentações e financeiro, com filtro de
  período (quando aplicável), exportação CSV (abre no Excel) e impressão / PDF.

### Regras de integridade (transações)
Uma venda grava, numa única transação: a venda, os itens, a baixa de estoque, a movimentação de saída e
a entrada no caixa. Se qualquer passo falhar (ex.: estoque insuficiente), **nada** é gravado.
A compra segue o mesmo princípio (entrada de estoque + saída no caixa).

## Estrutura do banco de dados (SQLite)
```
fornecedores ─< produtos ─< movimentacoes_estoque
clientes     ─< vendas  ─< itens_venda  >─ produtos
fornecedores ─< compras ─< itens_compra >─ produtos
vendas / compras ─< lancamentos_financeiros
vendas / compras ── documentos_fiscais (1 comprovante por operação)
usuarios: responsável por vendas, compras, movimentações, lançamentos e comprovantes
```
| Tabela | Conteúdo | Principais relacionamentos |
|--------|----------|----------------------------|
| `usuarios` | Contas (senha com hash) e perfil | — |
| `produtos` | Código único, preços, quantidade, estoque mínimo | `fornecedor_id` → fornecedores |
| `movimentacoes_estoque` | Entradas/saídas com saldo anterior e posterior | produto (exclui junto), venda, compra, usuário |
| `clientes` | Nome, CPF/CNPJ único, telefone, e-mail, endereço | — |
| `fornecedores` | Razão social única, CPF/CNPJ único, contato, endereço | — |
| `vendas` / `itens_venda` | Cabeçalho e itens da venda | cliente (RESTRICT), produto (RESTRICT) |
| `compras` / `itens_compra` | Cabeçalho e itens da compra | fornecedor (RESTRICT), produto (RESTRICT) |
| `lancamentos_financeiros` | Receitas e despesas | venda, compra (opcionais) |
| `configuracoes` | Dados da empresa (comprovantes) e chave interna da sessão | — |
| `documentos_fiscais` | Comprovantes demonstrativos | venda **ou** compra (únicos) |

Esquema completo: `backend/schema.sql`. O banco é criado na primeira execução e **nunca é apagado** ao
reiniciar (bancos de versões anteriores recebem só as colunas/tabelas novas). Cinco produtos fictícios
são inseridos somente se a tabela de produtos estiver vazia.
O botão **"Restaurar demo"** (Produtos, gerente) volta os produtos de exemplo às quantidades originais e
só funciona enquanto **não houver vendas nem compras**; depois disso ele responde com uma explicação, porque
restaurar quantidades deixaria o estoque inconsistente com as vendas, as compras e o caixa.

### Backup e restauração
```bash
# Backup (com o servidor parado ou em uso — a API de backup do SQLite gera uma cópia consistente):
.venv/bin/python -c "import sqlite3,datetime as d;s=sqlite3.connect('database/estoque.db');t=sqlite3.connect(d.datetime.now().strftime('database/estoque-backup-%Y%m%d-%H%M%S.db'));s.backup(t)"
# Restauração: pare o servidor (Ctrl+C), guarde o banco atual e copie o backup por cima.
mv database/estoque.db database/estoque-antes-da-restauracao.db
cp database/estoque-backup-AAAAMMDD-HHMMSS.db database/estoque.db
```
Backups de versões anteriores são atualizados automaticamente ao iniciar (só recebem as colunas/tabelas novas).
Para recomeçar do zero: pare o servidor, faça um backup e mova `database/estoque.db` para outro nome.

## Estrutura do projeto
```
app.py                    Inicia o servidor Flask
requirements.txt          Dependências (Flask)
backend/
  __init__.py             Cria o app, registra as rotas, serve as páginas e trata erros
  auth.py                 Login, sessão, permissões por perfil, usuários e configurações
  db.py, schema.sql       Conexão, tabelas, migração e dados iniciais
  comum.py                Transações e validações compartilhadas
  produtos.py             API de produtos e alertas
  vendas.py, compras.py   Operações com baixa/entrada de estoque e caixa
  movimentacoes.py        Consulta de movimentações
  financeiro.py           Fluxo de caixa e lançamentos manuais
  cadastros.py            Clientes e fornecedores
  documentos.py           Comprovantes demonstrativos
  relatorios.py           Relatórios
  dashboard.py            Indicadores do dashboard
database/estoque.db       Banco SQLite (gerado automaticamente; fora do git)
tests/                    Testes automatizados
index.html, login.html    Seleção de perfil e login
cadastro.html             Solicitação de cadastro de funcionário
dashboard.html, produtos.html, vendas.html, compras.html, movimentacoes.html, caixa.html,
clientes.html, fornecedores.html, notas.html (comprovantes), comprovante.html (impressão), relatorios.html,
usuarios.html (Usuários e Permissões), configuracoes.html
css/style.css             Identidade visual (tema escuro + roxo) e estilos de impressão
js/services/              Comunicação com a API (fetch) e sessão (o login é validado no servidor)
js/pages/                 Lógica de cada tela
js/layout.js, js/ui.js    Menu, barra superior, notificações, modais e utilitários
```

## API REST (resumo)
| Rota | Métodos | Descrição |
|------|---------|-----------|
| `/api/auth/login` · `/logout` · `/sessao` · `/cadastro` | POST / GET | Login (429 após 5 falhas), logout, sessão atual e solicitação de cadastro (públicas) |
| `/api/usuarios` · `/<id>` · `/<id>/ativo` | GET, POST, PUT | Usuários (somente gerente) |
| `/api/configuracoes` | GET, PUT | Dados da empresa (PUT somente gerente) |
| `/api/produtos` · `/api/produtos/<id>` | GET, POST, PUT, DELETE | Produtos (`?busca=&categoria=&status=`) |
| `/api/produtos/estoque-baixo` · `/resumo` | GET | Alertas e totais do estoque (sem custo para o funcionário) |
| `/api/produtos/restaurar-demo` | POST | Produtos de exemplo (gerente; 409 se já houver vendas ou compras) |
| `/api/dashboard` | GET | Indicadores do dashboard |
| `/api/vendas` · `/api/compras` | GET, POST | Histórico e registro (409 se faltar estoque) |
| `/api/movimentacoes` | GET | `?tipo=&origem=&busca=` |
| `/api/financeiro` | GET, POST | Lançamentos, saldo e lançamento manual |
| `/api/clientes` · `/api/fornecedores` (+ `/<id>`) | GET, POST, PUT, DELETE | Cadastros (409 se houver vínculos) |
| `/api/documentos` · `/<id>` · `/pendentes` | GET, POST | Comprovantes demonstrativos |
| `/api/relatorios/<tipo>` | GET | `produtos`, `estoque-baixo`, `vendas`, `compras`, `movimentacoes`, `financeiro` (`?inicio=&fim=`) |

Erros retornam JSON `{ "ok": false, "mensagem": "...", "erros": { campo: mensagem } }` com o código HTTP
adequado (400 validação, 401 sem sessão, 403 sem permissão, 404 não encontrado, 409 conflito/vínculo,
429 tentativas de login). Limites validados no servidor: quantidade de produto e estoque mínimo até
1.000.000.000; quantidade por item de venda/compra até 1.000.000; preços, custos e lançamentos até
R$ 1.000.000.000,00. Valores fora disso (ou ids inválidos) recebem 400, nunca erro 500.

## Limitações conhecidas
- **Autenticação:** o login é validado no servidor contra a tabela `usuarios` (senha com hash
  pbkdf2-sha256), com sessão em cookie assinado (`HttpOnly`, `SameSite=Lax`). Toda a API exige login, e as
  operações exclusivas do gerente são bloqueadas no servidor para funcionários (HTTP 403).
  "Sair" encerra a sessão do usuário **em todos os navegadores** em que ele estiver logado.
  O bloqueio por tentativas fica em memória (zera ao reiniciar o servidor). Não há recuperação de senha
  por e-mail (o gerente redefine a senha em Usuários e Permissões).
- **Permissões fixas por perfil:** não há permissões configuráveis por usuário ou por módulo.
- **Comprovantes não são documentos fiscais:** sem NF-e/NFC-e, chave de acesso, XML ou SEFAZ.
- CPF/CNPJ é validado pela quantidade de dígitos (11 ou 14) e duplicidade, sem conferir dígitos verificadores.
- Não há cancelamento/estorno de vendas e compras, nem edição/exclusão de lançamentos manuais.
- Não há tela de entrada/saída avulsa de estoque com motivo (perda, devolução): entradas vêm das compras,
  saídas das vendas e ajustes da edição da quantidade do produto.
- Excluir um produto sem vendas/compras apaga também o histórico de movimentações dele.
- Não há testes automatizados da interface (JavaScript): as telas devem ser conferidas manualmente (ver roteiro).
- A compra não atualiza o preço de custo cadastrado do produto.
- Sistema para uso local (servidor de desenvolvimento do Flask, um usuário por vez).

Roteiro de apresentação: [`ROTEIRO_APRESENTACAO.md`](ROTEIRO_APRESENTACAO.md).
Banco de dados (tabelas, relacionamentos e consultas SQL): [`DOCUMENTACAO_BANCO.md`](DOCUMENTACAO_BANCO.md).
Comparação com o cronograma: [`RELATORIO_CRONOGRAMA.md`](RELATORIO_CRONOGRAMA.md).
