-- Hecho: cotización del dólar. Granularidad: una fila por serie y por día hábil
DROP TABLE IF EXISTS {esquema}.fact_cotizacion_diaria;

CREATE TABLE {esquema}.fact_cotizacion_diaria AS
SELECT
    fecha,
    codigo_moneda   AS id_serie,
    tipo_cotizacion AS cotizacion
FROM {esquema}.raw_cotizaciones
WHERE tipo_cotizacion > 0;