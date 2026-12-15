"""Tests de la lectura de los scripts SQL del modelo."""

from costos_pyme import modelo


def test_reemplaza_el_esquema_en_todas_las_sentencias():
    sentencias = modelo.leer_sentencias("mi_esquema")
    assert sentencias
    assert all("{esquema}" not in s for s in sentencias)
    assert '"mi_esquema".dim_serie' in sentencias[0]


def test_el_modelo_termina_con_un_mart():
    sentencias = modelo.leer_sentencias("mi_esquema")
    assert "mart_" in sentencias[-1]


def test_la_scd2_nunca_se_borra():
    sentencias = modelo.leer_sentencias("mi_esquema")
    assert not any(
        "DROP TABLE" in s and "dim_linea_credito" in s for s in sentencias
    )