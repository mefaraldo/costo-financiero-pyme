-- Data mart: tasa real de cada línea de crédito PyME y señal de "Ventana de Financiamiento"
DROP TABLE IF EXISTS {esquema}.mart_tasa_real;

CREATE TABLE {esquema}.mart_tasa_real AS
WITH dolar_cierre AS (
    SELECT periodo, cotizacion AS cierre
    FROM (
        SELECT
            d.periodo,
            c.cotizacion,
            ROW_NUMBER() OVER (PARTITION BY d.periodo ORDER BY c.fecha DESC) AS orden
        FROM {esquema}.fact_cotizacion_diaria AS c
        JOIN {esquema}.dim_fecha AS d ON d.fecha = c.fecha
        WHERE c.id_serie = 'REF'
    ) AS ultimos
    WHERE orden = 1
),
dolar_mensual AS (
    SELECT
        periodo,
        cierre,
        LAG(cierre) OVER (ORDER BY periodo) AS cierre_anterior
    FROM dolar_cierre
),
inflacion AS (
    SELECT
        periodo,
        inflacion_mensual,
        LAG(inflacion_mensual) OVER (ORDER BY periodo) AS inflacion_mes_anterior
    FROM {esquema}.fact_inflacion_mensual
),
base AS (
    SELECT
        t.periodo,
        t.id_serie,
        s.descripcion AS linea_de_credito,
        t.tna,
        t.tem,
        i.inflacion_mensual,
        i.inflacion_mes_anterior,
        CAST(((1 + t.tem / 100) / (1 + i.inflacion_mensual / 100) - 1) * 100 AS DECIMAL(8, 2))
            AS tasa_real_mensual,
        CAST((dm.cierre / NULLIF(dm.cierre_anterior, 0) - 1) * 100 AS DECIMAL(8, 2))
            AS devaluacion_mensual
    FROM {esquema}.fact_tasa_mensual AS t
    JOIN {esquema}.dim_serie AS s ON s.id_serie = t.id_serie
    LEFT JOIN inflacion AS i ON i.periodo = t.periodo
    LEFT JOIN dolar_mensual AS dm ON dm.periodo = t.periodo
)
SELECT
    base.*,
    CASE
        WHEN devaluacion_mensual > tem THEN 'AMARILLO'
        WHEN inflacion_mensual IS NULL THEN 'SIN DATOS'
        WHEN tasa_real_mensual < 0 THEN 'VERDE'
        WHEN inflacion_mensual < inflacion_mes_anterior THEN 'ROJO'
        ELSE 'GRIS'
    END AS semaforo,
    CASE
        WHEN devaluacion_mensual > tem THEN
            'El dólar subió más de lo que cuesta el crédito en pesos. Conviene conservar los ahorros en dólares y financiar la operación en pesos.'
        WHEN inflacion_mensual IS NULL THEN
            'Todavía no se publicó la inflación de este mes, así que no se puede calcular el costo real del crédito.'
        WHEN tasa_real_mensual < 0 THEN
            'La tasa del crédito es menor que la inflación: en términos reales, financiarse sale barato. Es buen momento para tomar crédito y adelantar compras de mercadería.'
        WHEN inflacion_mensual < inflacion_mes_anterior THEN
            'El crédito cuesta más que la inflación, y la inflación viene bajando: financiarse sale caro y se come el margen. Conviene usar fondos propios o renegociar la tasa con el banco.'
        ELSE
            'El crédito cuesta algo más que la inflación, sin señales fuertes. Financiarse solo si hace falta para la operación.'
    END AS mensaje
FROM base;