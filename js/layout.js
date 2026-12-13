/**
 * Estrutura comum das telas internas: menu lateral, barra superior,
 * navegação, notificações e logout.
 *
 * Uso: const ctx = Layout.iniciar('produtos');  // retorna null se não houver sessão
 */
(function () {
  function iniciar(moduloAtivo) {
    const sessao = AuthService.obterSessao();
    if (!sessao) {
      location.replace('index.html');
      return null;
    }

    const perfil = sessao.perfil; // vem da conta autenticada
    const ehGerente = perfil === 'gerente';
    const menu = window.MENUS[perfil];
    // Página fora do menu do perfil (ex.: funcionário abrindo compras.html): volta ao dashboard.
    if (!menu.some((m) => m.id === moduloAtivo)) {
      location.replace('dashboard.html');
      return null;
    }
    const iniciais = sessao.nome.split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase();

    // ---------- Menu lateral ----------
    document.getElementById('sidebar').innerHTML = `
      <div class="marca">
        <div class="marca-logo">${Icons.svg('logo', 22)}</div>
        <div>
          <div class="marca-nome">Vértice<span>ERP</span></div>
          <div class="marca-sub">${ehGerente ? 'Painel do Gerente' : 'Painel do Funcionário'}</div>
        </div>
      </div>
      <div class="menu-titulo">Menu</div>
      <ul class="menu">
        ${menu
          .map((item) => {
            const ativo = item.id === moduloAtivo;
            return `<li><button type="button" class="menu-item${ativo ? ' ativo' : ''}" data-modulo="${item.id}" ${ativo ? 'aria-current="page"' : ''}>
              ${Icons.svg(item.icone, 18)}<span>${item.rotulo}</span>
              ${item.id === 'produtos' ? '<span class="menu-badge" id="menu-badge-produtos" hidden></span>' : ''}
            </button></li>`;
          })
          .join('')}
      </ul>
      <div class="sidebar-rodape">
        <button type="button" class="menu-item sair" id="btn-sair">${Icons.svg('log-out', 18)} Sair</button>
      </div>`;

    // ---------- Barra superior ----------
    document.querySelector('.topbar').innerHTML = `
      <button type="button" class="btn-icone btn-menu-mobile" id="btn-menu" aria-label="Abrir menu">${Icons.svg('menu')}</button>
      <form class="busca" id="busca-global" role="search">
        ${Icons.svg('search', 18)}
        <input type="search" name="q" placeholder="Buscar produtos por nome, código ou fornecedor..." aria-label="Buscar produtos">
      </form>
      <div class="topbar-acoes">
        <button type="button" class="btn-icone" id="btn-notificacoes" aria-label="Notificações">${Icons.svg('bell', 18)}<span class="ponto" id="ponto-notif" hidden></span></button>
        <div class="usuario-chip">
          <span class="avatar">${UI.escapar(iniciais)}</span>
          <div><strong>${UI.escapar(sessao.nome)}</strong><small>${UI.escapar(sessao.cargo)}</small></div>
        </div>
      </div>`;

    // ---------- Comportamentos ----------
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('overlay');
    const fecharMenu = () => {
      sidebar.classList.remove('aberta');
      overlay.classList.remove('visivel');
    };
    document.getElementById('btn-menu').addEventListener('click', () => {
      sidebar.classList.add('aberta');
      overlay.classList.add('visivel');
    });
    overlay.addEventListener('click', fecharMenu);
    document.addEventListener('keydown', (e) => e.key === 'Escape' && fecharMenu());

    // Navegação: só abre módulos que existem no menu do perfil da sessão.
    document.addEventListener('click', (e) => {
      const alvo = e.target.closest('[data-modulo]');
      if (!alvo) return;
      const id = alvo.dataset.modulo;
      const item = menu.find((m) => m.id === id);
      if (!item) {
        UI.toast('Você não tem permissão para acessar este módulo.', 'lock', 'erro');
        return;
      }
      fecharMenu();
      if (id === moduloAtivo && !alvo.dataset.params) return;
      if (item.href) location.href = item.href + (alvo.dataset.params ? '?' + alvo.dataset.params : '');
      else UI.toast(`Módulo "${item.rotulo}" em desenvolvimento.`, item.icone);
    });

    document.getElementById('busca-global').addEventListener('submit', (e) => {
      e.preventDefault();
      const q = e.target.q.value.trim();
      location.href = 'produtos.html' + (q ? '?busca=' + encodeURIComponent(q) : '');
    });

    document.getElementById('btn-notificacoes').addEventListener('click', async () => {
      let alertas;
      try {
        alertas = await ProdutoService.alertas();
      } catch (erro) {
        return UI.toast(erro.message, 'alert-circle', 'erro');
      }
      if (!alertas.length) return UI.toast('Nenhum alerta de estoque no momento.', 'check', 'sucesso');
      const zerados = alertas.filter((p) => ProdutoService.status(p) === 'zerado').length;
      UI.toast(
        `${alertas.length} produto(s) abaixo do estoque mínimo${zerados ? `, ${zerados} sem estoque` : ''}.`,
        'alert',
        'aviso'
      );
    });

    document.getElementById('btn-sair').addEventListener('click', async () => {
      await AuthService.logout(); // encerra a sessão no servidor
      location.replace('index.html');
    });

    // Confirma a sessão no servidor (conta desativada ou perfil alterado pelo gerente).
    AuthService.verificar().then((s) => {
      if (!s) location.replace('index.html');
      else if (s.perfil !== perfil || s.nome !== sessao.nome || s.cargo !== sessao.cargo) location.reload();
    });

    async function atualizarNotificacoes() {
      let n;
      try {
        n = (await ProdutoService.alertas()).length;
      } catch {
        return; // servidor indisponível: a própria página mostra o erro
      }
      document.getElementById('ponto-notif').hidden = n === 0;
      const badge = document.getElementById('menu-badge-produtos');
      if (badge) {
        badge.hidden = n === 0;
        badge.textContent = n;
        badge.title = `${n} produto(s) com estoque baixo`;
      }
    }
    atualizarNotificacoes();
    window.addEventListener(ProdutoService.EVENTO, atualizarNotificacoes);
    // Ao voltar para a aba, busca de novo no banco (pode ter mudado em outra aba)
    document.addEventListener('visibilitychange', () => {
      if (document.visibilityState === 'visible') window.dispatchEvent(new CustomEvent(ProdutoService.EVENTO));
    });
    window.addEventListener('storage', (e) => {
      if (e.key === 'vertice.sessao' && !AuthService.obterSessao()) location.replace('index.html');
    });

    Icons.render(); // ícones declarados no HTML da página
    return { sessao, perfil, ehGerente, menu };
  }

  window.Layout = { iniciar };
})();
