<?php
/**
 * GET /api/status.php
 * Diz se a analise automatizada esta disponivel (pergunta ao /v1/health do servico Python).
 * Resposta: {state: "available"|"unavailable", code, model, classes}.
 * O resultado fica guardado por 30 segundos para nao sobrecarregar o servico.
 */
define('ZOOSCAN_API', true);
require __DIR__ . '/includes/bootstrap.php';
require __DIR__ . '/includes/cliente_ia.php';

zs_cabecalhos_json();
$GLOBALS['zs_request_id'] = '';
$config = zs_config();

$indisponivel = function ($codigo) {
    zs_responder(['state' => 'unavailable', 'code' => $codigo, 'model' => null, 'classes' => []]);
};

if ((isset($_SERVER['REQUEST_METHOD']) ? $_SERVER['REQUEST_METHOD'] : '') !== 'GET') {
    header('Allow: GET');
    zs_responder(['state' => 'unavailable', 'code' => 'method_not_allowed', 'model' => null, 'classes' => []], 405);
}
if (trim((string) $config['analysis_api_url']) === '') {
    $indisponivel('not_configured');
}

$pasta_cache = $config['storage_path'] . '/cache';
$arquivo_cache = $pasta_cache . '/status.json';
if (is_file($arquivo_cache) && (time() - filemtime($arquivo_cache)) < 30) {
    $guardado = json_decode((string) @file_get_contents($arquivo_cache), true);
    if (is_array($guardado) && isset($guardado['state'])) {
        zs_responder($guardado);
    }
}

$r = zs_chamar_api($config, 'GET', '/v1/health', null, zs_uuid_v4(), 3, 5);
if ($r['falha'] !== null) {
    $resposta = ['state' => 'unavailable', 'code' => $r['falha'], 'model' => null, 'classes' => []];
} else {
    $saude = zs_normalizar_health($r['json']);
    $resposta = $saude['available'] && $r['http'] === 200
        ? ['state' => 'available', 'code' => 'ok', 'model' => $saude['model'], 'classes' => $saude['classes']]
        : ['state' => 'unavailable', 'code' => $r['http'] === 401 ? 'api_key_rejected' : 'model_unavailable', 'model' => null, 'classes' => []];
}

if (zs_preparar_pasta($pasta_cache)) {
    @file_put_contents($arquivo_cache, json_encode($resposta, JSON_UNESCAPED_UNICODE), LOCK_EX);
}
zs_responder($resposta);
