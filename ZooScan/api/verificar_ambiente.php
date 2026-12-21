<?php
/**
 * Verificacao do ambiente de hospedagem, em uma unica chamada.
 * Fica DESLIGADA enquanto "diagnostico_chave" estiver vazia no arquivo de configuracao.
 * Uso: https://SEU-SITE/api/verificar_ambiente.php?chave=VALOR_DE_diagnostico_chave
 * Nao mostra senhas nem chaves. APAGUE este arquivo do servidor depois de usar.
 */
define('ZOOSCAN_API', true);
require __DIR__ . '/includes/bootstrap.php';
require __DIR__ . '/includes/banco.php';
require __DIR__ . '/includes/cliente_ia.php';

$config = zs_config();
$chave = (string) $config['diagnostico_chave'];
$enviada = isset($_GET['chave']) ? (string) $_GET['chave'] : '';
if ($chave === '' || !hash_equals($chave, $enviada)) {
    http_response_code(404);
    exit;
}

zs_cabecalhos_json();
$ok = function ($condicao, $detalhe = '') {
    return ['ok' => (bool) $condicao, 'detalhe' => $detalhe];
};
$bytes = function ($valor) {
    $n = (int) $valor;
    $u = strtolower(substr(trim((string) $valor), -1));
    if ($u === 'g') {
        return $n * 1073741824;
    }
    if ($u === 'm') {
        return $n * 1048576;
    }
    if ($u === 'k') {
        return $n * 1024;
    }
    return $n;
};

$r = [];
$r['php'] = $ok(PHP_VERSION_ID >= 70400, 'versao ' . PHP_VERSION . ' (precisa de 7.4 ou mais nova) | ' . PHP_SAPI);
foreach (['curl', 'fileinfo', 'gd', 'json', 'mbstring', 'pdo_mysql'] as $ext) {
    $r['extensao_' . $ext] = $ok(extension_loaded($ext), $ext === 'gd' ? 'opcional' : 'necessaria');
}
$max_up = $bytes(ini_get('upload_max_filesize'));
$max_post = $bytes(ini_get('post_max_size'));
$r['upload_max_filesize'] = $ok($max_up >= $config['max_upload_bytes'], ini_get('upload_max_filesize') . ' (precisa de pelo menos ' . round($config['max_upload_bytes'] / 1048576) . 'M)');
$r['post_max_size'] = $ok($max_post >= $config['max_upload_bytes'], ini_get('post_max_size'));
$r['https'] = $ok(
    (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') || (isset($_SERVER['HTTP_X_FORWARDED_PROTO']) && $_SERVER['HTTP_X_FORWARDED_PROTO'] === 'https'),
    'esta consulta chegou por HTTPS?'
);
$r['arquivo_de_configuracao'] = $ok($config['_arquivo_config'] !== null, $config['_arquivo_config'] !== null ? $config['_arquivo_config'] : 'nao encontrado: ver docs/DEPLOY_HOSTGATOR.md');

$pasta = $config['storage_path'];
$docroot = isset($_SERVER['DOCUMENT_ROOT']) ? realpath($_SERVER['DOCUMENT_ROOT']) : false;
$real = realpath($pasta);
$r['armazenamento_gravavel'] = $ok(zs_preparar_pasta($pasta . '/uploads'), $pasta);
$dentro = ($docroot && ($real = realpath($pasta)) && strpos($real, $docroot) === 0);
$r['armazenamento_fora_do_site'] = $ok(!$dentro, $dentro ? 'a pasta esta DENTRO do site; mova-a para fora de public_html' : 'ok');

$pdo = zs_pdo($config);
$r['banco_conexao'] = $ok($pdo !== null, $pdo ? 'conectado' : 'nao configurado ou sem conexao (veja o log de erros)');
if ($pdo) {
    try {
        $pdo->query('SELECT 1 FROM analises LIMIT 1');
        $r['banco_tabela_analises'] = $ok(true, 'existe');
    } catch (Throwable $e) {
        $r['banco_tabela_analises'] = $ok(false, 'tabela nao encontrada: importe banco/schema.sql');
    }
}

$url = trim((string) $config['analysis_api_url']);
$r['api_configurada'] = $ok($url !== '', $url !== '' ? 'URL definida' : 'vazia: a plataforma mostrara "analise indisponivel" (comportamento esperado sem a API)');
if ($url !== '') {
    $resp = zs_chamar_api($config, 'GET', '/v1/health', null, zs_uuid_v4(), 5, 10);
    $saude = $resp['falha'] === null ? zs_normalizar_health($resp['json']) : ['available' => false, 'model' => null];
    $r['api_health'] = $ok(
        $resp['falha'] === null && $resp['http'] === 200 && $saude['available'],
        $resp['falha'] !== null ? 'falha: ' . $resp['falha'] : 'HTTP ' . $resp['http'] . ($saude['available'] ? ' | modelo ' . $saude['model']['name'] . ' ' . $saude['model']['version'] : ' | modelo nao carregado')
    );
}

$falhas = [];
foreach ($r as $nome => $item) {
    if (!$item['ok'] && $nome !== 'extensao_gd' && $nome !== 'api_configurada' && $nome !== 'api_health') {
        $falhas[] = $nome;
    }
}
echo json_encode(
    ['resumo' => $falhas ? 'ATENCAO: ' . implode(', ', $falhas) : 'Ambiente pronto para a plataforma', 'itens' => $r],
    JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT
);
