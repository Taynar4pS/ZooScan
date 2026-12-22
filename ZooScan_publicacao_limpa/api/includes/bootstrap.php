<?php
/**
 * Funcoes comuns da API da plataforma ZooScan (PHP 7.4 ou mais novo).
 * Este arquivo so pode ser carregado por outros arquivos da API.
 */
if (!defined('ZOOSCAN_API')) {
    http_response_code(403);
    exit;
}

ini_set('display_errors', '0'); // erros vao para o log do servidor, nunca para o visitante
error_reporting(E_ALL);
date_default_timezone_set('UTC');

const ZS_VERSAO_CONTRATO = '1.0';

/** Registra uma linha no log de erros do servidor. Nunca registrar chave, senha ou imagem. */
function zs_log($mensagem)
{
    error_log('[ZooScan] ' . $mensagem);
}

/** Configuracao com valores padrao. O arquivo real de configuracao nunca vai para o GitHub. */
function zs_config()
{
    static $config = null;
    if ($config !== null) {
        return $config;
    }

    $candidatos = [];
    $env = getenv('ZOOSCAN_CONFIG');
    if ($env) {
        $candidatos[] = $env;
    }
    $docroot = isset($_SERVER['DOCUMENT_ROOT']) ? rtrim((string) $_SERVER['DOCUMENT_ROOT'], '/\\') : '';
    if ($docroot !== '') {
        // Local recomendado: uma pasta ao lado de public_html, fora do alcance do navegador
        $candidatos[] = dirname($docroot) . '/zooscan_config/config.php';
    }
    $candidatos[] = __DIR__ . '/config.local.php'; // alternativa (protegida pelo .htaccess desta pasta)

    $lido = [];
    $arquivo = null;
    foreach ($candidatos as $caminho) {
        if (is_file($caminho)) {
            $conteudo = require $caminho;
            if (is_array($conteudo)) {
                $lido = $conteudo;
                $arquivo = $caminho;
                break;
            }
        }
    }

    $padrao = [
        'analysis_api_url' => '',          // vazio = analise automatizada indisponivel
        'analysis_api_key' => '',
        'storage_path' => '',              // vazio = pasta zooscan_storage ao lado de public_html
        'max_upload_bytes' => 5 * 1024 * 1024,
        'retencao_horas' => 24,
        'limite_diario' => 500,            // 0 = sem limite
        'min_lado_px' => 64,
        'max_pixels' => 40000000,
        'diagnostico_chave' => '',         // vazio = verificar_ambiente.php desligado
        'db' => [
            'dsn' => '',                   // uso avancado/testes; vazio = MySQL pelos campos abaixo
            'host' => 'localhost',
            'nome' => '',
            'usuario' => '',
            'senha' => '',
            'charset' => 'utf8mb4',
        ],
    ];
    $config = array_replace($padrao, $lido);
    $config['db'] = array_replace($padrao['db'], is_array($config['db']) ? $config['db'] : []);
    if ($config['storage_path'] === '') {
        $base = $docroot !== '' ? dirname($docroot) : sys_get_temp_dir();
        $config['storage_path'] = $base . '/zooscan_storage';
    }
    $config['storage_path'] = rtrim($config['storage_path'], '/\\');
    $config['_arquivo_config'] = $arquivo;
    return $config;
}

/** Textos mostrados ao usuario. A API Python nunca decide o texto da interface. */
function zs_mensagem($codigo, $limite_mb = 5)
{
    $indisponivel = 'Imagem recebida. A análise automatizada ainda não está disponível.';
    $textos = [
        'method_not_allowed' => 'Use o formulário da página de análise para enviar a imagem.',
        'missing_file' => 'Nenhum arquivo foi recebido. Escolha uma imagem e envie de novo.',
        'empty_file' => 'O arquivo está vazio. Escolha outra imagem.',
        'incomplete_upload' => 'O envio foi interrompido. Tente de novo.',
        'file_too_large' => 'O arquivo passa do limite de ' . (int) $limite_mb . ' MB. Escolha uma imagem menor.',
        'unsupported_media_type' => 'Formato não aceito. Envie uma imagem JPG, PNG ou WEBP.',
        'invalid_image' => 'Não foi possível ler este arquivo como imagem. Escolha outra imagem.',
        'image_too_small' => 'A imagem é pequena demais para análise. Use uma imagem maior.',
        'image_too_large_px' => 'As dimensões da imagem são grandes demais. Reduza a imagem e envie de novo.',
        'daily_limit' => 'O limite diário de análises desta demonstração foi atingido. Tente amanhã.',
        'storage_unavailable' => 'Não foi possível guardar a imagem agora. Tente de novo em alguns minutos.',
        'rate_limited' => 'O serviço de análise está ocupado. Tente de novo em alguns instantes.',
        'invalid_response' => 'O serviço de análise devolveu uma resposta que a plataforma não reconhece. Nenhum resultado foi exibido.',
        'internal_error' => 'Ocorreu um erro inesperado. Tente de novo em alguns minutos.',
        // estados "unavailable": o motivo tecnico fica no codigo e no log, o texto e sempre o mesmo
        'not_configured' => $indisponivel,
        'api_unreachable' => $indisponivel,
        'api_timeout' => $indisponivel,
        'api_response_too_large' => $indisponivel,
        'api_key_rejected' => $indisponivel,
        'model_unavailable' => $indisponivel,
        'unexpected_status' => $indisponivel,
        'invalid_api_url' => $indisponivel,
        'curl_missing' => $indisponivel,
    ];
    return isset($textos[$codigo]) ? $textos[$codigo] : $textos['internal_error'];
}

/** Converte valores como "8M" ou "512K" (usados no php.ini) para bytes. */
function zs_ini_bytes($valor)
{
    $texto = strtolower(trim((string) $valor));
    $n = (int) $texto;
    $unidade = substr($texto, -1);
    if ($unidade === 'g') {
        return $n * 1073741824;
    }
    if ($unidade === 'm') {
        return $n * 1048576;
    }
    if ($unidade === 'k') {
        return $n * 1024;
    }
    return $n;
}

function zs_cabecalhos_json()
{
    header('Content-Type: application/json; charset=utf-8');
    header('Cache-Control: no-store');
    header('X-Content-Type-Options: nosniff');
}

function zs_responder(array $dados, $http = 200)
{
    http_response_code($http);
    echo json_encode($dados, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    exit;
}

/** Formato unico de resposta ao navegador (ver docs/CONTRATO_API_ANALISE.md, secao 7). */
function zs_envelope($estado, $request_id, $mensagem, $resultado = null, $codigo = null)
{
    $e = [
        'state' => $estado,
        'request_id' => $request_id,
        'message' => $mensagem,
        'result' => $resultado,
    ];
    if ($codigo !== null) {
        $e['code'] = $codigo;
    }
    return $e;
}

function zs_uuid_v4()
{
    $b = random_bytes(16);
    $b[6] = chr((ord($b[6]) & 0x0f) | 0x40);
    $b[8] = chr((ord($b[8]) & 0x3f) | 0x80);
    return vsprintf('%s%s-%s-%s-%s-%s%s%s', str_split(bin2hex($b), 4));
}

/** Cria a pasta (se preciso) e bloqueia o acesso pela web, caso ela fique dentro do site. */
function zs_preparar_pasta($pasta)
{
    if (!is_dir($pasta) && !@mkdir($pasta, 0750, true) && !is_dir($pasta)) {
        return false;
    }
    $bloqueio = $pasta . '/.htaccess';
    if (!is_file($bloqueio)) {
        $regras = "<IfModule mod_authz_core.c>\nRequire all denied\n</IfModule>\n"
            . "<IfModule !mod_authz_core.c>\nOrder deny,allow\nDeny from all\n</IfModule>\n";
        @file_put_contents($bloqueio, $regras);
    }
    return is_writable($pasta);
}

set_exception_handler(function ($e) {
    zs_log('excecao nao tratada: ' . get_class($e) . ' em ' . basename($e->getFile()) . ':' . $e->getLine());
    if (!headers_sent()) {
        zs_cabecalhos_json();
    }
    $rid = isset($GLOBALS['zs_request_id']) ? $GLOBALS['zs_request_id'] : '';
    zs_responder(zs_envelope('error', $rid, zs_mensagem('internal_error'), null, 'internal_error'), 500);
});
