<?php
/**
 * POST /api/analisar.php  (campo de arquivo: "imagem")
 * Recebe a imagem do navegador, valida, guarda com seguranca e pede a analise ao servico Python.
 * Responde sempre no mesmo formato: {state, request_id, message, result[, code]}.
 *   state = unavailable | completed | inconclusive | error
 */
define('ZOOSCAN_API', true);
require __DIR__ . '/includes/bootstrap.php';
require __DIR__ . '/includes/banco.php';
require __DIR__ . '/includes/imagem.php';
require __DIR__ . '/includes/cliente_ia.php';

zs_cabecalhos_json();
$request_id = zs_uuid_v4();
$GLOBALS['zs_request_id'] = $request_id;

if ((isset($_SERVER['REQUEST_METHOD']) ? $_SERVER['REQUEST_METHOD'] : '') !== 'POST') {
    header('Allow: POST');
    zs_responder(zs_envelope('error', $request_id, zs_mensagem('method_not_allowed'), null, 'method_not_allowed'), 405);
}

$config = zs_config();
$limite_mb = (int) round($config['max_upload_bytes'] / 1048576);
$pdo = zs_pdo($config);

// 1. Limite diario de analises (protege o armazenamento sem precisar guardar IP)
if ($pdo && $config['limite_diario'] > 0) {
    $hoje = zs_contar_desde($pdo, gmdate('Y-m-d 00:00:00'));
    if ($hoje !== null && $hoje >= $config['limite_diario']) {
        zs_responder(zs_envelope('error', $request_id, zs_mensagem('daily_limit'), null, 'daily_limit'), 429);
    }
}

// 2. Validacao do arquivo
$validado = zs_validar_upload($config);
if (!$validado['ok']) {
    zs_responder(
        zs_envelope('error', $request_id, zs_mensagem($validado['codigo'], $limite_mb), null, $validado['codigo']),
        $validado['http']
    );
}

// 3. Armazenamento (pasta fora do alcance do navegador, nome aleatorio)
$pasta = $config['storage_path'] . '/uploads';
$salvo = zs_salvar_upload($validado, $pasta);
if ($salvo === null) {
    zs_log('nao foi possivel gravar em ' . $pasta . ' (confira a pasta e as permissoes)');
    zs_responder(zs_envelope('error', $request_id, zs_mensagem('storage_unavailable'), null, 'storage_unavailable'), 500);
}

// Limpeza de arquivos antigos, sem precisar de cron (roda em cerca de 1 de cada 20 envios)
if (random_int(1, 20) === 1) {
    zs_limpar_antigos($pasta, $config['retencao_horas']);
    zs_marcar_removidos($pdo, gmdate('Y-m-d H:i:s', time() - ((int) $config['retencao_horas'] * 3600)));
}

// 4. Analise pelo servico Python (se nao estiver configurado, informa que esta indisponivel)
$analise = zs_analisar($config, $validado, $salvo['caminho'], $request_id);

// 5. Registro no banco (falha no banco nao atrapalha o usuario)
$resultado = $analise['result'];
zs_registrar($pdo, [
    'request_id' => $request_id,
    'estado' => $analise['state'],
    'codigo' => $analise['code'] === 'ok' ? null : $analise['code'],
    'modelo_nome' => $resultado ? $resultado['model']['name'] : null,
    'modelo_versao' => $resultado ? $resultado['model']['version'] : null,
    'result_status' => $resultado ? $resultado['result_status'] : null,
    'predicoes_json' => $resultado ? json_encode($resultado['predictions'], JSON_UNESCAPED_UNICODE) : null,
    'arquivo' => $salvo['nome'],
]);

zs_responder(
    zs_envelope($analise['state'], $request_id, $analise['message'], $resultado, $analise['code'] === 'ok' ? null : $analise['code']),
    $analise['http']
);
