-- Sistema de gestión simulado de una pyme ficticia ("Distribuidora del Sur").
-- Guarda solo el estado ACTUAL de sus líneas de crédito: si cambia algo, se pisa el valor.
-- Este script corre solo la primera vez que se crea la base.

CREATE TABLE lineas_credito (
    linea_id      INTEGER PRIMARY KEY,
    banco         VARCHAR(50)   NOT NULL,
    tipo          VARCHAR(60)   NOT NULL,
    id_serie_bcra VARCHAR(10)   NOT NULL,
    limite        NUMERIC(14,2) NOT NULL,
    tna_pactada   NUMERIC(6,2)  NOT NULL,
    actualizado   DATE          NOT NULL
);

INSERT INTO lineas_credito VALUES
    (1, 'Banco A', 'Adelanto en cuenta corriente', '1921', 15000000, 48.00, '2026-03-01'),
    (2, 'Banco A', 'Descuento de cheques',         '1931', 30000000, 31.00, '2026-03-01'),
    (3, 'Banco B', 'Documento a sola firma',       '1929', 20000000, 34.00, '2026-03-01');