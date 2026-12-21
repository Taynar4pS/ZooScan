# Publicar o ZooScan na HostGator (hospedagem compartilhada)

Guia em passos pequenos. Faça um passo por vez e confira o resultado antes de seguir.

> **Estado dos testes:** o site foi testado no computador de desenvolvimento com uma API Python **simulada** (só para testar a comunicação). **Ainda não foi testado na HostGator.** O passo 7 existe justamente para descobrir, em uma única consulta, o que o seu plano permite.

## O que há na pasta

```
zooscan_site/
├── index.html, analise.html, dataset.html, metodologia.html
├── css/zooscan.css
├── js/analise.js, js/dataset.js
├── data/dataset.json          <- números do dataset (veja o passo 10)
├── api/
│   ├── analisar.php           <- recebe a imagem e pede a análise
│   ├── status.php             <- diz se a análise está disponível
│   ├── verificar_ambiente.php <- diagnóstico (desligado por padrão; apague depois de usar)
│   ├── config.example.php     <- MODELO de configuração (sem segredos)
│   └── includes/              <- código interno (bloqueado pelo .htaccess)
├── banco/schema.sql           <- NÃO vai para o site; é importado no phpMyAdmin
├── docs/                      <- NÃO vai para o site; este guia e o contrato da API
└── .htaccess                  <- HTTPS e cabeçalhos de segurança
```

## Passo a passo

### 1. Ative o HTTPS (antes de tudo)
No cPanel, abra **SSL/TLS Status** e confira se o domínio tem certificado ativo (AutoSSL). O `.htaccess` do site redireciona tudo para HTTPS. Se o certificado não estiver ativo, o site fica inacessível.

### 2. Escolha a versão do PHP
No cPanel, abra **MultiPHP Manager** (ou **Select PHP Version**) e escolha **PHP 7.4 ou mais nova** (8.1 ou 8.2 é o ideal). Em **Extensions**, confirme que estão ativas: `curl`, `fileinfo`, `mbstring`, `pdo_mysql` (e `gd`, que é opcional).

### 3. Crie o banco de dados
1. No cPanel, abra **Bancos de dados MySQL**.
2. Crie um banco (por exemplo `zooscan`) e um usuário com senha forte.
3. Adicione o usuário ao banco com **todos os privilégios**.
4. Anote os nomes completos, que no cPanel ganham prefixo (por exemplo `meuuser_zooscan` e `meuuser_zoouser`).
5. Abra o **phpMyAdmin**, escolha o banco, vá em **Importar** e envie o arquivo `banco/schema.sql`.

Resultado esperado: aparece a tabela `analises`.

### 4. Crie a pasta de configuração, fora do site
No **Gerenciador de Arquivos**, na pasta pessoal (`/home/SEU_USUARIO/`, **ao lado** de `public_html`, e não dentro dela), crie a pasta `zooscan_config`.

### 5. Crie o arquivo de configuração
1. Copie o conteúdo de `api/config.example.php` para um arquivo novo, `/home/SEU_USUARIO/zooscan_config/config.php`.
2. Preencha o bloco `db` com os dados do passo 3.
3. Deixe `analysis_api_url` e `analysis_api_key` **vazios por enquanto**. Assim a plataforma mostra "análise indisponível", que é o comportamento correto sem a API.
4. Para o passo 7, invente um valor longo e aleatório em `diagnostico_chave`.

Este arquivo **nunca** vai para o GitHub.

### 6. Envie os arquivos do site
Envie para `public_html` (ou para uma subpasta) tudo **menos** as pastas `banco/` e `docs/`. Inclua o `.htaccess`, que é um arquivo oculto: no Gerenciador de Arquivos, ative "Mostrar arquivos ocultos".

### 7. Rode o diagnóstico do ambiente
Abra no navegador:

```
https://SEU-DOMINIO/api/verificar_ambiente.php?chave=VALOR_DE_diagnostico_chave
```

Leia o campo `resumo`. Se ele disser **"Ambiente pronto para a plataforma"**, siga em frente. Se listar itens com problema, veja o `detalhe` de cada um:

| Item | O que fazer |
|---|---|
| `extensao_*` | Ative a extensão no passo 2. |
| `upload_max_filesize` / `post_max_size` | No cPanel, **MultiPHP INI Editor**: suba para pelo menos `8M` e `10M`. |
| `armazenamento_gravavel` | A pasta `zooscan_storage` precisa ser criada e gravável. Crie-a em `/home/SEU_USUARIO/` com permissão 750. |
| `armazenamento_fora_do_site` | Mova a pasta para fora de `public_html`, ou defina `storage_path` no `config.php`. |
| `banco_conexao` / `banco_tabela_analises` | Confira os dados do banco e se importou o `schema.sql`. |
| `https` | Confira o passo 1. |

Quando terminar, **apague o arquivo `api/verificar_ambiente.php` do servidor** e esvazie `diagnostico_chave`.

### 8. Teste a plataforma sem a API
1. Abra `https://SEU-DOMINIO/analise.html`. Deve aparecer "A análise automatizada ainda não está disponível".
2. Escolha uma imagem fictícia (JPG, PNG ou WEBP), marque a confirmação e clique em **Analisar imagem**.
3. Resultado esperado: **"Análise automatizada indisponível"**, dizendo que a imagem foi recebida e que nenhum resultado foi gerado.
4. No phpMyAdmin, a tabela `analises` deve ter uma linha com `estado = unavailable` e `codigo = not_configured`.

Este é o estado correto para a demonstração, caso a API ainda não exista.

### 9. Quando a API Python estiver pronta
1. A frente de IA informa a URL (com `https://`) e a chave, conforme `docs/CONTRATO_API_ANALISE.md`.
2. Preencha `analysis_api_url` e `analysis_api_key` no `config.php`.
3. Abra `https://SEU-DOMINIO/api/status.php`. Deve aparecer `"state":"available"`, com o nome do modelo. (O resultado fica guardado por 30 segundos.)
4. Refaça o teste do passo 8. Agora deve aparecer o resultado experimental.
5. Se algo falhar, veja o log de erros em **cPanel > Erros** (ou o arquivo `error_log`). As linhas da plataforma começam com `[ZooScan]` e nunca trazem a chave.

### 10. Números da página Dataset
A página só mostra números que estiverem em `data/dataset.json`, e enquanto `"verificado": false` ela avisa que os números ainda não foram publicados. Para publicar, preencha com os dados **do inventário real**:

```json
{
  "versao_formato": 1,
  "verificado": true,
  "atualizado_em": "AAAA-MM-DD",
  "origem_dos_numeros": "inventário atual do projeto (arquivo X, data Y)",
  "classes": [
    { "nome": "Nome da classe", "disponiveis": 0, "usadas_no_treino": null, "observacao": "" }
  ],
  "auxiliares": [
    { "nome": "Others", "quantidade": 0, "observacao": "coleção auxiliar, não é classe" }
  ],
  "fontes": [],
  "criterios": []
}
```

Use `null` em `usadas_no_treino` até a frente de IA definir a divisão de treino. Não escreva números que você não conferiu.

> **Atenção:** o último inventário que você me mostrou tinha 608 (Monkeypox), 393 (Healthy), 20 (Esporotricose) e 3 (Leish) imagens, e o seu resumo do projeto cita 100, 100, 23 e 15. Decida qual conjunto é o oficial para o hackathon antes de publicar.

## GitHub

- Garanta que `config.php`, `config.local.php`, a pasta `zooscan_storage` e quaisquer `.env` estão no `.gitignore` (o `.gitignore` deste pacote já cobre isso para a pasta do site).
- `api/config.example.php` pode ir para o GitHub: não tem segredos.
- Não suba as imagens do dataset sem decidir antes: arquivos acima de 100 MB são recusados, e as licenças de algumas imagens podem não permitir redistribuição.

## Problemas comuns

| Sintoma | Causa provável |
|---|---|
| Página em branco ou erro 500 em `api/` | PHP abaixo de 7.4, ou erro no `config.php`. Veja o log de erros. |
| "O arquivo passa do limite de 5 MB" com imagem pequena | `upload_max_filesize` ou `post_max_size` baixos (passo 7). |
| Site em loop de redirecionamento | Certificado ativo, mas proxy/CDN em frente. Remova o bloco `RewriteRule` do `.htaccess`, só depois de confirmar o HTTPS de outra forma. |
| Estilos não carregam e o console mostra "Content Security Policy" | Algum arquivo externo foi adicionado ao site. A política só permite arquivos do próprio site. |
| `status.php` sempre "unavailable" com a API configurada | Confira URL (https), chave, e se a API responde em `/v1/health`. O código do motivo aparece no campo `code`. |

## Segurança (resumo do que já está feito)

- Tipo real da imagem conferido pelo conteúdo, limite de tamanho e de dimensões, nome aleatório, pasta fora do site, imagem nunca executada.
- Consultas ao banco com prepared statements.
- Chave da API e senha do banco apenas no `config.php`, fora do site e do GitHub.
- Resposta da API validada contra o contrato: campos desconhecidos são descartados, e textos entram na página sem HTML.
- Sem nome, CPF, IP ou metadados guardados. Imagens apagadas após 24 horas.

**Não coberto:** o site não tem login nem proteção contra robôs além do limite diário de análises. Para um hackathon com dados fictícios isso é aceitável, mas não é suficiente para uso real.
