-- Banco da plataforma ZooScan (MySQL 5.7+ ou MariaDB 10.3+).
-- Como usar no cPanel: crie o banco e o usuario em "Bancos de dados MySQL",
-- abra o phpMyAdmin, escolha o banco e importe este arquivo (aba Importar).
--
-- Guarda so o necessario: nenhum nome, CPF, IP ou metadado da imagem.

CREATE TABLE IF NOT EXISTS analises (
  id              BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  request_id      CHAR(36)     NOT NULL,           -- identificador aleatorio da requisicao (UUID v4)
  criado_em       DATETIME     NOT NULL,           -- horario em UTC
  estado          VARCHAR(20)  NOT NULL,           -- unavailable | completed | inconclusive
  codigo          VARCHAR(40)  NULL,               -- motivo tecnico quando nao houve resultado
  modelo_nome     VARCHAR(80)  NULL,               -- vindo da API de analise
  modelo_versao   VARCHAR(40)  NULL,
  result_status   VARCHAR(20)  NULL,               -- classified | inconclusive
  predicoes_json  TEXT         NULL,               -- pares rotulo/pontuacao devolvidos pela API
  arquivo         VARCHAR(40)  NULL,               -- nome aleatorio do arquivo guardado
  removido_em     DATETIME     NULL,               -- quando a imagem foi apagada do servidor
  PRIMARY KEY (id),
  UNIQUE KEY uq_request_id (request_id),
  KEY ix_criado_em (criado_em)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
