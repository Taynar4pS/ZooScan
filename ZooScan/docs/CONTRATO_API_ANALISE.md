# Contrato de integração: plataforma ZooScan (PHP) ↔ API de análise (Python)

**Status:** RASCUNHO v1.0, de 20/12/2026, para acordo entre as duas frentes.
**Local sugerido no repositório:** `docs/CONTRATO_API_ANALISE.md`

> Os valores nos exemplos JSON são **ilustrativos do formato**. Não representam nenhum resultado real de modelo.

## 1. Quem faz o quê

| Frente | Responsabilidade |
|---|---|
| **Plataforma web** (HTML/CSS/JS, PHP, MySQL) | Receber e validar a imagem, guardá-la com segurança, chamar a API de análise, exibir o resultado ou o estado informativo. |
| **Inteligência artificial** (Python) | Dataset, treino, avaliação, métricas, código de inferência e **esta API**. |

```
Navegador ──(1) upload──▶ PHP na HostGator ──(2) HTTPS + chave──▶ API Python
         ◀──(4) estado/resultado ──        ◀──(3) JSON ────────
```

- O **navegador nunca chama a API Python diretamente**. Quem chama é o PHP. Assim a chave da API não fica exposta e não é preciso configurar CORS.
- Cada frente só altera os próprios arquivos. Mudanças neste contrato são combinadas entre as duas e registradas na seção 11.

## 2. Princípios

1. A plataforma **nunca inventa** classe, probabilidade, acurácia ou métrica. Só exibe o que a API devolver.
2. Se a API não estiver configurada ou disponível, a plataforma mostra um estado informativo ("análise automatizada ainda não disponível"). Não há resultado simulado.
3. O resultado é **experimental** e **não é diagnóstico**. A plataforma exibe esse aviso sempre ao lado de qualquer resultado.
4. Nenhum dado pessoal trafega entre as partes: só os bytes da imagem e um identificador aleatório de requisição.
5. A API não decide nada sobre a interface. Ela devolve dados e códigos, e a plataforma escolhe os textos.

## 3. Convenções gerais

- **Protocolo:** HTTPS obrigatório em produção. A URL base fica na variável `ANALYSIS_API_URL` (a definir pela frente de IA), por exemplo `https://exemplo.com`.
- **Versionamento:** o caminho começa com `/v1`. Campos novos e opcionais podem ser acrescentados sem mudar a versão. Qualquer mudança que quebre o formato vira `/v2`.
- **Formato:** respostas em JSON, UTF-8, com `Content-Type: application/json`.
- **Autenticação:** cabeçalho `X-API-Key: <segredo compartilhado>`, com no mínimo 32 caracteres aleatórios. O segredo nunca vai para o GitHub nem para o navegador. Fica em arquivo de configuração do PHP, fora do repositório.
- **Rastreio:** o PHP envia `X-Request-ID` (UUID v4) em cada chamada. A API o devolve no corpo (`request_id`) e o usa nos logs.
- **Tempos limite do PHP:** conexão de 5 s e resposta total de 30 s. Não há tentativas automáticas, para evitar processar a mesma imagem duas vezes.

## 4. `GET /v1/health`

Verifica se a API está no ar e se o modelo está carregado. O PHP usa esta chamada para decidir se mostra "análise disponível" ou "indisponível".

**Cabeçalhos:** `X-API-Key`.

**Resposta `200`** (modelo carregado):

```json
{
  "status": "ok",
  "contract_version": "1.0",
  "model_loaded": true,
  "model": {
    "name": "nome-do-modelo",
    "version": "0.0.0",
    "experimental": true,
    "score_type": "softmax",
    "classes": [
      { "label": "classe_a", "label_display": "Classe A" },
      { "label": "classe_b", "label_display": "Classe B" }
    ]
  }
}
```

**Resposta `503`** (API no ar, mas o modelo não está carregado): mesmo formato, com `"status": "unavailable"`, `"model_loaded": false` e sem o campo `model`.

A lista de classes vem **da API**. A plataforma não deixa nenhuma classe escrita no código e mostra o que a API informar.

## 5. `POST /v1/analyze`

Analisa **uma** imagem.

### Requisição

| Item | Valor |
|---|---|
| Método | `POST` |
| Content-Type | `multipart/form-data` |
| Cabeçalhos | `X-API-Key` (obrigatório), `X-Request-ID` (UUID v4, enviado pelo PHP) |
| Campo `image` | arquivo da imagem (obrigatório, um por requisição) |
| Formatos | JPEG, PNG e WEBP (tipos `image/jpeg`, `image/png`, `image/webp`) |
| Tamanho máximo | 5 MB (proposta, ver seção 10) |

O PHP já valida tipo real, tamanho e se o arquivo é uma imagem legível antes de enviar. **Mesmo assim, a API deve revalidar tudo**, porque não deve confiar em quem chama.

Não há outros campos. A API não recebe nome de arquivo nem informação sobre a pessoa.

### Resposta `200`: imagem analisada com resultado

```json
{
  "contract_version": "1.0",
  "request_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "result_status": "classified",
  "model": {
    "name": "nome-do-modelo",
    "version": "0.0.0",
    "experimental": true,
    "score_type": "softmax"
  },
  "predictions": [
    { "label": "classe_a", "label_display": "Classe A", "score": 0.5 },
    { "label": "classe_b", "label_display": "Classe B", "score": 0.3 },
    { "label": "classe_c", "label_display": "Classe C", "score": 0.2 }
  ],
  "warnings": [],
  "processing_ms": 0
}
```

### Resposta `200`: análise inconclusiva

Quando o modelo não consegue (ou não deve) classificar, por exemplo por baixa confiança ou por a imagem não parecer pele, ele **pode se abster**. Isso é uma resposta válida, não um erro.

```json
{
  "contract_version": "1.0",
  "request_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "result_status": "inconclusive",
  "reason": "low_confidence",
  "model": { "name": "nome-do-modelo", "version": "0.0.0", "experimental": true, "score_type": "softmax" },
  "predictions": [],
  "warnings": ["low_resolution"],
  "processing_ms": 0
}
```

### Campos da resposta

| Campo | Tipo | Obrigatório | Significado |
|---|---|---|---|
| `contract_version` | string | sim | Versão deste contrato (`"1.0"`). |
| `request_id` | string | sim | O mesmo `X-Request-ID` recebido. Se não vier, a API gera um. |
| `result_status` | string | sim | `"classified"` ou `"inconclusive"`. |
| `reason` | string | só se `inconclusive` | Código curto do motivo (ex.: `low_confidence`, `not_skin_image`, `poor_image_quality`). |
| `model.name`, `model.version` | string | sim | Identificam o modelo que gerou o resultado (rastreabilidade). |
| `model.experimental` | boolean | sim | `true` enquanto o modelo não tiver validação adequada. |
| `model.score_type` | string | sim | `"softmax"`, `"sigmoid"` ou `"uncalibrated"`. Diz como interpretar `score`. |
| `predictions` | array | sim | Ordenado do maior para o menor `score`. Vazio se `inconclusive`. |
| `predictions[].label` | string | sim | Identificador estável da classe: minúsculas, sem acento e sem espaço (ex.: `classe_a`). |
| `predictions[].label_display` | string | sim | Nome legível da classe para a interface. |
| `predictions[].score` | número | sim | De 0 a 1. Ver a regra abaixo. |
| `warnings` | array de strings | sim (pode ser `[]`) | Alertas sobre a imagem (ex.: `low_resolution`, `image_blurry`). A plataforma mostra um texto genérico para códigos que não conheça. |
| `processing_ms` | inteiro | não | Tempo de processamento, para os logs. |

**Regra sobre `score`:** é a saída do modelo, **não é probabilidade clínica**. A plataforma o exibe como "pontuação do modelo (experimental)" e **nunca** como "chance de ter a doença". Se a frente de IA validar a calibração e quiser outra apresentação, isso é combinado e registrado na seção 11.

## 6. Erros

Toda resposta de erro tem este formato:

```json
{
  "error": {
    "code": "unsupported_media_type",
    "message": "Descrição técnica para os logs.",
    "request_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7"
  }
}
```

`message` é só para os logs e **nunca é mostrada ao usuário**. O PHP decide o texto da interface a partir de `code`.

| HTTP | `code` | Quando |
|---|---|---|
| 400 | `invalid_request` | Falta o campo `image`, ou há mais de um arquivo. |
| 401 | `unauthorized` | `X-API-Key` ausente ou incorreta. |
| 413 | `file_too_large` | Arquivo acima do limite. |
| 415 | `unsupported_media_type` | Formato diferente de JPEG, PNG ou WEBP. |
| 422 | `invalid_image` | Arquivo corrompido ou com dimensões fora do permitido. |
| 429 | `rate_limited` | Excesso de requisições. Pode enviar o cabeçalho `Retry-After`. |
| 500 | `internal_error` | Falha inesperada da API. |
| 503 | `model_unavailable` | O modelo não está carregado. |

## 7. Comportamento da plataforma (para a frente de IA saber)

**Estados mostrados ao usuário:**

| Estado | Quando |
|---|---|
| `unavailable` | `ANALYSIS_API_URL` não configurada, `/v1/health` fora do ar, tempo limite estourado ou erro 5xx. Texto: imagem recebida, mas a análise automatizada ainda não está disponível. |
| `processing` | Enviado à API, aguardando resposta. |
| `completed` | `result_status = "classified"`. Mostra `label_display` e `score` com o aviso de uso experimental. |
| `inconclusive` | `result_status = "inconclusive"`. Texto: não foi possível concluir a análise desta imagem. |
| `error` | Erro 4xx da API ou imagem recusada na validação. Mensagem pedindo outra imagem. |

**Resposta do PHP ao navegador** (`POST /api/analisar.php`, campo `imagem`):

```json
{
  "state": "unavailable",
  "request_id": "7c9e6679-7425-40de-944b-e07fc1f90ae7",
  "message": "Imagem recebida. A análise automatizada ainda não está disponível.",
  "result": null
}
```

`state` é um de `unavailable`, `completed`, `inconclusive` ou `error`. `result` traz os campos conhecidos da resposta da API (a plataforma ignora campos desconhecidos). Quando não há resultado, a resposta inclui também `code`, um motivo técnico curto. Este formato é interno da plataforma e pode mudar sem aviso à frente de IA.

**O que a plataforma guarda no MySQL:** `request_id`, data e hora (UTC), `state`, `code` (motivo técnico, quando não há resultado), `model.name`, `model.version`, `result_status`, os pares `label`/`score` e o nome aleatório do arquivo guardado. Não guarda nome, CPF, IP, localização nem metadados da imagem.

**A imagem em si** fica em pasta não pública, com nome aleatório, e é apagada após 24 horas. A plataforma envia à API apenas os bytes da imagem, com o nome genérico `upload.<extensão>`.

**Validação feita pelo PHP antes de enviar:** tipo real pelo conteúdo do arquivo, até 5 MB, lado menor de pelo menos 64 px e no máximo 40 milhões de pixels. A plataforma também aplica um limite diário de análises.

## 8. Segurança

- HTTPS obrigatório. A chave vai só no cabeçalho `X-API-Key`.
- A API **não deve guardar a imagem recebida**: processa em memória. Se a frente de IA precisar guardar imagens, isso deve ser combinado antes e documentado aqui.
- A API não registra o conteúdo da imagem nos logs. Registra apenas `request_id`, tamanho, tempo e `result_status`.
- A API **não deve habilitar CORS**, porque quem chama é o servidor PHP, não o navegador.
- Recomenda-se limite de taxa por chave e limite de tamanho do corpo no servidor da API.
- Todas as imagens do hackathon devem ser **dados fictícios ou de domínio/licença abertos**. Nada de fotos de pessoas reais.

## 9. Como testar o contrato

PowerShell (no Windows, use `curl.exe`, porque `curl` é um apelido de outro comando):

```powershell
$env:ZOOSCAN_API_KEY = "sua-chave"
curl.exe -sS -H "X-API-Key: $env:ZOOSCAN_API_KEY" "https://SUA-API/v1/health"
curl.exe -sS -X POST "https://SUA-API/v1/analyze" `
  -H "X-API-Key: $env:ZOOSCAN_API_KEY" `
  -H "X-Request-ID: 7c9e6679-7425-40de-944b-e07fc1f90ae7" `
  -F "image=@exemplo.jpg;type=image/jpeg"
```

Bash:

```bash
curl -sS -H "X-API-Key: $ZOOSCAN_API_KEY" "https://SUA-API/v1/health"
curl -sS -X POST "https://SUA-API/v1/analyze" \
  -H "X-API-Key: $ZOOSCAN_API_KEY" \
  -H "X-Request-ID: 7c9e6679-7425-40de-944b-e07fc1f90ae7" \
  -F "image=@exemplo.jpg;type=image/jpeg"
```

**Checklist de conformidade da API** (a frente de IA marca quando cumprir):

- [ ] `GET /v1/health` responde 200 com o modelo carregado e 503 sem ele.
- [ ] `POST /v1/analyze` devolve o formato da seção 5 para uma imagem JPEG, uma PNG e uma WEBP.
- [ ] Devolve `inconclusive` (e não um erro) quando se abstém.
- [ ] Recusa com os códigos corretos: sem chave (401), formato inválido (415), arquivo grande (413), arquivo corrompido (422).
- [ ] Devolve o `request_id` recebido.
- [ ] `predictions` vem ordenado e os `label` são estáveis entre versões do modelo.
- [ ] Não guarda a imagem e não habilita CORS.

## 10. Pontos em aberto (propostas a confirmar pela frente de IA)

| # | Ponto | Proposta atual |
|---|---|---|
| 1 | Lista de classes e identificadores (`label`) | Definidos pela IA e expostos em `/v1/health`. |
| 2 | `score_type` e calibração | Informar o tipo real. Sem calibração validada, a plataforma não chama `score` de probabilidade. |
| 3 | Limites da imagem | 5 MB, JPEG/PNG/WEBP. Dimensões mínima e máxima a definir pela IA. |
| 4 | Abstenção (`inconclusive`) | A IA decide os critérios e os códigos de `reason`. |
| 5 | Onde a API vai rodar | A definir. Se o serviço "dormir" por inatividade, a primeira chamada pode passar do limite de 30 s. A IA informa o tempo de partida a frio. |
| 6 | Métricas e dados de treino exibidos no site | A plataforma só exibe números entregues pela IA em arquivo (por exemplo `metricas.json`, com origem e data), nunca escritos à mão. Formato a combinar. |
| 7 | Metadados EXIF (como GPS) | A plataforma ainda vai decidir se remove os metadados antes de enviar. Isso pode alterar levemente os pixels, então a IA deve opinar. |

## 11. Registro de alterações

| Data | Versão | Mudança |
|---|---|---|
| 20/12/2026 | 1.0 (rascunho) | Primeira versão. |
| 20/12/2026 | 1.0 (rascunho, revisão b) | Seção 7: registra o que a plataforma realmente guarda no MySQL, os limites que o PHP valida e o campo `code` na resposta ao navegador. Nenhuma mudança nos endpoints da API. |
