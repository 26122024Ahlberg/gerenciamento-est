/**
 * Usuários e Permissões (somente gerente; o servidor também bloqueia funcionários).
 * Lista, cadastra, edita e ativa/desativa contas. Solicitações de cadastro chegam inativas.
 */
(function () {
  const ctx = Layout.iniciar('usuarios');
  if (!ctx) return;
  const { escapar, numero, toast, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  UI.prepararModais();

  $('acoes-topo').innerHTML = `<button type="button" class="btn btn-primario" id="btn-novo">${Icons.svg('plus', 18)} Novo usuário</button>`;
  $('btn-novo').addEventListener('click', () => abrirModal(null));

  // ---------- Listagem ----------
  let lista = [];
  let busca = '';
  async function carregar() {
    try {
      lista = await Api.consultar('/api/usuarios');
    } catch (erro) {
      return toast(erro.message, 'alert-circle', 'erro');
    }
    render();
  }

  function normalizar(t) {
    return String(t || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();
  }

  function render() {
    const kpis = [
      { rotulo: 'Usuários', valor: lista.length, icone: 'users' },
      { rotulo: 'Ativos', valor: lista.filter((u) => u.ativo).length, icone: 'check' },
      { rotulo: 'Gerentes', valor: lista.filter((u) => u.perfil === 'gerente').length, icone: 'crown' },
      { rotulo: 'Inativos / aguardando aprovação', valor: lista.filter((u) => !u.ativo).length, icone: 'alert' },
    ];
    $('mini-kpis').innerHTML = kpis
      .map((c) => `<div class="mini-kpi"><div class="kpi-icone">${Icons.svg(c.icone, 20)}</div><div><small>${c.rotulo}</small><strong>${numero(c.valor)}</strong></div></div>`)
      .join('');

    const termo = normalizar(busca);
    const filtrados = lista.filter((u) => !termo || [u.nome, u.usuario, u.email].some((v) => normalizar(v).includes(termo)));
    $('contagem').textContent = `${filtrados.length} usuário(s)${busca ? ' encontrado(s)' : ''}`;
    $('vazio').hidden = filtrados.length > 0;
    $('tabela-historico').hidden = filtrados.length === 0;
    $('tabela').innerHTML = filtrados
      .map((u) => {
        const eu = u.id === ctx.sessao.id;
        const alternar = eu
          ? ''
          : `<button type="button" class="acao${u.ativo ? ' perigo' : ' destaque'}" data-acao="ativo" data-id="${u.id}" title="${u.ativo ? 'Desativar' : 'Ativar / aprovar'}" aria-label="${u.ativo ? 'Desativar' : 'Ativar'} ${escapar(u.nome)}">${Icons.svg(u.ativo ? 'lock' : 'check', 16)}</button>`;
        return `
        <tr>
          <td><strong>${escapar(u.nome)}</strong>${eu ? ' <small class="muted">(você)</small>' : ''}<span class="itens-resumo">${escapar(u.cargo)}</span></td>
          <td><code class="codigo">${escapar(u.usuario)}</code></td>
          <td>${escapar(u.email)}</td>
          <td><span class="selo ${u.perfil === 'gerente' ? 'gerente' : 'funcionario'}">${escapar(u.perfilRotulo)}</span></td>
          <td><span class="selo ${u.ativo ? 'ativo' : 'inativo'}">${u.ativo ? 'Ativo' : 'Inativo / pendente'}</span></td>
          <td class="muted">${dataHora(u.criadoEm)}</td>
          <td class="col-acoes"><div class="acoes-linha">
            <button type="button" class="acao" data-acao="editar" data-id="${u.id}" title="Editar" aria-label="Editar ${escapar(u.nome)}">${Icons.svg('pencil', 16)}</button>
            ${alternar}
          </div></td>
        </tr>`;
      })
      .join('');
  }

  let debounce;
  $('filtro-busca').addEventListener('input', (e) => {
    clearTimeout(debounce);
    debounce = setTimeout(() => {
      busca = e.target.value.trim();
      render();
    }, 150);
  });

  $('tabela').addEventListener('click', async (e) => {
    const b = e.target.closest('button[data-acao]');
    if (!b) return;
    const u = lista.find((x) => x.id === Number(b.dataset.id));
    if (!u) return;
    if (b.dataset.acao === 'editar') return abrirModal(u);
    b.disabled = true;
    const r = await Api.requisitar(`/api/usuarios/${u.id}/ativo`, { metodo: 'POST', corpo: { ativo: !u.ativo } });
    b.disabled = false;
    if (!r.ok) return toast(r.mensagem, 'alert-circle', 'erro');
    toast(`"${u.nome}" ${r.dados.usuario.ativo ? 'ativado: já pode entrar no sistema' : 'desativado: o acesso foi bloqueado'}.`, 'check', 'sucesso');
    carregar();
  });

  // ---------- Cadastro / edição ----------
  const form = $('form-cadastro');
  const campos = ['nome', 'usuario', 'email', 'perfil', 'cargo', 'senha', 'confirmacao'];
  const el = (c) => form.elements.namedItem(c);
  let idEditando = null;

  function abrirModal(u) {
    idEditando = u ? u.id : null;
    form.reset();
    UI.limparErrosForm(form);
    $('modal-titulo').textContent = u ? 'Editar usuário' : 'Novo usuário';
    $('modal-sub').textContent = u ? u.nome : 'Preencha os dados de acesso.';
    $('rotulo-senha').textContent = u ? 'Nova senha' : 'Senha *';
    el('senha').placeholder = u ? 'Deixe em branco para manter' : 'Mínimo de 6 caracteres';
    if (u) ['nome', 'usuario', 'email', 'perfil'].forEach((c) => (el(c).value = u[c] || ''));
    // Só a descrição personalizada vai para o campo Função; "Gerente"/"Funcionário" vêm do Cargo.
    if (u) el('cargo').value = u.funcao || '';
    el('perfil').disabled = !!u && u.id === ctx.sessao.id; // ninguém tira o próprio cargo de gerente
    el('perfil').title = el('perfil').disabled ? 'Você não pode alterar o seu próprio cargo.' : '';
    $('modal-info').textContent = u ? `Cadastrado em ${dataHora(u.criadoEm)}` : '* Campos obrigatórios';
    UI.abrirModal($('modal-cadastro'), el('nome'));
  }
  campos.forEach((c) => el(c).addEventListener('input', () => el(c).closest('.campo').classList.remove('invalido')));

  let salvando = false;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (salvando) return;
    UI.limparErrosForm(form);
    const dados = Object.fromEntries(campos.map((c) => [c, el(c).value]));
    if (dados.senha !== dados.confirmacao) {
      return UI.mostrarErrosForm(form, { mensagem: 'Verifique os campos destacados.', erros: { confirmacao: 'A confirmação não confere com a senha.' } });
    }
    salvando = true;
    $('btn-salvar').disabled = true;
    const r = await Api.requisitar(idEditando ? `/api/usuarios/${idEditando}` : '/api/usuarios', { metodo: idEditando ? 'PUT' : 'POST', corpo: dados });
    salvando = false;
    $('btn-salvar').disabled = false;
    if (!r.ok) return UI.mostrarErrosForm(form, r);
    UI.fecharModais();
    toast(r.dados.mensagem || `Usuário "${r.dados.usuario.nome}" ${idEditando ? 'atualizado' : 'cadastrado'}.`, 'check', 'sucesso');
    carregar();
  });

  Icons.render();
  carregar();
})();
