(function () {
  Icons.render();
  const $ = (id) => document.getElementById(id);
  const form = $('form-cadastro');
  const btn = $('btn-enviar');
  const CAMPOS = ['nome', 'usuario', 'email', 'senha', 'confirmacao'];

  function marcar(id, msg) {
    const campo = $(id).closest('.campo');
    campo.classList.toggle('invalido', !!msg);
    $(id).setAttribute('aria-invalid', String(!!msg));
    if (msg) campo.querySelector('.erro-campo span').textContent = msg;
  }
  function alerta(msg) {
    $('alerta-texto').textContent = msg;
    $('alerta').classList.toggle('visivel', !!msg);
  }
  CAMPOS.forEach((id) => $(id).addEventListener('input', () => marcar(id, '')));
  $('usuario').addEventListener('blur', () => ($('usuario').value = $('usuario').value.trim().toLowerCase()));

  // Validação no navegador (o servidor valida de novo e verifica duplicidade).
  function validar(d) {
    const e = {};
    if (d.nome.length < 3) e.nome = 'Informe o nome completo.';
    if (!/^[a-z0-9._-]{3,30}$/.test(d.usuario)) e.usuario = '3 a 30 caracteres: letras minúsculas, números, ponto, hífen ou _.';
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(d.email)) e.email = 'Informe um e-mail válido.';
    if (d.senha.length < 6) e.senha = 'A senha deve ter pelo menos 6 caracteres.';
    else if (d.senha !== d.confirmacao) e.confirmacao = 'A confirmação não confere com a senha.';
    return e;
  }

  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    alerta('');
    $('sucesso').classList.remove('visivel');
    const d = {
      nome: $('nome').value.trim(),
      usuario: $('usuario').value.trim().toLowerCase(),
      email: $('email').value.trim(),
      senha: $('senha').value,
      confirmacao: $('confirmacao').value,
    };
    let erros = validar(d);
    CAMPOS.forEach((id) => marcar(id, erros[id]));
    if (Object.keys(erros).length) return $(Object.keys(erros)[0]).focus();

    btn.disabled = true;
    btn.innerHTML = '<span class="spinner"></span><span>Enviando...</span>';
    const r = await AuthService.cadastrar(d);
    btn.disabled = false;
    btn.innerHTML = `<span>Enviar solicitação</span> ${Icons.svg('user-plus', 18)}`;

    if (!r.ok) {
      erros = r.erros || {};
      CAMPOS.forEach((id) => marcar(id, erros[id]));
      alerta(r.mensagem);
      if (Object.keys(erros).length) $(Object.keys(erros)[0]).focus();
      return;
    }
    form.reset();
    $('sucesso-texto').textContent = r.mensagem;
    $('sucesso').classList.add('visivel');
    UI.toast('Solicitação enviada ao gerente.', 'check', 'sucesso');
  });
})();
