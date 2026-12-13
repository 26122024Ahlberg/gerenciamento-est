/**
 * Utilitários de interface compartilhados.
 */
(function () {
  function toast(mensagem, icone, tipo) {
    let area = document.querySelector('.toast-area');
    if (!area) {
      area = document.createElement('div');
      area.className = 'toast-area';
      area.setAttribute('role', 'status');
      area.setAttribute('aria-live', 'polite');
      document.body.appendChild(area);
    }
    const el = document.createElement('div');
    el.className = 'toast' + (tipo ? ' ' + tipo : '');
    el.innerHTML = `${Icons.svg(icone || 'info', 18)}<span></span>`;
    el.querySelector('span').textContent = mensagem;
    area.appendChild(el);
    setTimeout(() => {
      el.classList.add('saindo');
      setTimeout(() => el.remove(), 300);
    }, 3600);
  }

  const escapar = (t) =>
    String(t ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  const moeda = (v) => Number(v || 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
  const numero = (v) => Number(v || 0).toLocaleString('pt-BR');

  // "06/11/2026 14:32" a partir da data ISO devolvida pela API.
  const dataHora = (iso) => {
    const d = new Date(iso);
    if (isNaN(d)) return '—';
    return `${d.toLocaleDateString('pt-BR')} ${d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })}`;
  };

  // Modais simples: fecham no fundo, no botão [data-fechar] e com Esc.
  let focoAnterior = null;
  function abrirModal(modal, focar) {
    focoAnterior = document.activeElement;
    modal.hidden = false;
    document.body.classList.add('sem-rolagem');
    setTimeout(() => (focar || modal.querySelector('input, select, button')).focus(), 50);
  }
  function fecharModais() {
    document.querySelectorAll('.modal-fundo').forEach((m) => (m.hidden = true));
    document.body.classList.remove('sem-rolagem');
    if (focoAnterior && document.contains(focoAnterior)) focoAnterior.focus();
  }
  function prepararModais() {
    document.querySelectorAll('.modal-fundo').forEach((mf) =>
      mf.addEventListener('click', (e) => {
        if (e.target === mf || e.target.closest('[data-fechar]')) fecharModais();
      })
    );
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && document.querySelector('.modal-fundo:not([hidden])')) fecharModais();
    });
  }

  // Mostra os erros de validação da API nos campos do formulário.
  function mostrarErrosForm(form, r) {
    const alerta = form.querySelector('.alerta-erro');
    if (alerta) {
      alerta.querySelector('span').textContent = r.mensagem;
      alerta.classList.remove('visivel');
      void alerta.offsetWidth;
      alerta.classList.add('visivel');
    }
    Object.entries(r.erros || {}).forEach(([campo, msg]) => {
      const el = form.elements.namedItem(campo);
      const box = el && el.closest('.campo');
      if (!box) return;
      box.classList.add('invalido');
      const m = box.querySelector('.erro-msg');
      if (m) m.textContent = msg;
    });
  }
  function limparErrosForm(form) {
    const alerta = form.querySelector('.alerta-erro');
    if (alerta) alerta.classList.remove('visivel');
    form.querySelectorAll('.campo.invalido').forEach((c) => c.classList.remove('invalido'));
  }

  window.UI = { toast, escapar, moeda, numero, dataHora, abrirModal, fecharModais, prepararModais, mostrarErrosForm, limparErrosForm };
})();
