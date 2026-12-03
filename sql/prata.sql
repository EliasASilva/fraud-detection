-- =============================================================================
-- CAMADA PRATA: dados limpos e padronizados
-- =============================================================================
-- A camada bronze guarda o CSV do jeito que chegou. Aqui:
--   * traduzimos os nomes das colunas para português
--   * garantimos os tipos (inteiro, decimal, texto)
--   * removemos linhas impossíveis (valor zero ou negativo, campos vazios)
-- Nada de regra de negócio ainda: isso é papel da camada ouro.

DROP TABLE IF EXISTS prata_transacoes;

CREATE TABLE prata_transacoes AS
SELECT
    id,
    CAST(step AS INTEGER)            AS passo,           -- hora da simulação (1 passo = 1 hora)
    type                             AS tipo,            -- CASH_IN, CASH_OUT, DEBIT, PAYMENT, TRANSFER
    CAST(amount AS DOUBLE)           AS valor,
    nameOrig                         AS cliente_origem,
    CAST(oldbalanceOrg AS DOUBLE)    AS saldo_origem_antes,
    CAST(newbalanceOrig AS DOUBLE)   AS saldo_origem_depois,
    nameDest                         AS cliente_destino,
    CAST(oldbalanceDest AS DOUBLE)   AS saldo_destino_antes,
    CAST(newbalanceDest AS DOUBLE)   AS saldo_destino_depois,
    CAST(isFraud AS INTEGER)         AS eh_fraude,
    CAST(isFlaggedFraud AS INTEGER)  AS sinalizada_regra_atual  -- regra antiga do sistema
FROM bronze_transacoes
WHERE amount > 0
  AND step IS NOT NULL
  AND type IS NOT NULL
  AND nameOrig IS NOT NULL
  AND nameDest IS NOT NULL;
