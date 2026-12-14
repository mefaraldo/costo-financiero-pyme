-- Hecho: inflación. Granularidad: una fila por mes
DROP TABLE IF EXISTS {esquema}.fact_inflacion_mensual;

CREATE TABLE {esquema}.fact_inflacion_mensual AS
SELECT
    CAST(DATE_TRUNC('month', fecha) AS DATE) AS periodo,
    fecha,
    CAST('IPC' AS VARCHAR(10))               AS id_serie,
    inflacion_mensual
FROM {esquema}.raw_inflacion;