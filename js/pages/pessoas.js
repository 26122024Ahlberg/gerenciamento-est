/**
 * Tela de cadastro usada por clientes.html e fornecedores.html (definido em <body data-entidade="...">).
 * Gerente: cadastra, edita e exclui. Funcionário: só consulta clientes (permissão demonstrativa).
 */
(function () {
  const CONFIG = {
    clientes: {
      modulo: 'clientes', singular: 'cliente', titulo: 'Cliente', icone: 'users',
      vinculo: (r) => `${r.vinculos['venda(s)']} venda(s)`,
      kpis: (lista) => [
        { rotulo: 'Clientes cadastrados', valor: lista.length, icone: 'users' },
        { rotulo: 'Com vendas', valor: lista.filter((r) => r.vinculos['venda(s)'] > 0).length, icone: 'cart' },
        { rotulo: 'Com e-mail', valor: lista.filter((r) => r.email).length, icone: 'mail' },
        { rotulo: 'Cadastrados no mês', valor: lista.filter(doMes).length, icone: 'plus' },
      ],
    },
    fornecedores: {
      modulo: 'fornecedores', singular: 'fornecedor', titulo: 'Fornecedor', icone: 'building',
      vinculo: (r) => `${r.vinculos['compra(s)']} compra(s) · ${r.vinculos['produto(s)']} produto(s)`,
      kpis: (lista) => [
        { rotulo: 'Fornecedores', valor: lista.length, icone: 'building' },
        { rotulo: 'Com compras', valor: lista.filter((r) => r.vinculos['compra(s)'] > 0).length, icone: 'truck' },
        { rotulo: 'Com produtos vinculados', valor: lista.filter((r) => r.vinculos['produto(s)'] > 0).length, icone: 'package' },
        { rotulo: 'Sem CPF/CNPJ', valor: lista.filter((r) => !r.documento).length, icone: 'alert', alerta: true },
      ],
    },
  };
  const entidade = document.body.dataset.entidade;
  const cfg = CONFIG[entidade];
  const API = `/api/${entidade}`;

  const ctx = Layout.iniciar(cfg.modulo);
  if (!ctx) return;
  const { ehGerente } = ctx;
  const { escapar, numero, toast } = UI;
  const $ = (id) => document.getElementById(id);
  UI.prepararModais();

  function doMes(r) {
    const d = new Date(r.criadoEm);
    const h = new Date();
    return d.getMonth() === h.getMonth() && d.getFullYear() === h.getFullYear();
  }

  // ---------- Cabeçalho conforme o perfil ----------
  if (ehGerente) {
    $('acoes-topo').innerHTML = `<button type="button" class="btn btn-primario" id="btn-novo">${Icons.svg('plus', 18)} Novo ${cfg.singular}</button>`;
    $('btn-novo').addEventListener('click', () => abrirModal('novo'));
  } else {
    $('titulo').textContent = `Consultar ${cfg.titulo === 'Cliente' ? 'Clientes' : 'Fornecedores'}`;
    $('acoes-topo').innerHTML = `<span class="selo-consulta">${Icons.svg('lock', 14)} Somente consulta</span>`;
  }

  // ---------- Listagem e pesquisa ----------
  let busca = '';
  let lista = [];
  let consulta = 0;
  async function carregar() {
    const n = ++consulta;
    let dados;
    try {
      dados = await Api.consultar(API, { busca });
    } catch (erro) {
      if (n === consulta) toast(erro.message, 'alert-circle', 'erro');
      return;
    }
    if (n !== consulta) return;
    lista = dados;
    if (!busca) renderKpis(dados);
    renderTabela();
  }

  function renderKpis(todos) {
    $('mini-kpis').innerHTML = cfg
      .kpis(todos)
      .map((c) => `<div class="mini-kpi${c.alerta && c.valor ? ' alerta' : ''}"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${numero(c.valor)}</strong></div></div>`)
      .join('');
  }

  function renderTabela() {
    $('contagem').textContent = `${lista.length} ${cfg.singular === 'cliente' ? 'cliente(s)' : 'fornecedor(es)'}${busca ? ' encontrado(s)' : ''}`;
    $('vazio').hidden = lista.length > 0;
    $('tabela-historico').hidden = lista.length === 0;
    $('tabela').innerHTML = lista
      .map((r) => {
        const botoes = [`<button type="button" class="acao" data-acao="ver" data-id="${r.id}" title="Visualizar" aria-label="Visualizar ${escapar(r.nome)}">${Icons.svg('eye', 16)}</button>`];
        if (ehGerente) {
          botoes.push(`<button type="button" class="acao" data-acao="editar" data-id="${r.id}" title="Editar" aria-label="Editar ${escapar(r.nome)}">${Icons.svg('pencil', 16)}</button>`);
          botoes.push(`<button type="button" class="acao perigo" data-acao="excluir" data-id="${r.id}" title="${r.podeExcluir ? 'Excluir' : 'Possui vínculos: não pode ser excluído'}" aria-label="Excluir ${escapar(r.nome)}">${Icons.svg('trash', 16)}</button>`);
        }
        return `
        <tr>
          <td><div class="produto-nome">${escapar(r.nome)}</div>${r.endereco ? `<small class="muted">${escapar(r.endereco)}</small>` : ''}</td>
          <td>${r.documentoFormatado ? `<code class="codigo">${escapar(r.documentoFormatado)}</code>` : '<span class="tag baixo">Pendente</span>'}</td>
          <td>${escapar(r.telefone || '—')}</td>
          <td class="muted">${escapar(r.email || '—')}</td>
          <td class="muted">${escapar(cfg.vinculo(r))}</td>
          <td class="col-acoes"><div class="acoes-linha">${botoes.join('')}</div></td>
        </tr>`;
      })
      .join('');
  }

  let debounce;
  $('filtro-busca').addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      busca = e.target.value.trim();
      carregar();
    }, 200);
  });

  $('tabela').addEventListener('click', (e) => {
    const b = e.target.closest('button[data-acao]');
    if (!b) return;
    const r = lista.find((x) => x.id === Number(b.dataset.id));
    if (!r) return;
    if (b.dataset.acao === 'excluir') abrirExclusao(r);
    else abrirModal(b.dataset.acao, r);
  });

  // ---------- Cadastro / edição / visualização ----------
  const form = $('form-cadastro');
  const campos = ['nome', 'documento', 'telefone', 'email', 'endereco'];
  const el = (c) => form.elements.namedItem(c);
  let modo = 'novo';
  let idEditando = null;

  function abrirModal(m, r) {
    if (m !== 'ver' && !ehGerente) return toast('Apenas gerentes podem alterar cadastros.', 'lock', 'erro');
    modo = m;
    idEditando = r ? r.id : null;
    form.reset();
    UI.limparErrosForm(form);
    $('modal-titulo').textContent = { novo: `Novo ${cfg.singular}`, editar: `Editar ${cfg.singular}`, ver: `Dados do ${cfg.singular}` }[m];
    $('modal-sub').textContent = r ? r.nome : `Preencha os dados do ${cfg.singular}.`;
    if (r) campos.forEach((c) => (el(c).value = c === 'documento' ? r.documentoFormatado : r[c] || ''));
    campos.forEach((c) => (el(c).disabled = m === 'ver'));
    $('btn-salvar').hidden = m === 'ver';
    form.querySelector('.modal-botoes [data-fechar]').textContent = m === 'ver' ? 'Fechar' : 'Cancelar';
    $('modal-info').textContent = r ? `Cadastrado em ${UI.dataHora(r.criadoEm)} · ${cfg.vinculo(r)}` : '* Campos obrigatórios';
    UI.abrirModal($('modal-cadastro'), m === 'ver' ? form.querySelector('[data-fechar]') : el('nome'));
  }
  campos.forEach((c) => el(c).addEventListener('input', () => el(c).closest('.campo').classList.remove('invalido')));

  let salvando = false;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (modo === 'ver' || salvando) return;
    UI.limparErrosForm(form);
    const dados = Object.fromEntries(campos.map((c) => [c, el(c).value]));
    salvando = true;
    $('btn-salvar').disabled = true;
    const r = await Api.requisitar(idEditando ? `${API}/${idEditando}` : API, { metodo: idEditando ? 'PUT' : 'POST', corpo: dados });
    salvando = false;
    $('btn-salvar').disabled = false;
    if (!r.ok) return UI.mostrarErrosForm(form, r);
    UI.fecharModais();
    toast(`${cfg.titulo} "${r.dados.registro.nome}" ${idEditando ? 'atualizado' : 'cadastrado'}.`, 'check', 'sucesso');
    carregar();
  });

  // ---------- Exclusão ----------
  let idExcluir = null;
  function abrirExclusao(r) {
    if (!r.podeExcluir) {
      return toast(`"${r.nome}" não pode ser excluído: possui ${cfg.vinculo(r)}.`, 'alert', 'aviso');
    }
    idExcluir = r.id;
    $('excluir-texto').innerHTML = `O ${cfg.singular} <strong>${escapar(r.nome)}</strong> será removido permanentemente.`;
    UI.abrirModal($('modal-excluir'), $('modal-excluir').querySelector('[data-fechar]'));
  }
  $('btn-confirmar-excluir').addEventListener('click', async () => {
    const botao = $('btn-confirmar-excluir');
    botao.disabled = true;
    const r = await Api.requisitar(`${API}/${idExcluir}`, { metodo: 'DELETE' });
    botao.disabled = false;
    UI.fecharModais();
    if (!r.ok) return toast(r.mensagem, 'alert', 'erro');
    toast(`${cfg.titulo} "${r.dados.registro.nome}" excluído.`, 'trash', 'sucesso');
    carregar();
  });

  Icons.render();
  carregar();
})();
