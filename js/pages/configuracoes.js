/** Configurações básicas (somente gerente): dados da empresa, salvos na tabela `configuracoes`. */
(function () {
  const ctx = Layout.iniciar('configuracoes');
  if (!ctx) return;
  const $ = (id) => document.getElementById(id);
  const form = $('form-config');
  const CAMPOS = ['empresa_nome', 'empresa_cnpj', 'empresa_telefone', 'empresa_email', 'empresa_endereco'];
  const el = (c) => form.elements.namedItem(c);

  async function carregar() {
    let cfg;
    try {
      cfg = await Api.consultar('/api/configuracoes');
    } catch (erro) {
      return UI.toast(erro.message, 'alert-circle', 'erro');
    }
    CAMPOS.forEach((c) => (el(c).value = cfg[c] || ''));
  }
  CAMPOS.forEach((c) => el(c).addEventListener('input', () => el(c).closest('.campo').classList.remove('invalido')));

  let salvando = false;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (salvando) return;
    UI.limparErrosForm(form);
    salvando = true;
    $('btn-salvar').disabled = true;
    const r = await Api.requisitar('/api/configuracoes', { metodo: 'PUT', corpo: Object.fromEntries(CAMPOS.map((c) => [c, el(c).value])) });
    salvando = false;
    $('btn-salvar').disabled = false;
    if (!r.ok) return UI.mostrarErrosForm(form, r);
    UI.toast('Configurações salvas.', 'check', 'sucesso');
  });

  Icons.render();
  carregar();
})();
