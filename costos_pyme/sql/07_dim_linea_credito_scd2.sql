-- Dimensión SCD2 de las líneas de crédito de la pyme.
-- A diferencia del resto del modelo, esta tabla NUNCA se borra: guarda la historia de cambios.
CREATE TABLE IF NOT EXISTS {esquema}.dim_linea_credito (
    linea_sk      BIGINT IDENTITY(1, 1),
    linea_id      INTEGER NOT NULL,
    banco         VARCHAR(50),
    tipo          VARCHAR(60),
    id_serie_bcra VARCHAR(10),
    limite        DECIMAL(14, 2),
    tna_pactada   DECIMAL(6, 2),
    vigente_desde DATE NOT NULL,
    vigente_hasta DATE,
    es_actual     BOOLEAN NOT NULL
);

-- Paso 1: cerrar la versión vigente de las líneas que cambiaron
UPDATE {esquema}.dim_linea_credito AS d
SET vigente_hasta = CAST(DATEADD(day, -1, r.actualizado) AS DATE),
    es_actual = FALSE
FROM {esquema}.raw_lineas_credito AS r
WHERE d.linea_id = r.linea_id
  AND d.es_actual
  AND (d.banco <> r.banco
       OR d.tipo <> r.tipo
       OR d.id_serie_bcra <> r.id_serie_bcra
       OR d.limite <> r.limite
       OR d.tna_pactada <> r.tna_pactada);

-- Paso 2: abrir una versión nueva para las líneas nuevas o que cambiaron
INSERT INTO {esquema}.dim_linea_credito
    (linea_id, banco, tipo, id_serie_bcra, limite, tna_pactada, vigente_desde, vigente_hasta, es_actual)
SELECT
    r.linea_id, r.banco, r.tipo, r.id_serie_bcra, r.limite, r.tna_pactada,
    r.actualizado, NULL, TRUE
FROM {esquema}.raw_lineas_credito AS r
LEFT JOIN {esquema}.dim_linea_credito AS d
    ON d.linea_id = r.linea_id AND d.es_actual
WHERE d.linea_id IS NULL;