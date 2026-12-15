-- Data mart: lo que paga la pyme en cada línea vs. el promedio PyME del mercado, mes a mes.
-- Usa la versión de la SCD2 que estaba vigente al cierre de cada mes.
DROP TABLE IF EXISTS {esquema}.mart_lineas_pyme;

CREATE TABLE {esquema}.mart_lineas_pyme AS
SELECT
    t.periodo,
    l.linea_id,
    l.banco,
    l.tipo,
    l.limite,
    l.tna_pactada,
    t.tna                                                     AS tna_mercado,
    CAST(l.tna_pactada - t.tna AS DECIMAL(6, 2))              AS spread_vs_mercado,
    i.inflacion_mensual,
    CAST(((1 + l.tna_pactada * 30 / 365 / 100) / (1 + i.inflacion_mensual / 100) - 1) * 100
         AS DECIMAL(8, 2))                                    AS tasa_real_pyme,
    CASE
        WHEN l.tna_pactada - t.tna > 2 THEN 'RENEGOCIAR'
        ELSE 'EN LINEA CON EL MERCADO'
    END                                                       AS recomendacion
FROM {esquema}.fact_tasa_mensual AS t
JOIN {esquema}.dim_linea_credito AS l
    ON l.id_serie_bcra = t.id_serie
   AND t.fecha BETWEEN l.vigente_desde AND COALESCE(l.vigente_hasta, CAST('9999-12-31' AS DATE))
LEFT JOIN {esquema}.fact_inflacion_mensual AS i
    ON i.periodo = t.periodo;