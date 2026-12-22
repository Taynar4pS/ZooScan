<?php
/**
 * Cliente HTTP da API de analise em Python.
 * Segue o contrato em docs/CONTRATO_API_ANALISE.md. Nada aqui inventa resultado:
 * se a API nao responder ou responder algo fora do contrato, o usuario ve um aviso, nao uma classe.
 */
if (!defined('ZOOSCAN_API')) {
    http_response_code(403);
    exit;
}

/** HTTPS sempre. HTTP so e aceito para testes na propria maquina (localhost). */
function zs_url_api_valida($url)
{
    $p = parse_url($url);
    if (!$p || empty($p['scheme']) || empty($p['host'])) {
        return false;
    }
    if (strtolower($p['scheme']) === 'https') {
        return true;
    }
    return strtolower($p['scheme']) === 'http'
        && in_array(strtolower($p['host']), ['localhost', '127.0.0.1', '[::1]'], true);
}

/**
 * Chama a API. Retorna ['falha' => codigo|null, 'http' => int, 'json' => array|null].
 * $post e o corpo multipart (ou null para GET).
 */
function zs_chamar_api(array $config, $metodo, $caminho, $post, $request_id, $conexao_s, $total_s)
{
    $saida = ['falha' => null, 'http' => 0, 'json' => null];
    $base = rtrim((string) $config['analysis_api_url'], '/');
    if ($base === '') {
        $saida['falha'] = 'not_configured';
        return $saida;
    }
    if (!zs_url_api_valida($base)) {
        zs_log('analysis_api_url invalida: use https://');
        $saida['falha'] = 'invalid_api_url';
        return $saida;
    }
    if (!function_exists('curl_init')) {
        zs_log('extensao cURL do PHP nao esta ativa');
        $saida['falha'] = 'curl_missing';
        return $saida;
    }

    $corpo = '';
    $maximo = 1000000; // respostas acima de 1 MB sao abortadas
    $ch = curl_init($base . $caminho);
    curl_setopt_array($ch, [
        CURLOPT_HTTPHEADER => [
            'Accept: application/json',
            'X-API-Key: ' . $config['analysis_api_key'],
            'X-Request-ID: ' . $request_id,
            'Expect:',
        ],
        CURLOPT_CONNECTTIMEOUT => $conexao_s,
        CURLOPT_TIMEOUT => $total_s,
        CURLOPT_FOLLOWLOCATION => false,
        CURLOPT_SSL_VERIFYPEER => true,
        CURLOPT_SSL_VERIFYHOST => 2,
        CURLOPT_WRITEFUNCTION => function ($c, $dados) use (&$corpo, $maximo) {
            $corpo .= $dados;
            return strlen($corpo) > $maximo ? 0 : strlen($dados);
        },
    ]);
    if ($metodo === 'POST') {
        curl_setopt($ch, CURLOPT_POST, true);
        curl_setopt($ch, CURLOPT_POSTFIELDS, $post);
    }
    curl_exec($ch);
    $erro = curl_errno($ch);
    $http = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
    if (PHP_VERSION_ID < 80000) {
        curl_close($ch);
    }

    if ($erro !== 0) {
        zs_log('falha de rede ao chamar a API de analise (cURL ' . $erro . ') em ' . $caminho);
        $saida['falha'] = $erro === 28 ? 'api_timeout' : ($erro === 23 ? 'api_response_too_large' : 'api_unreachable');
        return $saida;
    }
    $saida['http'] = $http;
    $json = json_decode($corpo, true);
    $saida['json'] = is_array($json) ? $json : null;
    return $saida;
}

function zs_texto($valor, $max)
{
    if (!is_string($valor)) {
        return '';
    }
    $valor = trim($valor);
    return function_exists('mb_substr') ? mb_substr($valor, 0, $max, 'UTF-8') : substr($valor, 0, $max);
}

function zs_normalizar_modelo($m)
{
    if (!is_array($m)) {
        return null;
    }
    $nome = zs_texto(isset($m['name']) ? $m['name'] : '', 80);
    if ($nome === '') {
        return null;
    }
    $tipo = isset($m['score_type']) ? $m['score_type'] : '';
    return [
        'name' => $nome,
        'version' => zs_texto(isset($m['version']) ? $m['version'] : '', 40),
        'experimental' => isset($m['experimental']) ? (bool) $m['experimental'] : true,
        'score_type' => in_array($tipo, ['softmax', 'sigmoid', 'uncalibrated'], true) ? $tipo : 'uncalibrated',
    ];
}

/** Aceita somente o formato do contrato; devolve so os campos conhecidos. Null = fora do contrato. */
function zs_normalizar_resultado($j)
{
    if (!is_array($j)) {
        return null;
    }
    $versao = isset($j['contract_version']) ? (string) $j['contract_version'] : '';
    if ($versao === '' || (int) $versao !== 1) {
        return null;
    }
    if (!isset($j['result_status']) || !in_array($j['result_status'], ['classified', 'inconclusive'], true)) {
        return null;
    }
    $modelo = zs_normalizar_modelo(isset($j['model']) ? $j['model'] : null);
    if ($modelo === null) {
        return null;
    }

    $previsoes = [];
    if (isset($j['predictions'])) {
        if (!is_array($j['predictions'])) {
            return null;
        }
        foreach (array_slice($j['predictions'], 0, 20) as $p) {
            if (!is_array($p) || !isset($p['label'], $p['score']) || !is_numeric($p['score'])) {
                return null;
            }
            $score = (float) $p['score'];
            $rotulo = zs_texto($p['label'], 60);
            if ($score < 0 || $score > 1 || $rotulo === '') {
                return null;
            }
            $exibicao = zs_texto(isset($p['label_display']) ? $p['label_display'] : '', 80);
            $previsoes[] = [
                'label' => $rotulo,
                'label_display' => $exibicao !== '' ? $exibicao : $rotulo,
                'score' => $score,
            ];
        }
    }
    if ($j['result_status'] === 'classified' && count($previsoes) === 0) {
        return null;
    }
    usort($previsoes, function ($a, $b) {
        return $b['score'] <=> $a['score'];
    });

    $avisos = [];
    if (isset($j['warnings']) && is_array($j['warnings'])) {
        foreach (array_slice($j['warnings'], 0, 10) as $a) {
            $t = zs_texto($a, 40);
            if ($t !== '') {
                $avisos[] = $t;
            }
        }
    }
    return [
        'result_status' => $j['result_status'],
        'reason' => zs_texto(isset($j['reason']) ? $j['reason'] : '', 40),
        'model' => $modelo,
        'predictions' => $previsoes,
        'warnings' => $avisos,
    ];
}

/** Resposta de /v1/health. Retorna ['available' => bool, 'model' => array|null, 'classes' => array]. */
function zs_normalizar_health($j)
{
    $nao = ['available' => false, 'model' => null, 'classes' => []];
    if (!is_array($j) || !isset($j['status']) || $j['status'] !== 'ok' || empty($j['model_loaded'])) {
        return $nao;
    }
    $modelo = zs_normalizar_modelo(isset($j['model']) ? $j['model'] : null);
    if ($modelo === null) {
        return $nao;
    }
    $classes = [];
    if (isset($j['model']['classes']) && is_array($j['model']['classes'])) {
        foreach (array_slice($j['model']['classes'], 0, 30) as $c) {
            if (is_array($c) && isset($c['label'])) {
                $rotulo = zs_texto($c['label'], 60);
                $exibicao = zs_texto(isset($c['label_display']) ? $c['label_display'] : '', 80);
                if ($rotulo !== '') {
                    $classes[] = ['label' => $rotulo, 'label_display' => $exibicao !== '' ? $exibicao : $rotulo];
                }
            }
        }
    }
    return ['available' => true, 'model' => $modelo, 'classes' => $classes];
}

/**
 * Envia a imagem para a API e traduz a resposta para o estado mostrado ao usuario.
 * Retorna ['state', 'code', 'message', 'result', 'http', 'modelo'(array|null)].
 */
function zs_analisar(array $config, array $validado, $caminho, $request_id)
{
    $resposta = function ($estado, $codigo, $http = 200, $resultado = null) {
        return [
            'state' => $estado,
            'code' => $codigo,
            'message' => zs_mensagem($codigo),
            'result' => $resultado,
            'http' => $http,
        ];
    };

    $arquivo = new CURLFile($caminho, $validado['mime'], 'upload.' . $validado['ext']); // nome generico: o contrato nao envia nome de arquivo
    $r = zs_chamar_api($config, 'POST', '/v1/analyze', ['image' => $arquivo], $request_id, 5, 30);

    if ($r['falha'] !== null) {
        return $resposta('unavailable', $r['falha']);
    }
    $http = $r['http'];
    $codigo_api = (is_array($r['json']) && isset($r['json']['error']['code']) && is_string($r['json']['error']['code']))
        ? $r['json']['error']['code'] : '';

    if ($http === 200) {
        $resultado = zs_normalizar_resultado($r['json']);
        if ($resultado === null) {
            zs_log('resposta da API fora do contrato (request ' . $request_id . ')');
            return $resposta('error', 'invalid_response', 502);
        }
        if (is_array($r['json']) && isset($r['json']['request_id']) && $r['json']['request_id'] !== $request_id) {
            zs_log('a API devolveu um request_id diferente do enviado');
        }
        $resultado['request_id'] = $request_id;
        $estado = $resultado['result_status'] === 'classified' ? 'completed' : 'inconclusive';
        $mensagem = $estado === 'completed'
            ? 'Análise experimental concluída. Este resultado não é um diagnóstico.'
            : 'Não foi possível concluir a análise desta imagem.';
        $saida = $resposta($estado, 'ok', 200, $resultado);
        $saida['message'] = $mensagem;
        return $saida;
    }
    if ($http === 401 || $http === 403) {
        zs_log('a API recusou a chave (HTTP ' . $http . '). Confira analysis_api_key.');
        return $resposta('unavailable', 'api_key_rejected');
    }
    if ($http === 429) {
        return $resposta('unavailable', 'rate_limited');
    }
    if ($http === 413) {
        return $resposta('error', 'file_too_large', 422);
    }
    if ($http === 415) {
        return $resposta('error', 'unsupported_media_type', 422);
    }
    if ($http === 400 || $http === 422) {
        return $resposta('error', $codigo_api === 'invalid_request' ? 'missing_file' : 'invalid_image', 422);
    }
    if ($http === 503 || $codigo_api === 'model_unavailable') {
        return $resposta('unavailable', 'model_unavailable');
    }
    zs_log('status HTTP inesperado da API: ' . $http);
    return $resposta('unavailable', 'unexpected_status');
}
