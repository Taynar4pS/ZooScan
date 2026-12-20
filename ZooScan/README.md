# ZooScan — site de portfólio

Site institucional estático em HTML, CSS e JavaScript, preparado para hospedagem compartilhada. Apresenta o ZooScan como projeto experimental de visão computacional para análise de imagens de lesões cutâneas e apoio à identificação de padrões associados a zoonoses que afetam a pele.

## Estrutura
- `index.html`: conteúdo e estrutura da página.
- `css/style.css`: identidade visual e responsividade.
- `js/script.js`: menu mobile e ano automático.
- `assets/images/`: pasta reservada para imagens futuras.

## Visualizar localmente
Abra `index.html` no navegador. Para desenvolvimento, também pode usar o recurso de servidor local do PyCharm.

## Publicar na HostGator
1. Entre no cPanel da hospedagem.
2. Abra o Gerenciador de Arquivos.
3. Acesse `public_html` (ou a pasta do domínio/subdomínio).
4. Envie o conteúdo desta pasta, mantendo `css`, `js` e `assets`.
5. Confirme que `index.html` ficou diretamente na raiz pública do domínio.

## Atualização dos dados
Os números do dataset estão escritos no HTML nesta primeira versão:
- Monkeypox: 100/100
- Healthy: 100/100
- Esporotricose: 23/100
- Leishmaniose cutânea: 15/100
- Total: 238/400

Atualize esses valores no `index.html` quando a coleta avançar.

## Observação de escopo
O ZooScan é apresentado como projeto experimental em desenvolvimento. Seu objetivo é investigar a análise de imagens de lesões cutâneas enviadas por usuários para auxiliar na identificação de padrões associados a zoonoses que afetam a pele. O site não oferece diagnóstico, não substitui avaliação profissional e não afirma desempenho clínico validado.
