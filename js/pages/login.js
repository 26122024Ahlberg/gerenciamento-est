(function () {
  const perfilEsperado = new URLSearchParams(location.search).get('perfil');
  const perfil = AuthService.PERFIS[perfilEsperado];

  // Perfil inválido na URL → volta para a seleção.
  if (!perfil) {
    location.replace('index.html');
    return;
  }

  // Já existe sessão ativa → vai direto ao dashboard.
  if (AuthService.obterSessao()) {
    location.replace('dashboard.html');
    return;
  }

  // Cabeçalho conforme o perfil escolhido
  document.title = `Vértice ERP — Login ${perfil.nome}`;
  document.getElementById('badge-icone').innerHTML = Icons.svg(perfilEsperado === 'gerente' ? 'crown' : 'briefcase', 14);
  document.getElementById('badge-texto').textContent = `${perfil.nome} · ${perfil.descricao}`;
  document.getElementById('subtitulo').textContent =
    perfilEsperado === 'gerente'
      ? 'Entre com sua conta administrativa para gerenciar o sistema.'
      : 'Entre com sua conta de funcionário para acessar as operações.';

  // Contas de demonstração (apenas para facilitar a apresentação)
  const demo = document.getElementById('demo-contas');
  window.CONTAS_DEMO.forEach((c) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'demo-conta';
    b.innerHTML = `<span><code>${c.usuario}</code> / <code>${c.senha}</code></span><small>${AuthService.PERFIS[c.perfil].nome}</small>`;
    b.addEventListener('click', () => {
      inputId.value = c.usuario;
      inputSenha.value = c.senha;
      limparErros();
    });
    demo.appendChild(b);
  });

  Icons.render();

  const form = document.getElementById('form-login');
  const inputId = document.getElementById('identificador');
  const inputSenha = document.getElementById('senha');
  const lembrar = document.getElementById('lembrar');
  const btnEntrar = document.getElementById('btn-entrar');
  const btnOlho = document.getElementById('btn-olho');
  const alerta = document.getElementById('alerta');
  const alertaTexto = document.getElementById('alerta-texto');

  // Mostrar / ocultar senha
  btnOlho.addEventListener('click', () => {
    const mostrar = inputSenha.type === 'password';
    inputSenha.type = mostrar ? 'text' : 'password';
    btnOlho.innerHTML = Icons.svg(mostrar ? 'eye-off' : 'eye', 18);
    btnOlho.setAttribute('aria-label', mostrar ? 'Ocultar senha' : 'Mostrar senha');
    btnOlho.setAttribute('aria-pressed', String(mostrar));
    inputSenha.focus();
  });

  document.getElementById('link-esqueci').addEventListener('click', (e) => {
    e.preventDefault();
    UI.toast('A recuperação de senha será disponibilizada em breve.', 'mail');
  });

  function marcarCampo(input, invalido) {
    input.closest('.campo').classList.toggle('invalido', invalido);
    input.setAttribute('aria-invalid', String(invalido));
  }

  function mostrarAlerta(msg) {
    alertaTexto.textContent = msg;
    alerta.classList.remove('visivel');
    void alerta.offsetWidth; // reinicia a animação
    alerta.classList.add('visivel');
  }

  function limparErros() {
    alerta.classList.remove('visivel');
    marcarCampo(inputId, false);
    marcarCampo(inputSenha, false);
  }

  [inputId, inputSenha].forEach((inp) =>
    inp.addEventListener('input', () => {
      if (inp.value.trim()) marcarCampo(inp, false);
    })
  );

  function carregando(ativo) {
    btnEntrar.disabled = ativo;
    btnEntrar.innerHTML = ativo
      ? '<span class="spinner"></span><span>Verificando...</span>'
      : `<span>Entrar</span> ${Icons.svg('log-in', 18)}`;
  }

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    alerta.classList.remove('visivel');

    const idVazio = !inputId.value.trim();
    const senhaVazia = !inputSenha.value;
    marcarCampo(inputId, idVazio);
    marcarCampo(inputSenha, senhaVazia);
    if (idVazio || senhaVazia) {
      (idVazio ? inputId : inputSenha).focus();
      return;
    }

    carregando(true);
    const resultado = await AuthService.login({
      identificador: inputId.value,
      senha: inputSenha.value,
      perfilEsperado,
      lembrar: lembrar.checked,
    });

    if (resultado.ok) {
      btnEntrar.innerHTML = `${Icons.svg('check', 18)}<span>Acesso liberado</span>`;
      setTimeout(() => location.replace('dashboard.html'), 400);
    } else {
      carregando(false);
      mostrarAlerta(resultado.mensagem);
      inputSenha.value = '';
      inputSenha.focus();
    }
  });
})();
