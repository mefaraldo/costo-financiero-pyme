-- Dimensión de fechas: todas las fechas presentes en la capa raw
DROP TABLE IF EXISTS {esquema}.dim_fecha;

CREATE TABLE {esquema}.dim_fecha AS
SELECT
    fecha,
    CAST(EXTRACT(year FROM fecha) AS INTEGER)  AS anio,
    CAST(EXTRACT(month FROM fecha) AS INTEGER) AS mes,
    CAST(DATE_TRUNC('month', fecha) AS DATE)   AS periodo,
    CAST(EXTRACT(dow FROM fecha) AS INTEGER)   AS dia_semana
FROM (
    SELECT fecha FROM {esquema}.raw_cotizaciones
    UNION
    SELECT fecha FROM {esquema}.raw_tasas_pyme
    UNION
    SELECT fecha FROM {esquema}.raw_inflacion
) AS fechas;