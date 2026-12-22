<?php
/**
 * Acesso ao MySQL com PDO e prepared statements.
 * O banco e opcional: se nao estiver configurado, a plataforma funciona sem registrar nada.
 * O que e guardado: identificador da requisicao, data (UTC), estado, codigo, modelo, pares
 * rotulo/pontuacao e o nome aleatorio do arquivo. Nao guarda nome, IP nem metadados da imagem.
 */
if (!defined('ZOOSCAN_API')) {
    http_response_code(403);
    exit;
}

/** Conexao PDO, ou null se o banco nao estiver configurado ou nao responder. */
function zs_pdo(array $config)
{
    static $pdo = false;
    if ($pdo !== false) {
        return $pdo;
    }
    $db = $config['db'];
    $usa_dsn = $db['dsn'] !== '';
    if (!$usa_dsn && ($db['nome'] === '' || $db['usuario'] === '')) {
        $pdo = null;
        return null;
    }
    try {
        $dsn = $usa_dsn
            ? $db['dsn']
            : sprintf('mysql:host=%s;dbname=%s;charset=%s', $db['host'], $db['nome'], $db['charset']);
        $pdo = new PDO($dsn, $usa_dsn ? null : $db['usuario'], $usa_dsn ? null : $db['senha'], [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_EMULATE_PREPARES => false,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_TIMEOUT => 5,
        ]);
    } catch (Throwable $e) {
        // Nao registra a mensagem: ela pode conter usuario e servidor do banco
        zs_log('falha ao conectar ao banco: ' . get_class($e) . ' codigo ' . $e->getCode());
        $pdo = null;
    }
    return $pdo;
}

/** Grava uma analise. Se o banco falhar, o erro vai para o log e o usuario nao e afetado. */
function zs_registrar($pdo, array $d)
{
    if (!$pdo) {
        return false;
    }
    try {
        $sql = 'INSERT INTO analises (request_id, criado_em, estado, codigo, modelo_nome, modelo_versao, '
            . 'result_status, predicoes_json, arquivo) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)';
        $pdo->prepare($sql)->execute([
            $d['request_id'],
            gmdate('Y-m-d H:i:s'),
            $d['estado'],
            isset($d['codigo']) ? $d['codigo'] : null,
            isset($d['modelo_nome']) ? $d['modelo_nome'] : null,
            isset($d['modelo_versao']) ? $d['modelo_versao'] : null,
            isset($d['result_status']) ? $d['result_status'] : null,
            isset($d['predicoes_json']) ? $d['predicoes_json'] : null,
            isset($d['arquivo']) ? $d['arquivo'] : null,
        ]);
        return true;
    } catch (Throwable $e) {
        zs_log('falha ao gravar analise: ' . get_class($e) . ' codigo ' . $e->getCode());
        return false;
    }
}

/** Quantas analises foram registradas desde o instante informado (UTC, 'Y-m-d H:i:s'). */
function zs_contar_desde($pdo, $desde)
{
    if (!$pdo) {
        return null;
    }
    try {
        $st = $pdo->prepare('SELECT COUNT(*) AS total FROM analises WHERE criado_em >= ?');
        $st->execute([$desde]);
        $linha = $st->fetch();
        return $linha ? (int) $linha['total'] : 0;
    } catch (Throwable $e) {
        zs_log('falha ao contar analises: ' . get_class($e) . ' codigo ' . $e->getCode());
        return null;
    }
}

/** Marca como removidas as imagens criadas antes do limite (elas sao apagadas do disco a parte). */
function zs_marcar_removidos($pdo, $limite_utc)
{
    if (!$pdo) {
        return;
    }
    try {
        $st = $pdo->prepare('UPDATE analises SET removido_em = ? WHERE arquivo IS NOT NULL AND removido_em IS NULL AND criado_em < ?');
        $st->execute([gmdate('Y-m-d H:i:s'), $limite_utc]);
    } catch (Throwable $e) {
        zs_log('falha ao atualizar remocoes: ' . get_class($e) . ' codigo ' . $e->getCode());
    }
}
