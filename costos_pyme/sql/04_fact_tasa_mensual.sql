-- Hecho: tasas de crédito PyME. Granularidad: una fila por serie y por mes
DROP TABLE IF EXISTS {esquema}.fact_tasa_mensual;

CREATE TABLE {esquema}.fact_tasa_mensual AS
SELECT
    CAST(DATE_TRUNC('month', fecha) AS DATE) AS periodo,
    fecha,
    CAST(id_variable AS VARCHAR(10))         AS id_serie,
    tna,
    tem
FROM {esquema}.raw_tasas_pyme;