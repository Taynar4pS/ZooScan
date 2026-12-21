/* ZooScan: pagina de analise.
   - Valida o arquivo no navegador (a validacao de verdade e feita pelo servidor).
   - Envia para api/analisar.php e mostra o estado ou o resultado devolvido.
   - Todo texto vindo do servidor entra na pagina por textContent (nunca innerHTML). */
(function () {
  'use strict';

  var TIPOS = { 'image/jpeg': true, 'image/png': true, 'image/webp': true };
  var TIPO_POR_EXTENSAO = { jpg: 'image/jpeg', jpeg: 'image/jpeg', png: 'image/png', webp: 'image/webp' };
  var MAX_BYTES = 5 * 1024 * 1024;
  var TEMPO_LIMITE_MS = 45000;

  var $ = function (id) { return document.getElementById(id); };
  var el = {
    form: $('form-analise'),
    zona: $('zona'),
    entrada: $('entrada-arquivo'),
    previa: $('previa'),
    vazio: $('vazio'),
    info: $('info-arquivo'),
    msg: $('msg-arquivo'),
    consent: $('consentimento'),
    analisar: $('btn-analisar'),
    limpar: $('btn-limpar'),
    servico: $('estado-servico'),
    titulo: $('titulo-resultado'),
    corpo: $('corpo-resultado'),
    blocoClasses: $('bloco-classes'),
    listaClasses: $('lista-classes')
  };

  var arquivo = null;
  var urlPrevia = null;
  var enviando = false;

  /* ---------- utilidades ---------- */
  function h(tag, props, filhos) {
    var n = document.createElement(tag);
    Object.keys(props || {}).forEach(function (k) {
      if (k === 'class') { n.className = props[k]; }
      else if (k === 'text') { n.textContent = props[k]; }
      else { n.setAttribute(k, props[k]); }
    });
    (filhos || []).forEach(function (f) {
      if (f === null || f === undefined) { return; }
      n.appendChild(typeof f === 'string' ? document.createTextNode(f) : f);
    });
    return n;
  }

  function limpar(no) { while (no.firstChild) { no.removeChild(no.firstChild); } }

  function tamanhoLegivel(bytes) {
    if (bytes < 1024 * 1024) { return Math.max(1, Math.round(bytes / 1024)) + ' KB'; }
    return (bytes / 1048576).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + ' MB';
  }

  function tipoDoArquivo(f) {
    if (f.type) { return f.type; }
    var ext = (f.name.split('.').pop() || '').toLowerCase();
    return TIPO_POR_EXTENSAO[ext] || '';
  }

  /* ---------- escolha do arquivo ---------- */
  function mostrarErroArquivo(texto) {
    if (texto) { el.msg.textContent = texto; el.msg.hidden = false; }
    else { el.msg.textContent = ''; el.msg.hidden = true; }
  }

  function atualizarBotoes() {
    el.analisar.disabled = !(arquivo && el.consent.checked) || enviando;
    el.limpar.disabled = !arquivo || enviando;
  }

  function removerImagem() {
    if (urlPrevia) { URL.revokeObjectURL(urlPrevia); urlPrevia = null; }
    arquivo = null;
    el.entrada.value = '';
    el.previa.hidden = true;
    el.previa.removeAttribute('src');
    el.vazio.hidden = false;
    el.info.textContent = 'Nenhum arquivo escolhido. Aceitamos JPG, PNG e WEBP, até 5 MB.';
    mostrarErroArquivo('');
    atualizarBotoes();
  }

  function escolher(f) {
    mostrarErroArquivo('');
    if (!f) { return; }
    if (!TIPOS[tipoDoArquivo(f)]) {
      removerImagem();
      mostrarErroArquivo('Formato não aceito. Escolha uma imagem JPG, PNG ou WEBP.');
      return;
    }
    if (f.size > MAX_BYTES) {
      removerImagem();
      mostrarErroArquivo('O arquivo tem ' + tamanhoLegivel(f.size) + ' e passa do limite de 5 MB. Escolha uma imagem menor.');
      return;
    }
    if (f.size === 0) {
      removerImagem();
      mostrarErroArquivo('O arquivo está vazio. Escolha outra imagem.');
      return;
    }
    if (urlPrevia) { URL.revokeObjectURL(urlPrevia); }
    arquivo = f;
    urlPrevia = URL.createObjectURL(f);
    el.previa.src = urlPrevia;
    el.previa.hidden = false;
    el.vazio.hidden = true;
    el.info.textContent = 'Imagem escolhida (' + tamanhoLegivel(f.size) + '). Confirme o uso da imagem e clique em Analisar.';
    limparResultado();
    atualizarBotoes();
  }

  el.entrada.addEventListener('change', function () { escolher(el.entrada.files && el.entrada.files[0]); });
  el.consent.addEventListener('change', atualizarBotoes);
  el.limpar.addEventListener('click', function () { removerImagem(); limparResultado(); });

  ['dragenter', 'dragover'].forEach(function (nome) {
    el.zona.addEventListener(nome, function (e) { e.preventDefault(); el.zona.classList.add('arrastando'); });
  });
  ['dragleave', 'drop'].forEach(function (nome) {
    el.zona.addEventListener(nome, function (e) { e.preventDefault(); el.zona.classList.remove('arrastando'); });
  });
  el.zona.addEventListener('drop', function (e) {
    var arquivos = e.dataTransfer && e.dataTransfer.files;
    if (arquivos && arquivos.length > 1) {
      mostrarErroArquivo('Envie uma imagem por vez.');
      return;
    }
    escolher(arquivos && arquivos[0]);
  });

  /* ---------- estado do servico ---------- */
  function mostrarServico(dados) {
    var disponivel = dados && dados.state === 'available' && dados.model;
    el.servico.classList.toggle('estado--ok', !!disponivel);
    el.servico.classList.toggle('estado--indisponivel', !disponivel);
    if (disponivel) {
      el.servico.textContent = 'Análise automatizada disponível. Modelo: ' + dados.model.name +
        (dados.model.version ? ', versão ' + dados.model.version : '') + '.';
      if (dados.classes && dados.classes.length) {
        limpar(el.listaClasses);
        dados.classes.forEach(function (c) { el.listaClasses.appendChild(h('li', { text: c.label_display || c.label })); });
        el.blocoClasses.hidden = false;
      }
    } else {
      el.servico.textContent = 'A análise automatizada ainda não está disponível. Você pode enviar a imagem para validação, mas nenhum resultado será gerado.';
    }
  }

  fetch('api/status.php', { headers: { Accept: 'application/json' }, cache: 'no-store' })
    .then(function (r) { return r.json(); })
    .then(mostrarServico)
    .catch(function () {
      el.servico.classList.add('estado--indisponivel');
      el.servico.textContent = 'Não foi possível verificar o serviço de análise agora.';
    });

  /* ---------- resultado ---------- */
  var AVISOS = {
    low_resolution: 'A resolução da imagem é baixa.',
    image_blurry: 'A imagem está desfocada.',
    low_confidence: 'A confiança do modelo foi baixa.',
    possible_non_skin_image: 'A imagem pode não mostrar pele.'
  };
  var MOTIVOS = {
    low_confidence: 'A confiança do modelo foi baixa para esta imagem.',
    not_skin_image: 'A imagem não parece mostrar pele.',
    poor_image_quality: 'A qualidade da imagem não é suficiente.'
  };

  function limparResultado() {
    limpar(el.corpo);
    el.corpo.appendChild(h('p', { text: 'O resultado aparece aqui depois do envio. Se o serviço de análise não estiver disponível, esta área explica o que aconteceu.' }));
  }

  function formatarPontuacao(n) {
    return Number(n).toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }

  function blocoCodigo(id) {
    if (!id) { return null; }
    return h('p', { class: 'pequeno' }, ['Código desta análise: ', h('code', { class: 'cod-analise', text: id })]);
  }

  function blocoAvisos(avisos) {
    if (!avisos || !avisos.length) { return null; }
    var itens = avisos.map(function (a) {
      return h('li', { text: AVISOS[a] || 'O modelo detectou uma limitação de qualidade na imagem.' });
    });
    return h('div', {}, [h('h3', { text: 'Avisos sobre a imagem' }), h('ul', {}, itens)]);
  }

  function renderizar(resp) {
    limpar(el.corpo);
    var r = resp.result;
    var filhos = [];

    if (resp.state === 'completed' && r && r.predictions && r.predictions.length) {
      el.titulo.textContent = 'Resultado experimental';
      filhos.push(h('div', { class: 'nota' }, [
        h('p', { text: 'Este resultado não é um diagnóstico. A pontuação é uma saída do modelo, não a chance de a pessoa ter a doença.' })
      ]));
      r.predictions.forEach(function (p) {
        var barra = h('div', { class: 'regua-barra', role: 'img', 'aria-label': 'Pontuação ' + formatarPontuacao(p.score) }, [h('span')]);
        barra.firstChild.style.width = Math.max(0, Math.min(1, p.score)) * 100 + '%';
        filhos.push(h('div', { class: 'previsao' }, [
          h('div', { class: 'rotulo-previsao' }, [h('span', { text: p.label_display }), h('span', { text: formatarPontuacao(p.score) })]),
          barra
        ]));
      });
      filhos.push(h('p', { class: 'pequeno', text: 'Modelo: ' + r.model.name + (r.model.version ? ', versão ' + r.model.version : '') + '. Tipo de pontuação: ' + r.model.score_type + '. Modelo experimental.' }));
      filhos.push(blocoAvisos(r.warnings));
    } else if (resp.state === 'inconclusive' && r) {
      el.titulo.textContent = 'Análise inconclusiva';
      filhos.push(h('p', { text: 'Não foi possível concluir a análise desta imagem.' }));
      filhos.push(h('p', { text: MOTIVOS[r.reason] || 'O modelo preferiu não classificar esta imagem.' }));
      filhos.push(h('p', { class: 'pequeno', text: 'Tente outra imagem, com boa luz e boa definição. Nenhuma classe foi atribuída.' }));
      filhos.push(blocoAvisos(r.warnings));
    } else if (resp.state === 'unavailable') {
      el.titulo.textContent = 'Análise automatizada indisponível';
      filhos.push(h('p', { text: resp.message }));
      filhos.push(h('p', { class: 'pequeno', text: 'A imagem foi validada e recebida. Nenhum resultado foi gerado, e a plataforma não simula análises.' }));
    } else {
      el.titulo.textContent = 'Não foi possível analisar';
      filhos.push(h('p', { class: 'erro', text: resp.message || 'Ocorreu um erro. Tente de novo.' }));
      filhos.push(h('p', { class: 'pequeno', text: 'Escolha outra imagem ou tente de novo em alguns minutos.' }));
    }
    filhos.push(blocoCodigo(resp.request_id));
    filhos.forEach(function (f) { if (f) { el.corpo.appendChild(f); } });
  }

  function renderizarFalhaDeRede(tipo) {
    limpar(el.corpo);
    el.titulo.textContent = 'Não foi possível analisar';
    el.corpo.appendChild(h('p', { class: 'erro', text: tipo === 'tempo'
      ? 'O servidor demorou demais para responder. Tente de novo em alguns minutos.'
      : 'Não foi possível falar com o servidor. Confira sua conexão e tente de novo.' }));
  }

  /* ---------- envio ---------- */
  el.form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!arquivo || !el.consent.checked || enviando) { return; }
    enviando = true;
    atualizarBotoes();

    el.titulo.textContent = 'Analisando';
    limpar(el.corpo);
    el.corpo.appendChild(h('p', { text: 'Enviando e analisando a imagem. Isso pode levar alguns segundos.' }));
    el.corpo.appendChild(h('div', { class: 'andamento', role: 'progressbar', 'aria-label': 'Analisando a imagem' }));

    var dados = new FormData();
    dados.append('imagem', arquivo);
    var controle = new AbortController();
    var cronometro = setTimeout(function () { controle.abort(); }, TEMPO_LIMITE_MS);

    fetch('api/analisar.php', { method: 'POST', body: dados, signal: controle.signal, headers: { Accept: 'application/json' } })
      .then(function (r) { return r.text(); })
      .then(function (texto) {
        var json = null;
        try { json = JSON.parse(texto); } catch (err) { json = null; }
        if (!json || typeof json.state !== 'string') { throw new Error('resposta-invalida'); }
        renderizar(json);
      })
      .catch(function (err) { renderizarFalhaDeRede(err && err.name === 'AbortError' ? 'tempo' : 'rede'); })
      .then(function () {
        clearTimeout(cronometro);
        enviando = false;
        atualizarBotoes();
        el.titulo.focus();
      });
  });

  atualizarBotoes();
})();
