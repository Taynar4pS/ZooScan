<?php
/**
 * Validacao e armazenamento seguro das imagens enviadas.
 * Regras: limite de tamanho, tipo REAL do arquivo (nao a extensao), nome aleatorio,
 * pasta fora do alcance do navegador. A imagem enviada nunca e executada.
 */
if (!defined('ZOOSCAN_API')) {
    http_response_code(403);
    exit;
}

/**
 * Confere o arquivo recebido no campo "imagem".
 * Retorna ['ok'=>true, 'tmp', 'mime', 'ext', 'tamanho', 'largura', 'altura']
 * ou ['ok'=>false, 'http'=>codigo HTTP, 'codigo'=>codigo interno].
 */
function zs_validar_upload(array $config)
{
    $permitidos = ['image/jpeg' => 'jpg', 'image/png' => 'png', 'image/webp' => 'webp'];
    $tipos_img = [IMAGETYPE_JPEG => 'image/jpeg', IMAGETYPE_PNG => 'image/png'];
    if (defined('IMAGETYPE_WEBP')) {
        $tipos_img[IMAGETYPE_WEBP] = 'image/webp';
    }
    $falha = function ($http, $codigo) {
        return ['ok' => false, 'http' => $http, 'codigo' => $codigo];
    };

    // Se o corpo passa de post_max_size, o PHP descarta tudo e $_FILES chega vazio
    $tamanho_corpo = (int) (isset($_SERVER['CONTENT_LENGTH']) ? $_SERVER['CONTENT_LENGTH'] : 0);
    if (empty($_FILES) && $tamanho_corpo > 0) {
        $limite_post = zs_ini_bytes(ini_get('post_max_size'));
        return $falha($limite_post > 0 && $tamanho_corpo > $limite_post ? 413 : 400, $limite_post > 0 && $tamanho_corpo > $limite_post ? 'file_too_large' : 'missing_file');
    }
    if (!isset($_FILES['imagem']) || !is_array($_FILES['imagem']) || is_array($_FILES['imagem']['error'])) {
        return $falha(400, 'missing_file'); // sem arquivo, ou varios arquivos de uma vez
    }
    $f = $_FILES['imagem'];

    switch ($f['error']) {
        case UPLOAD_ERR_OK:
            break;
        case UPLOAD_ERR_INI_SIZE:
        case UPLOAD_ERR_FORM_SIZE:
            return $falha(413, 'file_too_large');
        case UPLOAD_ERR_NO_FILE:
            return $falha(400, 'missing_file');
        case UPLOAD_ERR_PARTIAL:
            return $falha(400, 'incomplete_upload');
        default:
            zs_log('erro de upload do PHP, codigo ' . (int) $f['error']);
            return $falha(500, 'storage_unavailable');
    }

    $tmp = $f['tmp_name'];
    if (!is_uploaded_file($tmp)) {
        return $falha(400, 'missing_file');
    }
    $tamanho = filesize($tmp);
    if ($tamanho === false || $tamanho <= 0) {
        return $falha(400, 'empty_file');
    }
    if ($tamanho > $config['max_upload_bytes']) {
        return $falha(413, 'file_too_large');
    }

    // Tipo real, lido do conteudo do arquivo. O nome enviado pelo usuario nunca e usado.
    $mime = null;
    if (function_exists('finfo_open')) {
        $fi = finfo_open(FILEINFO_MIME_TYPE);
        if ($fi) {
            $lido = finfo_file($fi, $tmp);
            finfo_close($fi);
            $mime = $lido !== false ? $lido : null;
        }
    }
    $info = @getimagesize($tmp);
    if ($mime === null && $info && isset($tipos_img[$info[2]])) {
        $mime = $tipos_img[$info[2]];
    }
    if ($mime === null || !isset($permitidos[$mime])) {
        return $falha(415, 'unsupported_media_type');
    }
    if ($info === false || !isset($tipos_img[$info[2]]) || $tipos_img[$info[2]] !== $mime) {
        return $falha(422, 'invalid_image');
    }

    $largura = (int) $info[0];
    $altura = (int) $info[1];
    if ($largura <= 0 || $altura <= 0) {
        return $falha(422, 'invalid_image');
    }
    if (min($largura, $altura) < $config['min_lado_px']) {
        return $falha(422, 'image_too_small');
    }
    if ($largura * $altura > $config['max_pixels']) {
        return $falha(422, 'image_too_large_px');
    }

    return [
        'ok' => true,
        'tmp' => $tmp,
        'mime' => $mime,
        'ext' => $permitidos[$mime],
        'tamanho' => $tamanho,
        'largura' => $largura,
        'altura' => $altura,
    ];
}

/** Guarda a imagem com nome aleatorio. Retorna ['nome', 'caminho'] ou null se falhar. */
function zs_salvar_upload(array $validado, $pasta)
{
    if (!zs_preparar_pasta($pasta)) {
        return null;
    }
    $nome = bin2hex(random_bytes(16)) . '.' . $validado['ext'];
    $destino = $pasta . '/' . $nome;
    if (!move_uploaded_file($validado['tmp'], $destino)) {
        return null;
    }
    @chmod($destino, 0640);
    return ['nome' => $nome, 'caminho' => $destino];
}

/** Apaga imagens mais antigas que o prazo de retencao. Retorna quantas apagou. */
function zs_limpar_antigos($pasta, $horas)
{
    $limite = time() - ((int) $horas * 3600);
    $apagados = 0;
    $itens = @scandir($pasta);
    if ($itens === false) {
        return 0;
    }
    foreach ($itens as $nome) {
        if (!preg_match('/^[0-9a-f]{32}\.(jpg|png|webp)$/', $nome)) {
            continue; // so mexe em arquivos criados por esta plataforma
        }
        $caminho = $pasta . '/' . $nome;
        if (is_file($caminho) && filemtime($caminho) < $limite && @unlink($caminho)) {
            $apagados++;
        }
    }
    return $apagados;
}
