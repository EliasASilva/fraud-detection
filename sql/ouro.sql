-- =============================================================================
-- CAMADA OURO: variáveis prontas para o modelo
-- =============================================================================
-- Regras de negócio entram aqui:
--   1. Só ficam TRANSFER e CASH_OUT. No PaySim, a fraude só acontece nesses
--      dois tipos: o fraudador transfere o dinheiro da vítima para uma conta
--      "laranja" e saca. Analisar os outros tipos só traria ruído.
--   2. Criamos variáveis que um analista de fraude olharia.
--
-- As variáveis de "destino nas últimas 24h" usam uma JANELA DE TEMPO:
-- para cada transação, olhamos o que a conta de destino recebeu nas 24 horas
-- ANTERIORES (sem contar a hora atual). Assim o modelo só usa informação
-- que já existiria no momento da transação, sem "espiar o futuro".

DROP TABLE IF EXISTS ouro_transacoes;

CREATE TABLE ouro_transacoes AS
SELECT
    id,
    passo,
    tipo,
    cliente_destino,

    CASE WHEN tipo = 'TRANSFER' THEN 1 ELSE 0 END                    AS eh_transferencia,
    valor,
    saldo_origem_antes,
    saldo_origem_depois,
    saldo_destino_antes,
    saldo_destino_depois,

    -- Conta que não fecha: saldo antes - valor deveria ser o saldo depois
    saldo_origem_antes - valor - saldo_origem_depois                 AS erro_saldo_origem,
    saldo_destino_antes + valor - saldo_destino_depois               AS erro_saldo_destino,

    -- Comportamento típico de golpe: levar todo o dinheiro de uma vez
    CASE WHEN saldo_origem_antes > 0 AND saldo_origem_depois = 0
         THEN 1 ELSE 0 END                                           AS esvaziou_conta,
    CASE WHEN saldo_origem_antes > 0
         THEN valor / saldo_origem_antes END                         AS pct_saldo_usado,

    passo % 24                                                       AS hora_do_dia,

    -- Conta "laranja" costuma receber muitas transferências em pouco tempo
    COALESCE(COUNT(*)   OVER janela_destino, 0)                      AS destino_qtd_24h,
    COALESCE(SUM(valor) OVER janela_destino, 0)                      AS destino_valor_24h,

    sinalizada_regra_atual,
    eh_fraude
FROM prata_transacoes
WHERE tipo IN ('TRANSFER', 'CASH_OUT')
WINDOW janela_destino AS (
    PARTITION BY cliente_destino
    ORDER BY passo
    RANGE BETWEEN 24 PRECEDING AND 1 PRECEDING
);
