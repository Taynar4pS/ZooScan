/* ZooScan: pagina do dataset.
   Mostra SOMENTE numeros que estiverem em data/dataset.json. Se o arquivo ainda nao foi
   preenchido a partir do inventario, a pagina avisa isso e nao mostra numero nenhum. */
(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var pendente = $('dataset-pendente');
  var conteudo = $('dataset-conteudo');

  function h(tag, props, filhos) {
    var n = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      if (k === 'class') { n.className = props[k]; }
      else if (k === 'text') { n.textContent = props[k]; }
      else { n.setAttribute(k, props[k]); }
    });
    (filhos || []).forEach(function (f) { if (f) { n.appendChild(typeof f === 'string' ? document.createTextNode(f) : f); } });
    return n;
  }
  function limpar(no) { while (no.firstChild) { no.removeChild(no.firstChild); } }
  function inteiro(n) { return Number(n).toLocaleString('pt-BR'); }
  function numeroValido(n) { return typeof n === 'number' && isFinite(n) && n >= 0; }

  function mostrarPendente(motivo) {
    pendente.hidden = false;
    conteudo.hidden = true;
    if (motivo) { $('dataset-motivo').textContent = motivo; }
  }

  function lista(idLista, itens) {
    var ul = $(idLista);
    limpar(ul);
    (itens || []).forEach(function (t) { if (typeof t === 'string' && t) { ul.appendChild(h('li', { text: t })); } });
    ul.parentNode.hidden = !ul.firstChild;
  }

  function renderizar(d) {
    var classes = Array.isArray(d.classes) ? d.classes.filter(function (c) { return c && typeof c.nome === 'string' && numeroValido(c.disponiveis); }) : [];
    if (d.verificado !== true || !classes.length) {
      mostrarPendente('Os números ainda não foram publicados nesta versão do site.');
      return;
    }
    pendente.hidden = true;
    conteudo.hidden = false;

    var maior = Math.max.apply(null, classes.map(function (c) { return c.disponiveis; })) || 1;
    var total = classes.reduce(function (s, c) { return s + c.disponiveis; }, 0);
    var corpo = $('tabela-classes');
    limpar(corpo);
    classes.forEach(function (c) {
      var barra = h('div', { class: 'regua-barra', role: 'img', 'aria-label': inteiro(c.disponiveis) + ' imagens de ' + c.nome }, [h('span')]);
      barra.firstChild.style.width = (c.disponiveis / maior) * 100 + '%';
      var treino = numeroValido(c.usadas_no_treino) ? inteiro(c.usadas_no_treino) : 'ainda não definido';
      corpo.appendChild(h('tr', {}, [
        h('th', { scope: 'row', text: c.nome }),
        h('td', { class: 'num', text: inteiro(c.disponiveis) }),
        h('td', { class: 'num', text: treino }),
        h('td', {}, [barra]),
        h('td', { text: typeof c.observacao === 'string' ? c.observacao : '' })
      ]));
    });
    $('total-disponiveis').textContent = inteiro(total);
    $('data-atualizacao').textContent = typeof d.atualizado_em === 'string' && d.atualizado_em ? d.atualizado_em : 'data não informada';
    $('origem-numeros').textContent = typeof d.origem_dos_numeros === 'string' && d.origem_dos_numeros ? d.origem_dos_numeros : 'origem não informada';

    var aux = Array.isArray(d.auxiliares) ? d.auxiliares.filter(function (a) { return a && typeof a.nome === 'string'; }) : [];
    var ulAux = $('lista-auxiliares');
    limpar(ulAux);
    aux.forEach(function (a) {
      var t = a.nome + (numeroValido(a.quantidade) ? ': ' + inteiro(a.quantidade) + ' imagens' : '') + (a.observacao ? '. ' + a.observacao : '');
      ulAux.appendChild(h('li', { text: t }));
    });
    ulAux.parentNode.hidden = !aux.length;

    lista('lista-fontes', d.fontes);
    lista('lista-criterios', d.criterios);
  }

  fetch('data/dataset.json', { headers: { Accept: 'application/json' }, cache: 'no-store' })
    .then(function (r) { if (!r.ok) { throw new Error('http'); } return r.json(); })
    .then(renderizar)
    .catch(function () { mostrarPendente('Não foi possível carregar o arquivo de dados do dataset.'); });
})();
