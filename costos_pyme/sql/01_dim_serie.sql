-- Dimensión de series: qué es cada indicador y de qué fuente viene
DROP TABLE IF EXISTS {esquema}.dim_serie;

CREATE TABLE {esquema}.dim_serie (
    id_serie    VARCHAR(10) NOT NULL,
    descripcion VARCHAR(120),
    fuente      VARCHAR(30),
    frecuencia  VARCHAR(10),
    unidad      VARCHAR(30)
);

INSERT INTO {esquema}.dim_serie VALUES
    ('USD',  'Dólar oficial',                               'BCRA',  'Diaria',  'ARS por USD'),
    ('REF',  'Dólar mayorista de referencia (Com. A 3500)', 'BCRA',  'Diaria',  'ARS por USD'),
    ('1921', 'Adelantos en cuenta corriente a PyMEs',       'BCRA',  'Mensual', '% TNA'),
    ('1929', 'Documentos a sola firma a PyMEs',             'BCRA',  'Mensual', '% TNA'),
    ('1931', 'Documentos descontados a PyMEs',              'BCRA',  'Mensual', '% TNA'),
    ('IPC',  'Inflación mensual (IPC Nacional)',            'INDEC', 'Mensual', '% mensual');