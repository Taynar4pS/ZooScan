<?php
/**
 * MODELO de configuracao. NAO coloque segredos neste arquivo.
 *
 * Como usar:
 *   1. Copie este arquivo para /home/SEU_USUARIO/zooscan_config/config.php
 *      (uma pasta ao lado de public_html, fora do alcance do navegador).
 *   2. Preencha os valores abaixo no arquivo copiado.
 *   3. O arquivo copiado NUNCA vai para o GitHub.
 *
 * Alternativa: salvar como api/includes/config.local.php (essa pasta e bloqueada pelo .htaccess).
 */
return [
    // Endereco do servico Python (sem barra no final). Vazio = "analise indisponivel".
    // Exemplo: 'https://api.exemplo.com'
    'analysis_api_url' => 'http://127.0.0.1:8000',,

    // Chave secreta combinada com a frente de IA (cabecalho X-API-Key). Use 32 caracteres ou mais.
    'analysis_api_key' => 'ZooScan_Teste_2026_Chave_32Caracteres!',,

    // Onde as imagens ficam guardadas. Vazio = pasta "zooscan_storage" ao lado de public_html.
    'storage_path' => __DIR__ . '/../../data/uploads',

    'max_upload_bytes' => 5 * 1024 * 1024, // 5 MB
    'retencao_horas' => 24,                // imagens sao apagadas depois deste prazo
    'limite_diario' => 500,                // analises por dia (0 = sem limite)

    // Para usar api/verificar_ambiente.php, invente um valor longo e aleatorio. Vazio = desligado.
    'diagnostico_chave' => '',

    // Banco MySQL criado no cPanel (veja banco/schema.sql). Deixe 'nome' vazio para rodar sem banco.
    'db' => [
        'host' => 'localhost',
        'nome' => '',     // ex.: usuario_zooscan
        'usuario' => '',  // ex.: usuario_zoouser
        'senha' => '',
        'charset' => 'utf8mb4',
    ],
];
