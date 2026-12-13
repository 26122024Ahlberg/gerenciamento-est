/**
 * Página de impressão do comprovante demonstrativo (sem validade fiscal).
 * "Imprimir / Salvar PDF" usa a impressão do navegador (escolha "Salvar como PDF" no destino).
 */
(function () {
  const sessao = AuthService.obterSessao();
  if (!sessao) return location.replace('index.html');
  const { escapar, moeda, numero, dataHora } = UI;
  const $ = (id) => document.getElementById(id);
  const params = new URLSearchParams(location.search);

  // Volta para a tela de origem (somente páginas conhecidas do sistema).
  const VOLTAR = { vendas: 'vendas.html', compras: 'compras.html', notas: 'notas.html' };
  $('btn-voltar').href = VOLTAR[params.get('voltar')] || 'notas.html';
  $('btn-imprimir').addEventListener('click', () => window.print());
  Icons.render();

  function erro(msg) {
    $('comprovante').innerHTML = `<div class="aviso-fiscal">${escapar(msg)}</div>`;
  }

  async function carregar() {
    const id = Number(params.get('id'));
    if (!Number.isInteger(id) || id <= 0) return erro('Comprovante não informado.');
    let d;
    try {
      d = await Api.consultar(`/api/documentos/${id}`);
    } catch (e) {
      return erro(e.message);
    }
    if (d.tipo === 'compra' && sessao.perfil !== 'gerente') return erro('Apenas gerentes podem consultar comprovantes de compra.');

    document.title = `${d.titulo} ${d.numero} — Documento demonstrativo`;
    const p = d.parteDados;
    const op = d.operacao;
    const venda = d.tipo === 'venda';
    $('comprovante').innerHTML = `
      <div class="aviso-fiscal">${escapar(d.aviso.toUpperCase())}</div>
      <header class="comprovante-topo">
        <div>
          <div class="marca-nome">Vértice<span>ERP</span></div>
          <small>${escapar(d.emitente.nome)}${d.emitente.cnpj ? ` · CNPJ ${escapar(d.emitente.cnpj)}` : ''} · ${escapar(d.emitente.observacao)}</small>
          ${[d.emitente.endereco, d.emitente.telefone, d.emitente.email].filter(Boolean).length ? `<small>${[d.emitente.endereco, d.emitente.telefone, d.emitente.email].filter(Boolean).map(escapar).join(' · ')}</small>` : ''}
          <h1>${escapar(d.titulo)}</h1>
        </div>
        <div class="numero">
          <span class="rotulo">Nº do comprovante</span>
          <strong>${escapar(d.numero)}</strong>
          <small>Emitido em ${dataHora(d.emitidoEm)}</small>
        </div>
      </header>

      <section class="comprovante-blocos">
        <div>
          <span class="rotulo">${escapar(d.parteRotulo)}</span>
          <strong>${escapar(p.nome)}</strong><br>
          ${p.documento ? `CPF/CNPJ: ${escapar(p.documento)}<br>` : ''}
          ${p.telefone ? `Telefone: ${escapar(p.telefone)}<br>` : ''}
          ${p.email ? `E-mail: ${escapar(p.email)}<br>` : ''}
          ${p.endereco ? `Endereço: ${escapar(p.endereco)}` : ''}
        </div>
        <div>
          <span class="rotulo">Operação</span>
          <strong>${venda ? 'Venda' : 'Compra'} #${op.id}</strong><br>
          Data: ${dataHora(op.data)}<br>
          ${venda ? `Pagamento: ${escapar(op.pagamento)}<br>` : ''}
          ${op.numeroNota ? `Nota do fornecedor: ${escapar(op.numeroNota)}<br>` : ''}
          ${venda ? 'Vendedor' : 'Responsável'}: ${escapar(op.responsavel)}
        </div>
      </section>

      <table>
        <thead><tr><th>Código</th><th>Produto</th><th class="num">Qtd.</th><th class="num">${venda ? 'Preço unit.' : 'Custo unit.'}</th><th class="num">Subtotal</th></tr></thead>
        <tbody>
          ${d.itens
            .map((i) => `<tr><td>${escapar(i.codigo)}</td><td>${escapar(i.nome)}</td><td class="num">${numero(i.quantidade)} ${escapar(i.unidade)}</td><td class="num">${moeda(i.unitario)}</td><td class="num">${moeda(i.subtotal)}</td></tr>`)
            .join('')}
        </tbody>
      </table>

      <div class="comprovante-total"><span>Total</span><strong>${moeda(op.total)}</strong></div>
      ${op.observacao ? `<p><span class="rotulo">Observação</span>${escapar(op.observacao)}</p>` : ''}

      <footer class="comprovante-rodape">
        <strong>${escapar(d.aviso)}.</strong> Não é NF-e/NFC-e, não possui chave de acesso nem autorização da SEFAZ.
        Gerado pelo Vértice ERP (projeto acadêmico).
      </footer>`;
    $('btn-imprimir').disabled = false;
  }

  carregar();
})();
